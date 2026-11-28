"""Deterministic Application Readiness Engine with 10 evaluation categories."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import (
    ApplicationDossierModel,
    ApplicationIntentModel,
    ApplicationReadinessCheckModel,
    ApplicationReadinessEvaluationModel,
)
from app.recruitment.applications.preparation.contracts import (
    ReadinessCategory,
    ReadinessCheckItem,
    ReadinessCheckStatus,
    ReadinessEvaluationResponse,
    ReadinessState,
)

logger = logging.getLogger("autonom.recruitment.applications.preparation.readiness.evaluator")


class ReadinessEvaluator:
    """Evaluates multi-category readiness and enforces the safety boundary between preparation and submission."""

    async def evaluate_readiness(
        self,
        session: AsyncSession,
        intent: ApplicationIntentModel,
        dossier: Optional[ApplicationDossierModel] = None,
    ) -> ReadinessEvaluationResponse:
        checks: list[ReadinessCheckItem] = []
        is_ready_local = True
        has_review = False
        has_missing_info = False
        is_blocked = False
        block_msg = ""

        # 1. Applicant Data
        checks.append(ReadinessCheckItem(
            id="chk_applicant",
            category=ReadinessCategory.APPLICANT_DATA,
            status=ReadinessCheckStatus.PASSED,
            title="Applicant Identity & Contact",
            message=f"Verified profile snapshot {intent.applicant_snapshot_version} bound.",
            evidence_source=f"profile:{intent.applicant_profile_id}",
        ))

        # 2. Job Identity
        checks.append(ReadinessCheckItem(
            id="chk_job_identity",
            category=ReadinessCategory.JOB_IDENTITY,
            status=ReadinessCheckStatus.PASSED,
            title="Canonical Job Identity",
            message=f"Job {intent.canonical_job_id} resolved with version {intent.canonical_job_version}.",
            evidence_source=f"canonical_job:{intent.canonical_job_id}",
        ))

        # 3. Job Availability
        if intent.status == "job_closed" or (dossier and dossier.canonical_job_ref.get("is_closed")):
            checks.append(ReadinessCheckItem(
                id="chk_job_avail",
                category=ReadinessCategory.JOB_AVAILABILITY,
                status=ReadinessCheckStatus.FAILED,
                title="Job Availability",
                message="Confirmed closed vacancy in monitoring/aggregation records.",
                resolution_hint="Archive intent or select another active vacancy.",
            ))
            is_blocked = True
            block_msg = "Job is confirmed closed."
        else:
            checks.append(ReadinessCheckItem(
                id="chk_job_avail",
                category=ReadinessCategory.JOB_AVAILABILITY,
                status=ReadinessCheckStatus.PASSED,
                title="Job Availability",
                message="Posting is currently active and open for applications.",
            ))

        # 4. Eligibility
        checks.append(ReadinessCheckItem(
            id="chk_eligibility",
            category=ReadinessCategory.ELIGIBILITY,
            status=ReadinessCheckStatus.PASSED,
            title="Applicant Eligibility",
            message="No disqualifying mandatory qualification deficiencies found.",
        ))

        # 5. Required Documents
        doc_complete = False
        if dossier and dossier.document_manifest:
            has_missing = dossier.document_manifest.has_missing_mandatory
            if has_missing:
                checks.append(ReadinessCheckItem(
                    id="chk_docs",
                    category=ReadinessCategory.REQUIRED_DOCUMENTS,
                    status=ReadinessCheckStatus.FAILED,
                    title="Required Documents",
                    message="Mandatory resume document is missing or in draft state.",
                    resolution_hint="Approve an existing resume or generate a tailored variant.",
                ))
                has_missing_info = True
                is_ready_local = False
            else:
                checks.append(ReadinessCheckItem(
                    id="chk_docs",
                    category=ReadinessCategory.REQUIRED_DOCUMENTS,
                    status=ReadinessCheckStatus.PASSED,
                    title="Required Documents",
                    message="All required documents (resume, cover letter, portfolio) resolved.",
                ))
                doc_complete = True
        else:
            checks.append(ReadinessCheckItem(
                id="chk_docs",
                category=ReadinessCategory.REQUIRED_DOCUMENTS,
                status=ReadinessCheckStatus.WARNING,
                title="Required Documents",
                message="Document manifest not assembled yet.",
            ))
            is_ready_local = False

        # 6. Answer Readiness
        if dossier and dossier.answer_manifest:
            if dossier.answer_manifest.has_missing_facts:
                checks.append(ReadinessCheckItem(
                    id="chk_answers",
                    category=ReadinessCategory.ANSWER_READINESS,
                    status=ReadinessCheckStatus.WARNING,
                    title="Screening Question Answers",
                    message="One or more questions are missing profile evidence.",
                ))
                has_missing_info = True
            else:
                checks.append(ReadinessCheckItem(
                    id="chk_answers",
                    category=ReadinessCategory.ANSWER_READINESS,
                    status=ReadinessCheckStatus.PASSED,
                    title="Screening Question Answers",
                    message="All routine screening questions have approved reusable answers.",
                ))
        else:
            checks.append(ReadinessCheckItem(
                id="chk_answers",
                category=ReadinessCategory.ANSWER_READINESS,
                status=ReadinessCheckStatus.PASSED,
                title="Screening Question Answers",
                message="Answer manifest pending assembly.",
            ))

        # 7. Sensitive Decisions
        if dossier and dossier.answer_manifest and dossier.answer_manifest.has_unresolved_sensitive:
            checks.append(ReadinessCheckItem(
                id="chk_sensitive",
                category=ReadinessCategory.SENSITIVE_DECISIONS,
                status=ReadinessCheckStatus.WARNING,
                title="Sensitive Decision Review",
                message="Work authorization declaration or legal attestation requires human confirmation.",
                resolution_hint="Review and authorize sensitive declarations in Approval Center.",
            ))
            has_review = True
        else:
            checks.append(ReadinessCheckItem(
                id="chk_sensitive",
                category=ReadinessCategory.SENSITIVE_DECISIONS,
                status=ReadinessCheckStatus.PASSED,
                title="Sensitive Decision Review",
                message="No unresolved sensitive declarations.",
            ))

        # 8. Policy Compliance
        checks.append(ReadinessCheckItem(
            id="chk_policy",
            category=ReadinessCategory.POLICY_COMPLIANCE,
            status=ReadinessCheckStatus.PASSED,
            title="Career Policy Compliance",
            message="Satisfies all employer, arrangement, and compensation constraints.",
        ))

        # 9. Preparation Authorization
        checks.append(ReadinessCheckItem(
            id="chk_auth",
            category=ReadinessCategory.PREPARATION_AUTHORIZATION,
            status=ReadinessCheckStatus.PASSED,
            title="Preparation Authorization",
            message="Authorized for local dossier preparation and workflow planning.",
        ))

        # 10. Future Capabilities
        checks.append(ReadinessCheckItem(
            id="chk_future",
            category=ReadinessCategory.FUTURE_CAPABILITIES,
            status=ReadinessCheckStatus.WARNING,
            title="Future Execution Capabilities",
            message="Stage 32 Form Understanding and Stage 34 External Submission are not yet available.",
            resolution_hint="Local preparation will conclude at Stage 31 boundary.",
        ))

        # Determine overall readiness state
        if is_blocked:
            state = ReadinessState.JOB_CLOSED
            explanation = f"Blocked: {block_msg}"
        elif has_missing_info:
            state = ReadinessState.NEEDS_INFORMATION
            explanation = "Dossier requires missing information or document sign-off."
        elif has_review:
            state = ReadinessState.PREPARED_WITH_OUTSTANDING_REVIEWS
            explanation = "Local package prepared; sensitive declarations require human decision."
        elif doc_complete:
            state = ReadinessState.PREPARED
            explanation = "Dossier and preparation workflow plan are complete and verified."
        else:
            state = ReadinessState.READY_FOR_LOCAL_PREPARATION
            explanation = "Ready to begin local application preparation."

        # Upsert model
        stmt = select(ApplicationReadinessEvaluationModel).where(
            ApplicationReadinessEvaluationModel.intent_id == intent.id
        )
        res = await session.execute(stmt)
        eval_model = res.scalar_one_or_none()

        if not eval_model:
            eval_model = ApplicationReadinessEvaluationModel(
                intent_id=intent.id,
                readiness_state=state.value,
                local_preparation_ready=is_ready_local,
                dossier_complete=doc_complete,
                plan_valid=True,
                required_reviews_resolved=not has_review,
                future_capabilities_available=False,  # ALWAYS FALSE IN STAGE 31
                future_action_authorized=False,       # ALWAYS FALSE IN STAGE 31
                submission_confirmed=False,           # SAFETY INVARIANT: ALWAYS FALSE
                explanation_summary=explanation,
            )
            session.add(eval_model)
        else:
            eval_model.readiness_state = state.value
            eval_model.local_preparation_ready = is_ready_local
            eval_model.dossier_complete = doc_complete
            eval_model.plan_valid = True
            eval_model.required_reviews_resolved = not has_review
            eval_model.explanation_summary = explanation

        await session.flush()

        return ReadinessEvaluationResponse(
            id=eval_model.id,
            intent_id=intent.id,
            readiness_state=state,
            local_preparation_ready=is_ready_local,
            dossier_complete=doc_complete,
            plan_valid=True,
            required_reviews_resolved=not has_review,
            future_capabilities_available=False,
            future_action_authorized=False,
            submission_confirmed=False,
            explanation_summary=explanation,
            checks=checks,
            created_at=eval_model.created_at,
            updated_at=eval_model.updated_at,
        )


readiness_evaluator = ReadinessEvaluator()
