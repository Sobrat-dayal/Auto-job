"""Local Submission Receipt Builder & Stage 35 Handoff Contract Producer (Stage 34)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationSubmissionAttemptModel,
    ApplicationSubmissionConfirmationEvidenceModel,
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionReceiptModel,
)
from app.recruitment.applications.submission.contracts import (
    EvidenceVerificationState,
    Stage35HandoffContract,
    SubmissionOutcomeClassification,
)


class ReceiptBuilder:
    """Produces durable submission receipts and structured Stage 35 tracking handoff contracts."""

    async def build_or_get_receipt(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        attempt: ApplicationSubmissionAttemptModel,
        evidence: Optional[ApplicationSubmissionConfirmationEvidenceModel],
        verification_state: EvidenceVerificationState,
        is_user_reported: bool,
        report_summary: str,
        document_versions: Optional[list[dict[str, Any]]] = None,
        reconciliation_state: str = "none",
    ) -> ApplicationSubmissionReceiptModel:
        existing = (
            await session.execute(
                select(ApplicationSubmissionReceiptModel).where(
                    ApplicationSubmissionReceiptModel.submission_intent_id == intent.id
                )
            )
        ).scalar_one_or_none()

        submitted_at = attempt.completed_at or datetime.now(UTC)
        conf_id = evidence.extracted_identifier if evidence else attempt.confirmation_id_observed
        resume_ver = "v1"
        cover_ver: Optional[str] = None
        docs = list(document_versions or [])
        for d in docs:
            if d.get("document_type") == "resume" and d.get("version"):
                resume_ver = str(d["version"])
            if d.get("document_type") == "cover_letter" and d.get("version"):
                cover_ver = str(d["version"])

        handoff = Stage35HandoffContract(
            submission_intent_id=intent.id,
            application_intent_id=intent.application_intent_id,
            canonical_job_id=intent.canonical_job_id,
            canonical_job_version="v1",
            employer_id=intent.employer_id,
            employer_name=intent.employer_name or attempt.employer_name,
            career_strategy_ref=intent.career_strategy_id,
            applicant_profile_ref=intent.applicant_profile_id,
            submission_attempt_id=attempt.id,
            submission_outcome=SubmissionOutcomeClassification.CONFIRMED_SUBMITTED,
            confirmation_evidence_ref=evidence.id if evidence else None,
            employer_application_id=conf_id,
            actual_submission_timestamp=submitted_at,
            portal_id=intent.portal_id,
            resume_version=resume_ver,
            cover_letter_version=cover_ver,
            dossier_version=intent.dossier_version,
            authorization_ref=attempt.grant_ref,
            duplicate_protection_key=intent.duplicate_protection_key,
            reconciliation_state=reconciliation_state,
        )

        if existing:
            existing.attempt_id = attempt.id
            existing.confirmation_id = conf_id
            existing.evidence_ref = evidence.id if evidence else existing.evidence_ref
            existing.document_versions_json = docs
            existing.verification_state = verification_state.value
            existing.is_user_reported = is_user_reported
            existing.report_summary = report_summary
            existing.stage35_handoff_json = handoff.model_dump(mode="json")
            existing.submitted_at = submitted_at
            await session.flush()
            return existing

        receipt = ApplicationSubmissionReceiptModel(
            submission_intent_id=intent.id,
            application_intent_id=intent.application_intent_id,
            attempt_id=attempt.id,
            applicant_profile_id=intent.applicant_profile_id,
            canonical_job_id=intent.canonical_job_id,
            canonical_job_version="v1",
            employer_name=intent.employer_name or attempt.employer_name,
            portal_id=intent.portal_id,
            confirmation_id=conf_id,
            evidence_ref=evidence.id if evidence else None,
            document_versions_json=docs,
            verification_state=verification_state.value,
            is_user_reported=is_user_reported,
            report_summary=report_summary,
            stage35_handoff_json=handoff.model_dump(mode="json"),
            submitted_at=submitted_at,
        )
        session.add(receipt)
        await session.flush()
        return receipt


receipt_builder = ReceiptBuilder()
