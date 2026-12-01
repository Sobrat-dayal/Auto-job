"""End-to-End Orchestration Service for Stage 34 Controlled Job Application Submission."""

from __future__ import annotations

import hashlib
import logging
from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationCompletionDocumentAttachmentModel,
    ApplicationCompletionSessionModel,
    ApplicationDossierModel,
    ApplicationIntentModel,
    ApplicationSubmissionAttemptEventModel,
    ApplicationSubmissionAttemptModel,
    ApplicationSubmissionAuditEventModel,
    ApplicationSubmissionAuthorizationLinkModel,
    ApplicationSubmissionConfirmationEvidenceModel,
    ApplicationSubmissionDuplicateCheckModel,
    ApplicationSubmissionErrorModel,
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionPreflightCheckModel,
    ApplicationSubmissionPreflightReportModel,
    ApplicationSubmissionReceiptModel,
    ApplicationSubmissionReconciliationCaseModel,
    ApplicationSubmissionReconciliationCheckModel,
    ApplicationSubmissionRecoveryCheckpointModel,
    ApplicationSubmissionResponseObservationModel,
    ApplicationSubmissionReviewRequestModel,
    ApplicationSubmissionWorkerLeaseModel,
    AuthorizationGrantRecord,
    CanonicalEmployerModel,
    CanonicalJobModel,
)
from app.events.models import EventType
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.applications.submission.budgets.controller import (
    submission_budget_controller,
)
from app.recruitment.applications.submission.confirmation.observer import (
    confirmation_observer,
)
from app.recruitment.applications.submission.confirmation.receipt import receipt_builder
from app.recruitment.applications.submission.contracts import (
    ApprovalDecisionRequest,
    DispatchState,
    DuplicateCheckSchema,
    EvidenceVerificationState,
    ExecuteSubmissionRequest,
    ManualSubmissionRecordRequest,
    PreflightCheckItemSchema,
    PreflightOutcome,
    ReconciliationCaseSchema,
    ReconciliationCheckRequest,
    ReconciliationResultState,
    RequestApprovalPayload,
    SubmissionAttemptSchema,
    SubmissionAuthorizationMode,
    SubmissionAuthorizationStatusSchema,
    SubmissionIntentCreateRequest,
    SubmissionIntentSchema,
    SubmissionIntentState,
    SubmissionOutcomeClassification,
    SubmissionOverviewStats,
    SubmissionPreflightReportSchema,
    SubmissionPreflightRequest,
    SubmissionReceiptSchema,
)
from app.recruitment.applications.submission.duplicates.checker import (
    duplicate_protection_checker,
)
from app.recruitment.applications.submission.duplicates.reservations import (
    submission_reservation_manager,
)
from app.recruitment.applications.submission.errors import (
    DestinationMismatchError,
    DuplicateSubmissionError,
    EmergencyStopSubmissionError,
    IntentNotFoundError,
    JobUnavailableError,
    PreflightFailedError,
    ProviderRateLimitError,
    SubmissionAuthorizationError,
    SubmissionError,
)
from app.recruitment.applications.submission.events import publish_submission_event
from app.recruitment.applications.submission.execution.executor import (
    controlled_submission_executor,
)
from app.recruitment.applications.submission.intents.registry import (
    submission_intent_registry,
)
from app.recruitment.applications.submission.permissions.gate import (
    submission_authorization_gate,
)
from app.recruitment.applications.submission.preflight.validator import (
    final_preflight_validator,
)
from app.recruitment.applications.submission.reconciliation.coordinator import (
    reconciliation_coordinator,
)

logger = logging.getLogger("autonom.recruitment.applications.submission.service")


def _compute_payload_fingerprint(
    *,
    intent: ApplicationSubmissionIntentModel,
    comp_sess: Optional[ApplicationCompletionSessionModel],
    override_html_fixture: Optional[str],
) -> str:
    raw = "|".join(
        [
            intent.id,
            intent.applicant_profile_id,
            intent.canonical_job_id,
            str(intent.dossier_version),
            str(intent.form_version),
            intent.approved_destination_url,
            str(comp_sess.id if comp_sess else "no_comp"),
            str(len(override_html_fixture or "")),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:48]


class ApplicationSubmissionService:
    """Authoritative orchestrator for safe, policy-governed Stage 34 application submission."""

    # -------------------------------------------------------------------------
    # Intent Management & Read Models
    # -------------------------------------------------------------------------

    async def create_intent(
        self,
        session: AsyncSession,
        req: SubmissionIntentCreateRequest,
        *,
        actor_id: str = "default_user",
    ) -> ApplicationSubmissionIntentModel:
        app_intent = (
            await session.execute(
                select(ApplicationIntentModel).where(
                    ApplicationIntentModel.id == req.application_intent_id
                )
            )
        ).scalar_one_or_none()
        if not app_intent:
            raise IntentNotFoundError(
                f"Stage 31 ApplicationIntent '{req.application_intent_id}' was not found."
            )
        submission_authorization_gate.assert_actor_ownership(app_intent.owner_id, actor_id)

        comp_sess: Optional[ApplicationCompletionSessionModel] = None
        if req.completion_session_id:
            comp_sess = (
                await session.execute(
                    select(ApplicationCompletionSessionModel).where(
                        ApplicationCompletionSessionModel.id == req.completion_session_id
                    )
                )
            ).scalar_one_or_none()
        else:
            comp_sess = (
                await session.execute(
                    select(ApplicationCompletionSessionModel)
                    .where(ApplicationCompletionSessionModel.intent_id == app_intent.id)
                    .order_by(desc(ApplicationCompletionSessionModel.updated_at))
                )
            ).scalars().first()

        dossier = (
            await session.execute(
                select(ApplicationDossierModel)
                .where(ApplicationDossierModel.intent_id == app_intent.id)
                .order_by(desc(ApplicationDossierModel.version_number))
            )
        ).scalars().first()
        job = (
            await session.execute(
                select(CanonicalJobModel).where(CanonicalJobModel.id == app_intent.canonical_job_id)
            )
        ).scalar_one_or_none()
        emp = (
            await session.execute(
                select(CanonicalEmployerModel).where(CanonicalEmployerModel.id == job.employer_id)
            )
        ).scalar_one_or_none() if (job and job.employer_id) else None
        cfg = await submission_budget_controller.get_settings(session)
        auth_mode = req.authorization_mode or SubmissionAuthorizationMode(cfg.default_autonomy_mode)
        dest_url = (
            req.target_url
            or (comp_sess.approved_destination_url if comp_sess else None)
            or (dossier.destination_url if dossier else None)
            or (job.primary_url if job else None)
            or "https://localhost/apply"
        )

        intent = await submission_intent_registry.create_intent(
            session,
            application_intent_id=app_intent.id,
            completion_session_id=comp_sess.id if comp_sess else None,
            owner_id=app_intent.owner_id,
            applicant_profile_id=app_intent.applicant_profile_id,
            canonical_job_id=app_intent.canonical_job_id,
            recruitment_cycle_ref=req.recruitment_cycle_ref,
            employer_id=job.employer_id if job else None,
            employer_name=(comp_sess.employer_name if comp_sess else None) or (emp.name if emp else None),
            job_title=(comp_sess.job_title if comp_sess else None) or (job.display_title if job else None),
            portal_id=(comp_sess.portal_id if comp_sess else "portal_generic_html"),
            approved_destination_url=dest_url,
            dossier_id=dossier.id if dossier else None,
            dossier_version=(dossier.version_number if dossier else 1),
            form_snapshot_id=(comp_sess.form_snapshot_id if comp_sess else None),
            form_version=(comp_sess.form_version if comp_sess else 1),
            policy_version=(comp_sess.policy_version if comp_sess else "v1"),
            career_strategy_id=app_intent.career_strategy_id,
            authorization_mode=auth_mode,
            actor=actor_id,
        )
        await session.commit()
        await publish_submission_event(
            EventType.APPLICATION_SUBMISSION_INTENT_CREATED,
            {
                "submission_intent_id": intent.id,
                "application_intent_id": intent.application_intent_id,
                "canonical_job_id": intent.canonical_job_id,
                "applicant_profile_id": intent.applicant_profile_id,
            },
        )
        return intent

    async def list_intents(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
        state: Optional[str] = None,
        owner_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[ApplicationSubmissionIntentModel]:
        return await submission_intent_registry.list_intents(
            session,
            applicant_profile_id=applicant_profile_id,
            state=state,
            owner_id=owner_id,
            limit=limit,
        )

    async def get_intent_or_raise(
        self,
        session: AsyncSession,
        intent_id: str,
        *,
        actor_id: Optional[str] = None,
    ) -> ApplicationSubmissionIntentModel:
        intent = await submission_intent_registry.get_by_id_or_raise(session, intent_id)
        if actor_id:
            submission_authorization_gate.assert_actor_ownership(intent.owner_id, actor_id)
        return intent

    async def serialize_intent(self, intent: ApplicationSubmissionIntentModel) -> SubmissionIntentSchema:
        return SubmissionIntentSchema(
            id=intent.id,
            application_intent_id=intent.application_intent_id,
            completion_session_id=intent.completion_session_id,
            owner_id=intent.owner_id,
            applicant_profile_id=intent.applicant_profile_id,
            canonical_job_id=intent.canonical_job_id,
            recruitment_cycle_ref=intent.recruitment_cycle_ref,
            employer_id=intent.employer_id,
            employer_name=intent.employer_name,
            job_title=intent.job_title,
            portal_id=intent.portal_id,
            portal_origin=intent.portal_origin,
            approved_destination_url=intent.approved_destination_url,
            dossier_id=intent.dossier_id,
            dossier_version=intent.dossier_version,
            form_snapshot_id=intent.form_snapshot_id,
            form_version=intent.form_version,
            policy_version=intent.policy_version,
            career_strategy_id=intent.career_strategy_id,
            duplicate_protection_key=intent.duplicate_protection_key,
            authorization_mode=SubmissionAuthorizationMode(intent.authorization_mode),
            authorization_state=intent.authorization_state,
            submission_state=SubmissionIntentState(intent.submission_state),
            active_attempt_id=intent.active_attempt_id,
            active_preflight_report_id=intent.active_preflight_report_id,
            active_reservation_id=intent.active_reservation_id,
            version=intent.version,
            error_message=intent.error_message,
            confirmed_submitted_at=intent.confirmed_submitted_at,
            created_at=intent.created_at,
            updated_at=intent.updated_at,
        )

    # -------------------------------------------------------------------------
    # Final 24-Check Preflight
    # -------------------------------------------------------------------------

    async def run_preflight(
        self,
        session: AsyncSession,
        intent_id: str,
        req: SubmissionPreflightRequest,
        *,
        actor_id: str = "default_user",
    ) -> SubmissionPreflightReportSchema:
        intent = await self.get_intent_or_raise(session, intent_id, actor_id=actor_id)
        if intent.submission_state in (SubmissionIntentState.CONFIRMED_SUBMITTED.value,):
            raise DuplicateSubmissionError(
                f"Submission intent '{intent.id}' is already ConfirmedSubmitted."
            )

        await submission_intent_registry.transition_state(
            session,
            intent,
            SubmissionIntentState.PREFLIGHT_RUNNING,
            reason="Running final 24-check submission preflight validation.",
            actor=actor_id,
        )

        report = await final_preflight_validator.run_preflight(
            session,
            intent=intent,
            actor_id=actor_id,
            grant_refs=req.grant_refs,
            revalidate_live_dom=req.revalidate_live_dom,
            check_job_status=req.check_job_status,
        )
        intent.active_preflight_report_id = report.id

        outcome = PreflightOutcome(report.outcome)
        if outcome == PreflightOutcome.BLOCKED_AS_DUPLICATE:
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.BLOCKED_AS_DUPLICATE, reason=report.summary, actor=actor_id
            )
        elif outcome == PreflightOutcome.BLOCKED_BY_POLICY:
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.BLOCKED_BY_POLICY, reason=report.summary, actor=actor_id
            )
        elif outcome in (PreflightOutcome.NEEDS_AUTHORIZATION, PreflightOutcome.NEEDS_SENSITIVE_APPROVAL):
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.AWAITING_AUTHORIZATION, reason=report.summary, actor=actor_id
            )
        elif outcome in (PreflightOutcome.PASSED, PreflightOutcome.PASSED_WITH_WARNINGS):
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.AUTHORIZATION_VALID, reason=report.summary, actor=actor_id
            )
        else:
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.PREFLIGHT_FAILED, reason=report.summary, actor=actor_id
            )

        await session.commit()

        evt = (
            EventType.APPLICATION_SUBMISSION_PREFLIGHT_PASSED
            if outcome in (PreflightOutcome.PASSED, PreflightOutcome.PASSED_WITH_WARNINGS)
            else EventType.APPLICATION_SUBMISSION_PREFLIGHT_FAILED
        )
        await publish_submission_event(
            evt,
            {
                "submission_intent_id": intent.id,
                "preflight_report_id": report.id,
                "outcome": report.outcome,
            },
        )
        return await self.get_preflight_report_schema(session, report.id)

    async def get_preflight_report_schema(
        self,
        session: AsyncSession,
        report_id: str,
    ) -> SubmissionPreflightReportSchema:
        report = (
            await session.execute(
                select(ApplicationSubmissionPreflightReportModel).where(
                    ApplicationSubmissionPreflightReportModel.id == report_id
                )
            )
        ).scalar_one_or_none()
        if not report:
            raise PreflightFailedError(f"Preflight report '{report_id}' not found.")
        checks = (
            await session.execute(
                select(ApplicationSubmissionPreflightCheckModel)
                .where(ApplicationSubmissionPreflightCheckModel.report_id == report.id)
                .order_by(ApplicationSubmissionPreflightCheckModel.check_number)
            )
        ).scalars().all()
        return SubmissionPreflightReportSchema(
            id=report.id,
            submission_intent_id=report.submission_intent_id,
            outcome=PreflightOutcome(report.outcome),
            summary=report.summary,
            version_bindings=dict(report.version_bindings_json or {}),
            blockers=list(report.blockers_json or []),
            warnings=list(report.warnings_json or []),
            passed_checks_count=report.passed_checks_count,
            failed_checks_count=report.failed_checks_count,
            is_invalidated=report.is_invalidated,
            invalidation_reason=report.invalidation_reason,
            expires_at=report.expires_at,
            checks=[
                PreflightCheckItemSchema(
                    check_number=c.check_number,
                    check_key=c.check_key,
                    title=c.title,
                    passed=c.passed,
                    severity=c.severity,
                    outcome_code=c.outcome_code,
                    evidence_summary=c.evidence_summary,
                    evidence_refs=dict(c.evidence_refs_json or {}),
                )
                for c in checks
            ],
            created_at=report.created_at,
        )

    # -------------------------------------------------------------------------
    # Authorization & Explicit Approval Gates
    # -------------------------------------------------------------------------

    async def get_authorization_status(
        self,
        session: AsyncSession,
        intent_id: str,
        *,
        grant_refs: Optional[list[str]] = None,
        actor_id: str = "default_user",
    ) -> SubmissionAuthorizationStatusSchema:
        intent = await self.get_intent_or_raise(session, intent_id, actor_id=actor_id)
        try:
            eval_res = await submission_authorization_gate.evaluate_submission_authority(
                session,
                intent=intent,
                actor_id=actor_id,
                grant_refs=grant_refs,
            )
            return SubmissionAuthorizationStatusSchema(
                submission_intent_id=intent.id,
                authorization_mode=SubmissionAuthorizationMode(intent.authorization_mode),
                authorized=bool(eval_res["authorized"]),
                requires_explicit_approval=bool(eval_res["requires_explicit_approval"]),
                grant_ref=eval_res.get("grant_ref"),
                grant_scope_summary=eval_res.get("grant_scope_summary"),
                emergency_stop_active=False,
                reason=str(eval_res["reason"]),
                pending_approval_id=eval_res.get("pending_approval_id"),
            )
        except EmergencyStopSubmissionError as exc:
            return SubmissionAuthorizationStatusSchema(
                submission_intent_id=intent.id,
                authorization_mode=SubmissionAuthorizationMode(intent.authorization_mode),
                authorized=False,
                requires_explicit_approval=True,
                emergency_stop_active=True,
                reason=str(exc),
            )
        except SubmissionAuthorizationError as exc:
            return SubmissionAuthorizationStatusSchema(
                submission_intent_id=intent.id,
                authorization_mode=SubmissionAuthorizationMode(intent.authorization_mode),
                authorized=False,
                requires_explicit_approval=True,
                emergency_stop_active=False,
                reason=str(exc),
            )

    async def request_approval(
        self,
        session: AsyncSession,
        intent_id: str,
        req: RequestApprovalPayload,
        *,
        actor_id: str = "default_user",
    ) -> ApplicationSubmissionAuthorizationLinkModel:
        intent = await self.get_intent_or_raise(session, intent_id, actor_id=actor_id)
        link = await submission_authorization_gate.create_approval_request(
            session,
            intent=intent,
            actor_id=actor_id,
            scope_notes=req.scope_notes,
            expires_hours=req.expires_hours,
        )
        await submission_intent_registry.transition_state(
            session,
            intent,
            SubmissionIntentState.AWAITING_AUTHORIZATION,
            reason=f"Requested explicit user submission approval ({link.id}).",
            actor=actor_id,
        )
        await session.commit()
        await publish_submission_event(
            EventType.APPLICATION_SUBMISSION_APPROVAL_REQUIRED,
            {"submission_intent_id": intent.id, "approval_id": link.id},
        )
        return link

    async def decide_approval(
        self,
        session: AsyncSession,
        approval_id: str,
        req: ApprovalDecisionRequest,
        *,
        actor_id: str = "default_user",
    ) -> ApplicationSubmissionAuthorizationLinkModel:
        link = await submission_authorization_gate.decide_approval(
            session,
            approval_id=approval_id,
            decision=req.decision,
            actor_id=actor_id,
            notes=req.notes,
            expires_hours=req.expires_hours,
        )
        intent = await submission_intent_registry.get_by_id_or_raise(session, link.submission_intent_id)
        submission_authorization_gate.assert_actor_ownership(intent.owner_id, actor_id)
        dec = req.decision.lower().strip()
        if dec == "approved":
            intent.authorization_state = "approved"
            intent.active_preflight_report_id = None
            await submission_intent_registry.transition_state(
                session,
                intent,
                SubmissionIntentState.AUTHORIZATION_VALID,
                reason=f"Explicit user approval granted ({link.id}).",
                actor=actor_id,
            )
            evt = EventType.APPLICATION_SUBMISSION_AUTHORIZATION_VALIDATED
        elif dec == "rejected":
            intent.authorization_state = "rejected"
            await submission_intent_registry.transition_state(
                session,
                intent,
                SubmissionIntentState.BLOCKED_BY_POLICY,
                reason=f"User rejected submission approval ({link.id}).",
                actor=actor_id,
            )
            evt = EventType.APPLICATION_SUBMISSION_DEFINITIVELY_FAILED
        else:
            intent.authorization_state = "revoked"
            await submission_intent_registry.transition_state(
                session,
                intent,
                SubmissionIntentState.SUSPENDED,
                reason=f"User revoked submission approval ({link.id}).",
                actor=actor_id,
            )
            evt = EventType.APPLICATION_SUBMISSION_SUSPENDED

        await session.commit()
        await publish_submission_event(
            evt,
            {"submission_intent_id": intent.id, "approval_id": link.id, "decision": dec},
        )
        return link

    # -------------------------------------------------------------------------
    # Pause / Cancel Before External Dispatch
    # -------------------------------------------------------------------------

    async def pause_before_submission(
        self,
        session: AsyncSession,
        intent_id: str,
        *,
        actor_id: str = "default_user",
        reason: str = "Paused before submission dispatch.",
    ) -> ApplicationSubmissionIntentModel:
        intent = await self.get_intent_or_raise(session, intent_id, actor_id=actor_id)
        await submission_intent_registry.transition_state(
            session, intent, SubmissionIntentState.SUSPENDED, reason=reason, actor=actor_id
        )
        await session.commit()
        return intent

    async def cancel_before_submission(
        self,
        session: AsyncSession,
        intent_id: str,
        *,
        actor_id: str = "default_user",
        reason: str = "Cancelled before external submission.",
    ) -> ApplicationSubmissionIntentModel:
        intent = await self.get_intent_or_raise(session, intent_id, actor_id=actor_id)
        if intent.submission_state == SubmissionIntentState.CONFIRMED_SUBMITTED.value:
            raise DuplicateSubmissionError("Cannot cancel an already ConfirmedSubmitted application.")
        # Refuse cancelling if an external click has already been dispatched and outcome is pending
        attempts = (
            await session.execute(
                select(ApplicationSubmissionAttemptModel).where(
                    ApplicationSubmissionAttemptModel.submission_intent_id == intent.id
                )
            )
        ).scalars().all()
        for a in attempts:
            if a.dispatch_state == DispatchState.DISPATCHED_AWAITING_OUTCOME.value and a.outcome_classification != SubmissionOutcomeClassification.DEFINITIVELY_NOT_SUBMITTED.value:
                raise SubmissionError(
                    "Submission was already dispatched; run reconciliation instead of cancelling.",
                    code="CANCEL_BLOCKED_AFTER_DISPATCH",
                )

        if intent.active_reservation_id:
            await submission_reservation_manager.release_or_finalize_reservation(
                session, intent.active_reservation_id, final_status="released"
            )
            intent.active_reservation_id = None

        await submission_intent_registry.transition_state(
            session, intent, SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION, reason=reason, actor=actor_id
        )
        await session.commit()
        return intent

    # -------------------------------------------------------------------------
    # Atomic Controlled Submission Execution
    # -------------------------------------------------------------------------

    async def _get_dossier_docs(
        self,
        session: AsyncSession,
        intent: ApplicationSubmissionIntentModel,
    ) -> list[dict[str, Any]]:
        docs: list[dict[str, Any]] = []
        if intent.completion_session_id:
            atts = (
                await session.execute(
                    select(ApplicationCompletionDocumentAttachmentModel).where(
                        ApplicationCompletionDocumentAttachmentModel.session_id == intent.completion_session_id
                    )
                )
            ).scalars().all()
            for a in atts:
                docs.append(
                    {
                        "document_type": a.document_type,
                        "version": str(a.artifact_version or 1),
                        "title": a.filename,
                        "artifact_id": a.artifact_id,
                        "checksum": a.actual_sha256 or a.expected_sha256,
                    }
                )
        if not docs and intent.dossier_id:
            d = await dossier_builder.get_by_id(session, intent.dossier_id)
            if d:
                if d.selected_resume_id:
                    docs.append(
                        {
                            "document_type": "resume",
                            "version": str(d.selected_resume_version or intent.dossier_version),
                            "artifact_id": d.selected_resume_id,
                            "checksum": d.selected_resume_hash,
                        }
                    )
                if d.selected_cover_letter_id:
                    docs.append(
                        {
                            "document_type": "cover_letter",
                            "version": str(d.selected_cover_letter_version or 1),
                            "artifact_id": d.selected_cover_letter_id,
                        }
                    )
        return docs

    async def execute_submission(
        self,
        session: AsyncSession,
        intent_id: str,
        req: ExecuteSubmissionRequest,
        *,
        actor_id: str = "default_user",
        worker_id: str = "submission_worker_primary",
    ) -> SubmissionAttemptSchema:
        intent = await self.get_intent_or_raise(session, intent_id, actor_id=actor_id)
        if intent.submission_state == SubmissionIntentState.CONFIRMED_SUBMITTED.value:
            raise DuplicateSubmissionError(
                f"Duplicate blocked: intent '{intent.id}' is already ConfirmedSubmitted."
            )

        # 0. Emergency Stop & Mode guard BEFORE any action
        mode = SubmissionAuthorizationMode(intent.authorization_mode)
        submission_authorization_gate.assert_emergency_stop_and_mode_clear(mode)

        # 1. Safe Retry Check if prior attempt exists
        retry_parent_id = await reconciliation_coordinator.assert_safe_to_retry(session, intent.id)

        # 2. Check active provider rate-limit cooldown
        plat_key = (intent.portal_id or "portal_generic_html").strip().lower()
        cooldown = await submission_budget_controller.check_rate_limit_cooldown(session, plat_key)
        if cooldown:
            raise ProviderRateLimitError(
                f"Portal '{plat_key}' is cooling down until {cooldown.isoformat()} after HTTP 429.",
                retry_after_seconds=60,
            )

        # 3. Verify fresh non-expired preflight OR run final 24-check preflight right now
        report: Optional[ApplicationSubmissionPreflightReportModel] = None
        if intent.active_preflight_report_id and not req.bypass_preflight_cache:
            report = (
                await session.execute(
                    select(ApplicationSubmissionPreflightReportModel).where(
                        ApplicationSubmissionPreflightReportModel.id == intent.active_preflight_report_id
                    )
                )
            ).scalar_one_or_none()
            if report:
                exp = report.expires_at.replace(tzinfo=UTC) if report.expires_at.tzinfo is None else report.expires_at
                if report.is_invalidated or exp <= datetime.now(UTC) or report.outcome not in (
                    PreflightOutcome.PASSED.value,
                    PreflightOutcome.PASSED_WITH_WARNINGS.value,
                ):
                    report = None

        if report is None:
            report = await final_preflight_validator.run_preflight(
                session,
                intent=intent,
                actor_id=actor_id,
                grant_refs=req.grant_refs,
                revalidate_live_dom=True,
                check_job_status=True,
            )
            intent.active_preflight_report_id = report.id
            await session.flush()

        p_outcome = PreflightOutcome(report.outcome)
        if p_outcome == PreflightOutcome.BLOCKED_AS_DUPLICATE:
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.BLOCKED_AS_DUPLICATE, reason=report.summary, actor=actor_id
            )
            await session.commit()
            raise DuplicateSubmissionError(report.summary)
        if p_outcome == PreflightOutcome.BLOCKED_BY_POLICY:
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.BLOCKED_BY_POLICY, reason=report.summary, actor=actor_id
            )
            await session.commit()
            raise SubmissionAuthorizationError(report.summary)
        if p_outcome == PreflightOutcome.JOB_UNAVAILABLE:
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.FAILED_BEFORE_SUBMISSION, reason=report.summary, actor=actor_id
            )
            await session.commit()
            raise JobUnavailableError(report.summary)
        if p_outcome == PreflightOutcome.DESTINATION_MISMATCH:
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.PREFLIGHT_FAILED, reason=report.summary, actor=actor_id
            )
            await session.commit()
            raise DestinationMismatchError(report.summary)
        if p_outcome in (PreflightOutcome.NEEDS_AUTHORIZATION, PreflightOutcome.NEEDS_SENSITIVE_APPROVAL):
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.AWAITING_AUTHORIZATION, reason=report.summary, actor=actor_id
            )
            await session.commit()
            raise SubmissionAuthorizationError(report.summary)
        if p_outcome not in (PreflightOutcome.PASSED, PreflightOutcome.PASSED_WITH_WARNINGS):
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.PREFLIGHT_FAILED, reason=report.summary, actor=actor_id
            )
            await session.commit()
            raise PreflightFailedError(report.summary)

        # 4. Evaluate final authorization grant
        auth_eval = await submission_authorization_gate.evaluate_submission_authority(
            session,
            intent=intent,
            actor_id=actor_id,
            grant_refs=req.grant_refs,
            require_legal_scope=False,
        )
        if not auth_eval["authorized"]:
            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.AWAITING_AUTHORIZATION, reason=str(auth_eval["reason"]), actor=actor_id
            )
            await session.commit()
            raise SubmissionAuthorizationError(str(auth_eval["reason"]))

        grant_ref = str(auth_eval["grant_ref"] or "authorized")

        # 5. Double-check duplicate risk right before reserving slot
        await duplicate_protection_checker.check_and_record(
            session,
            intent=intent,
            block_possible_duplicates=(await submission_budget_controller.get_settings(session)).block_possible_duplicates,
        )

        # 6. Acquire atomic worker lease AND unique duplicate-protection reservation AND budget slot
        lease = await submission_reservation_manager.acquire_worker_lease(
            session,
            submission_intent_id=intent.id,
            owner_agent_id=worker_id,
            attempt_id=None,
        )
        try:
            reservation = await submission_reservation_manager.acquire_atomic_reservation(
                session,
                intent=intent,
                authorization_ref=grant_ref,
                worker_id=worker_id,
            )
            intent.active_reservation_id = reservation.id

            bres = await submission_budget_controller.reserve_slot(
                session,
                intent=intent,
                raise_on_exhausted=True,
            )

            comp_sess = (
                await session.execute(
                    select(ApplicationCompletionSessionModel).where(
                        ApplicationCompletionSessionModel.id == intent.completion_session_id
                    )
                )
            ).scalar_one_or_none() if intent.completion_session_id else None

            prior_attempts = (
                await session.execute(
                    select(ApplicationSubmissionAttemptModel).where(
                        ApplicationSubmissionAttemptModel.submission_intent_id == intent.id
                    )
                )
            ).scalars().all()
            attempt_num = len(prior_attempts) + 1
            fp = _compute_payload_fingerprint(
                intent=intent,
                comp_sess=comp_sess,
                override_html_fixture=req.override_html_fixture,
            )
            idem_key = f"sub_{intent.duplicate_protection_key}_{attempt_num}"

            attempt, side_effect = await controlled_submission_executor.create_write_ahead_attempt(
                session,
                intent=intent,
                attempt_number=attempt_num,
                payload_fingerprint=fp,
                grant_ref=grant_ref,
                browser_session_id=comp_sess.browser_session_id if comp_sess else None,
                worker_lease_id=lease.id,
                execution_method=req.preferred_method,
                idempotency_key=idem_key,
                provider_supports_idempotency=req.provider_idempotency_supported,
                retry_parent_attempt_id=retry_parent_id,
            )
            lease.attempt_id = attempt.id
            intent.active_attempt_id = attempt.id

            await submission_intent_registry.transition_state(
                session, intent, SubmissionIntentState.SUBMITTING, reason="Atomic slot reserved; initiating single dispatch.", actor=worker_id
            )
            await submission_reservation_manager.save_checkpoint(
                session,
                submission_intent_id=intent.id,
                attempt_id=attempt.id,
                milestone_name="write_ahead_reserved",
                submission_state=SubmissionIntentState.SUBMITTING.value,
                dispatch_state=DispatchState.NOT_DISPATCHED.value,
                metadata={"grant_ref": grant_ref, "reservation_id": reservation.id},
            )
            await session.commit()

            await publish_submission_event(
                EventType.APPLICATION_SUBMISSION_ACTION_STARTED,
                {"submission_intent_id": intent.id, "attempt_id": attempt.id, "attempt_number": attempt_num},
            )

            # 7. Execute controlled single dispatch
            cfg = await submission_budget_controller.get_settings(session)
            try:
                obs = await controlled_submission_executor.execute_controlled_submission(
                    session,
                    intent=intent,
                    comp_sess=comp_sess,
                    attempt=attempt,
                    side_effect=side_effect,
                    actor_id=actor_id,
                    grant_refs=req.grant_refs,
                    preferred_method=req.preferred_method,
                    provider_api_endpoint=req.provider_api_endpoint,
                    target_submit_selector=req.target_submit_selector,
                    override_html_fixture=req.override_html_fixture,
                    simulate_timeout_after_dispatch=req.simulate_timeout_after_dispatch,
                    simulate_timeout_before_dispatch=req.simulate_timeout_before_dispatch,
                    simulate_crash_after_click=req.simulate_crash_after_click,
                    simulate_rate_limit_http429=req.simulate_rate_limit_http429,
                    capture_screenshot=cfg.capture_confirmation_screenshot,
                )
            except ProviderRateLimitError as exc:
                attempt.current_state = "suspended"
                attempt.outcome_classification = SubmissionOutcomeClassification.DEFINITIVELY_NOT_SUBMITTED.value
                attempt.outcome_summary = str(exc)
                attempt.completed_at = datetime.now(UTC)
                side_effect.outcome = "rate_limited_http_429"
                side_effect.verification_evidence = str(exc)
                side_effect.finalized_at = datetime.now(UTC)
                await submission_budget_controller.settle_slot(
                    session, bres, status="cooldown", attempt_id=attempt.id, cooldown_seconds=exc.retry_after_seconds
                )
                await submission_reservation_manager.release_or_finalize_reservation(
                    session, reservation.id, final_status="released", attempt_id=attempt.id
                )
                intent.active_reservation_id = None
                session.add(
                    ApplicationSubmissionErrorModel(
                        submission_intent_id=intent.id,
                        attempt_id=attempt.id,
                        error_code="RATE_LIMITED_HTTP_429",
                        category="rate_limit",
                        message=str(exc),
                        is_recoverable=True,
                        details_json={"retry_after_seconds": exc.retry_after_seconds},
                    )
                )
                await submission_intent_registry.transition_state(
                    session, intent, SubmissionIntentState.SUSPENDED, reason=str(exc), actor=worker_id, error_message=str(exc)
                )
                await session.commit()
                await publish_submission_event(
                    EventType.APPLICATION_SUBMISSION_SUSPENDED,
                    {"submission_intent_id": intent.id, "attempt_id": attempt.id, "retry_after_seconds": exc.retry_after_seconds},
                )
                raise
            except (DestinationMismatchError, SubmissionAuthorizationError) as exc:
                attempt.current_state = "failed_before_submission"
                attempt.outcome_classification = SubmissionOutcomeClassification.DEFINITIVELY_NOT_SUBMITTED.value
                attempt.outcome_summary = str(exc)
                attempt.completed_at = datetime.now(UTC)
                side_effect.outcome = "blocked_before_dispatch"
                side_effect.verification_evidence = str(exc)
                side_effect.finalized_at = datetime.now(UTC)
                await submission_budget_controller.settle_slot(session, bres, status="released", attempt_id=attempt.id)
                await submission_reservation_manager.release_or_finalize_reservation(
                    session, reservation.id, final_status="released", attempt_id=attempt.id
                )
                intent.active_reservation_id = None
                session.add(
                    ApplicationSubmissionErrorModel(
                        submission_intent_id=intent.id,
                        attempt_id=attempt.id,
                        error_code=exc.code,
                        category="destination_or_auth",
                        message=str(exc),
                        is_recoverable=True,
                    )
                )
                session.add(
                    ApplicationSubmissionReviewRequestModel(
                        submission_intent_id=intent.id,
                        attempt_id=attempt.id,
                        review_type="destination_mismatch" if isinstance(exc, DestinationMismatchError) else "authorization_block",
                        title=f"Halted Submission ({intent.employer_name or 'Employer'})",
                        details=str(exc),
                        priority="high",
                        status="pending",
                    )
                )
                await submission_intent_registry.transition_state(
                    session, intent, SubmissionIntentState.BLOCKED_BY_POLICY, reason=str(exc), actor=worker_id, error_message=str(exc)
                )
                await session.commit()
                raise

            # 8. Strict Confirmation Observation & Outcome Classification
            obs_res = await confirmation_observer.observe_and_classify(
                session,
                intent=intent,
                attempt=attempt,
                obs=obs,
                is_user_reported=False,
            )
            classification: SubmissionOutcomeClassification = obs_res["classification"]
            evidence: Optional[ApplicationSubmissionConfirmationEvidenceModel] = obs_res["evidence"]
            reason_msg: str = obs_res["reason"]

            now = datetime.now(UTC)
            attempt.outcome_classification = classification.value
            attempt.outcome_summary = reason_msg
            attempt.completed_at = now
            attempt.confirmation_id_observed = evidence.extracted_identifier if evidence else None

            if classification == SubmissionOutcomeClassification.CONFIRMED_SUBMITTED:
                attempt.current_state = SubmissionIntentState.CONFIRMED_SUBMITTED.value
                attempt.is_historical_immutable = True
                side_effect.outcome = "confirmed_submitted"
                side_effect.verification_evidence = reason_msg
                side_effect.finalized_at = now

                await submission_budget_controller.settle_slot(session, bres, status="confirmed", attempt_id=attempt.id)
                await submission_reservation_manager.release_or_finalize_reservation(
                    session, reservation.id, final_status="finalized_confirmed", attempt_id=attempt.id
                )

                # Increment standing grant usage count if applicable
                if grant_ref and not grant_ref.startswith("approval:"):
                    g_row = (
                        await session.execute(
                            select(AuthorizationGrantRecord).where(AuthorizationGrantRecord.id == grant_ref)
                        )
                    ).scalar_one_or_none()
                    if g_row:
                        g_row.use_count += 1

                docs = await self._get_dossier_docs(session, intent)
                receipt = await receipt_builder.build_or_get_receipt(
                    session,
                    intent=intent,
                    attempt=attempt,
                    evidence=evidence,
                    verification_state=EvidenceVerificationState.EXTERNALLY_VERIFIED,
                    is_user_reported=False,
                    report_summary=reason_msg,
                    document_versions=docs,
                )
                intent.confirmed_submitted_at = now
                await submission_intent_registry.transition_state(
                    session, intent, SubmissionIntentState.CONFIRMED_SUBMITTED, reason=reason_msg, actor=worker_id
                )
                await submission_reservation_manager.save_checkpoint(
                    session,
                    submission_intent_id=intent.id,
                    attempt_id=attempt.id,
                    milestone_name="confirmed_submitted_receipt_saved",
                    submission_state=SubmissionIntentState.CONFIRMED_SUBMITTED.value,
                    dispatch_state=attempt.dispatch_state,
                    metadata={"receipt_id": receipt.id, "confirmation_id": receipt.confirmation_id},
                )
                await session.commit()

                await publish_submission_event(
                    EventType.APPLICATION_SUBMISSION_CONFIRMED,
                    {
                        "submission_intent_id": intent.id,
                        "attempt_id": attempt.id,
                        "receipt_id": receipt.id,
                        "confirmation_id": receipt.confirmation_id,
                    },
                )
                await publish_submission_event(
                    EventType.APPLICATION_SUBMISSION_RECEIPT_CREATED,
                    {"submission_intent_id": intent.id, "receipt_id": receipt.id},
                )

            elif classification in (
                SubmissionOutcomeClassification.OUTCOME_UNKNOWN,
                SubmissionOutcomeClassification.REQUIRES_RECONCILIATION,
            ):
                attempt.current_state = SubmissionIntentState.OUTCOME_UNKNOWN.value
                side_effect.outcome = "outcome_unknown"
                side_effect.verification_evidence = reason_msg

                # KEEP BOTH budget slot AND duplicate reservation locked in outcome_unknown!
                await submission_budget_controller.settle_slot(session, bres, status="outcome_unknown", attempt_id=attempt.id)
                await submission_reservation_manager.release_or_finalize_reservation(
                    session, reservation.id, final_status="outcome_unknown", attempt_id=attempt.id
                )

                last_action = (
                    "post_click_crash"
                    if obs.get("crashed_after_click")
                    else (
                        "unexpected_destination_redirect"
                        if obs_res.get("unexpected_origin")
                        else "dispatched_awaiting_confirmation"
                    )
                )
                rev_type = "destination_mismatch" if obs_res.get("unexpected_origin") else "outcome_reconciliation"
                case = await reconciliation_coordinator.open_or_get_case(
                    session,
                    intent=intent,
                    attempt=attempt,
                    uncertainty_reason=reason_msg,
                    last_known_action=last_action,
                    review_type=rev_type,
                )
                await submission_intent_registry.transition_state(
                    session, intent, SubmissionIntentState.OUTCOME_UNKNOWN, reason=reason_msg, actor=worker_id, error_message=reason_msg
                )
                await submission_reservation_manager.save_checkpoint(
                    session,
                    submission_intent_id=intent.id,
                    attempt_id=attempt.id,
                    milestone_name="outcome_unknown_reconciliation_opened",
                    submission_state=SubmissionIntentState.OUTCOME_UNKNOWN.value,
                    dispatch_state=attempt.dispatch_state,
                    metadata={"reconciliation_case_id": case.id},
                )
                await session.commit()
                await publish_submission_event(
                    EventType.APPLICATION_SUBMISSION_OUTCOME_UNKNOWN,
                    {
                        "submission_intent_id": intent.id,
                        "attempt_id": attempt.id,
                        "reconciliation_case_id": case.id,
                    },
                )

            else:
                # Definitively not submitted / validation rejected / auth gate before dispatch / job closed mid-flow
                is_auth_wall = classification == SubmissionOutcomeClassification.AUTHENTICATION_REQUIRED
                is_job_closed = bool(obs_res.get("job_closed_mid_flow"))
                attempt.current_state = (
                    SubmissionIntentState.SUSPENDED.value
                    if is_auth_wall
                    else SubmissionIntentState.DEFINITIVELY_NOT_SUBMITTED.value
                )
                side_effect.outcome = "definitively_not_submitted"
                side_effect.verification_evidence = reason_msg
                side_effect.finalized_at = now

                await submission_budget_controller.settle_slot(session, bres, status="released", attempt_id=attempt.id)
                await submission_reservation_manager.release_or_finalize_reservation(
                    session, reservation.id, final_status="released", attempt_id=attempt.id
                )
                intent.active_reservation_id = None

                if is_auth_wall:
                    session.add(
                        ApplicationSubmissionReviewRequestModel(
                            submission_intent_id=intent.id,
                            attempt_id=attempt.id,
                            review_type="auth_or_captcha_wall",
                            title=f"User Takeover Required ({intent.employer_name or 'Employer'})",
                            details=reason_msg,
                            priority="high",
                            status="pending",
                        )
                    )
                    target_state = SubmissionIntentState.SUSPENDED
                elif is_job_closed:
                    session.add(
                        ApplicationSubmissionErrorModel(
                            submission_intent_id=intent.id,
                            attempt_id=attempt.id,
                            error_code="JOB_CLOSED_MID_FLOW",
                            category="job_availability",
                            message=reason_msg,
                            is_recoverable=False,
                        )
                    )
                    target_state = SubmissionIntentState.FAILED_BEFORE_SUBMISSION
                else:
                    session.add(
                        ApplicationSubmissionErrorModel(
                            submission_intent_id=intent.id,
                            attempt_id=attempt.id,
                            error_code=classification.value.upper(),
                            category="pre_submission_rejection",
                            message=reason_msg,
                            is_recoverable=True,
                        )
                    )
                    target_state = SubmissionIntentState.DEFINITIVELY_NOT_SUBMITTED

                await submission_intent_registry.transition_state(
                    session, intent, target_state, reason=reason_msg, actor=worker_id, error_message=reason_msg
                )
                await session.commit()
                await publish_submission_event(
                    EventType.APPLICATION_SUBMISSION_DEFINITIVELY_FAILED,
                    {
                        "submission_intent_id": intent.id,
                        "attempt_id": attempt.id,
                        "classification": classification.value,
                    },
                )

            return self._serialize_attempt(attempt)
        finally:
            await submission_reservation_manager.release_worker_lease(session, intent.id)
            await session.commit()

    # -------------------------------------------------------------------------
    # Crash Recovery for Dangling Leases & Reconciliation Actions
    # -------------------------------------------------------------------------

    async def recover_stale_attempts(self, session: AsyncSession) -> int:
        """Detects expired worker leases whose attempts remained submitting/awaiting_outcome and opens reconciliation."""
        now = datetime.now(UTC)
        leases = (
            await session.execute(
                select(ApplicationSubmissionWorkerLeaseModel).where(
                    ApplicationSubmissionWorkerLeaseModel.is_active.is_(True)
                )
            )
        ).scalars().all()
        recovered = 0
        for lease in leases:
            exp = lease.expires_at.replace(tzinfo=UTC) if lease.expires_at.tzinfo is None else lease.expires_at
            if exp > now:
                continue
            lease.is_active = False
            if lease.attempt_id:
                attempt = (
                    await session.execute(
                        select(ApplicationSubmissionAttemptModel).where(
                            ApplicationSubmissionAttemptModel.id == lease.attempt_id
                        )
                    )
                ).scalar_one_or_none()
                if attempt and attempt.outcome_classification is None:
                    intent = await submission_intent_registry.get_by_id_or_raise(session, attempt.submission_intent_id)
                    attempt.outcome_classification = SubmissionOutcomeClassification.OUTCOME_UNKNOWN.value
                    attempt.current_state = SubmissionIntentState.OUTCOME_UNKNOWN.value
                    attempt.outcome_summary = "Worker lease expired before completion; crash recovery marked outcome unknown."
                    await reconciliation_coordinator.open_or_get_case(
                        session,
                        intent=intent,
                        attempt=attempt,
                        uncertainty_reason="Worker lease expired mid-attempt; external outcome unknown.",
                        last_known_action=f"dispatch_state={attempt.dispatch_state}",
                    )
                    await submission_intent_registry.transition_state(
                        session,
                        intent,
                        SubmissionIntentState.OUTCOME_UNKNOWN,
                        reason="Crash recovery opened reconciliation case after expired worker lease.",
                        actor="recovery_coordinator",
                    )
                    recovered += 1
        await session.commit()
        return recovered

    async def run_reconciliation(
        self,
        session: AsyncSession,
        case_id: str,
        req: ReconciliationCheckRequest,
        *,
        actor_id: str = "default_user",
    ) -> ReconciliationCaseSchema:
        case = await reconciliation_coordinator.get_case_or_raise(session, case_id)
        intent = await self.get_intent_or_raise(session, case.submission_intent_id, actor_id=actor_id)
        docs = await self._get_dossier_docs(session, intent)
        updated = await reconciliation_coordinator.run_reconciliation(
            session,
            case_id=case_id,
            req=req,
            actor_id=actor_id,
            document_versions=docs,
        )
        await session.commit()
        return await self._serialize_reconciliation_case(session, updated)

    async def record_manual_submission(
        self,
        session: AsyncSession,
        intent_id: str,
        req: ManualSubmissionRecordRequest,
        *,
        actor_id: str = "default_user",
    ) -> SubmissionAttemptSchema:
        intent = await self.get_intent_or_raise(session, intent_id, actor_id=actor_id)
        docs = await self._get_dossier_docs(session, intent)
        attempt = await reconciliation_coordinator.record_manual_user_submission(
            session,
            intent=intent,
            req=req,
            actor_id=actor_id,
            document_versions=docs,
        )
        await session.commit()
        return self._serialize_attempt(attempt)

    # -------------------------------------------------------------------------
    # Read Models: Attempts, Evidence, Receipts, Duplicates, Budgets, Diagnostics
    # -------------------------------------------------------------------------

    def _serialize_attempt(self, a: ApplicationSubmissionAttemptModel) -> SubmissionAttemptSchema:
        return SubmissionAttemptSchema(
            id=a.id,
            submission_intent_id=a.submission_intent_id,
            attempt_number=a.attempt_number,
            retry_parent_attempt_id=a.retry_parent_attempt_id,
            applicant_profile_id=a.applicant_profile_id,
            canonical_job_id=a.canonical_job_id,
            employer_name=a.employer_name,
            portal_id=a.portal_id,
            destination_url=a.destination_url,
            browser_session_id=a.browser_session_id,
            form_version=a.form_version,
            payload_fingerprint=a.payload_fingerprint,
            grant_ref=a.grant_ref,
            worker_lease_id=a.worker_lease_id,
            execution_method=a.execution_method,  # type: ignore[arg-type]
            idempotency_key=a.idempotency_key,
            provider_supports_idempotency=a.provider_supports_idempotency,
            current_state=a.current_state,
            dispatch_state=DispatchState(a.dispatch_state),
            outcome_classification=(
                SubmissionOutcomeClassification(a.outcome_classification)
                if a.outcome_classification
                else None
            ),
            outcome_summary=a.outcome_summary,
            confirmation_id_observed=a.confirmation_id_observed,
            is_historical_immutable=a.is_historical_immutable,
            started_at=a.started_at,
            dispatched_at=a.dispatched_at,
            completed_at=a.completed_at,
        )

    async def list_attempts(
        self,
        session: AsyncSession,
        intent_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[SubmissionAttemptSchema]:
        stmt = select(ApplicationSubmissionAttemptModel).order_by(desc(ApplicationSubmissionAttemptModel.started_at)).limit(limit)
        if intent_id:
            stmt = (
                select(ApplicationSubmissionAttemptModel)
                .where(ApplicationSubmissionAttemptModel.submission_intent_id == intent_id)
                .order_by(desc(ApplicationSubmissionAttemptModel.attempt_number))
                .limit(limit)
            )
        rows = (await session.execute(stmt)).scalars().all()
        return [self._serialize_attempt(r) for r in rows]

    async def get_attempt_detail(
        self,
        session: AsyncSession,
        attempt_id: str,
        *,
        actor_id: Optional[str] = None,
    ) -> dict[str, Any]:
        att = (
            await session.execute(
                select(ApplicationSubmissionAttemptModel).where(ApplicationSubmissionAttemptModel.id == attempt_id)
            )
        ).scalar_one_or_none()
        if not att:
            from app.recruitment.applications.submission.errors import AttemptNotFoundError
            raise AttemptNotFoundError(f"Submission attempt '{attempt_id}' not found.")
        if actor_id:
            await self.get_intent_or_raise(session, att.submission_intent_id, actor_id=actor_id)

        events = (
            await session.execute(
                select(ApplicationSubmissionAttemptEventModel)
                .where(ApplicationSubmissionAttemptEventModel.attempt_id == att.id)
                .order_by(ApplicationSubmissionAttemptEventModel.created_at)
            )
        ).scalars().all()
        observations = (
            await session.execute(
                select(ApplicationSubmissionResponseObservationModel).where(
                    ApplicationSubmissionResponseObservationModel.attempt_id == att.id
                )
            )
        ).scalars().all()
        evidences = (
            await session.execute(
                select(ApplicationSubmissionConfirmationEvidenceModel).where(
                    ApplicationSubmissionConfirmationEvidenceModel.attempt_id == att.id
                )
            )
        ).scalars().all()
        return {
            "attempt": self._serialize_attempt(att),
            "events": [
                {"id": e.id, "event_type": e.event_type, "stage_label": e.stage_label, "details": e.details, "created_at": e.created_at}
                for e in events
            ],
            "observations": [
                {
                    "id": o.id,
                    "observed_url": o.observed_url,
                    "redirect_chain": o.redirect_chain_json,
                    "http_status": o.http_status,
                    "page_title": o.page_title,
                    "confirmation_signal_detected": o.confirmation_signal_detected,
                    "validation_error_detected": o.validation_error_detected,
                    "auth_challenge_detected": o.auth_challenge_detected,
                    "access_rejected_detected": o.access_rejected_detected,
                    "unconfirmed_redirect_detected": o.unconfirmed_redirect_detected,
                    "rate_limit_detected": o.rate_limit_detected,
                    "redacted_text_preview": o.redacted_text_preview,
                    "observed_at": o.observed_at,
                }
                for o in observations
            ],
            "evidence": [
                {
                    "id": ev.id,
                    "attempt_id": ev.attempt_id,
                    "employer_name": ev.employer_name,
                    "canonical_job_id": ev.canonical_job_id,
                    "portal_id": ev.portal_id,
                    "observed_url": ev.observed_url,
                    "evidence_type": ev.evidence_type,
                    "authoritative_message": ev.authoritative_message,
                    "extracted_identifier": ev.extracted_identifier,
                    "identifier_absent": ev.identifier_absent,
                    "screenshot_path": ev.screenshot_path,
                    "evidence_hash": ev.evidence_hash,
                    "verification_state": EvidenceVerificationState(ev.verification_state),
                    "observed_at": ev.observed_at,
                }
                for ev in evidences
            ],
        }

    async def get_receipt_by_intent(
        self,
        session: AsyncSession,
        intent_id: str,
        *,
        actor_id: Optional[str] = None,
    ) -> Optional[SubmissionReceiptSchema]:
        if actor_id:
            await self.get_intent_or_raise(session, intent_id, actor_id=actor_id)
        rec = (
            await session.execute(
                select(ApplicationSubmissionReceiptModel).where(
                    ApplicationSubmissionReceiptModel.submission_intent_id == intent_id
                )
            )
        ).scalar_one_or_none()
        if not rec:
            return None
        return self._serialize_receipt(rec)

    def _serialize_receipt(self, rec: ApplicationSubmissionReceiptModel) -> SubmissionReceiptSchema:
        return SubmissionReceiptSchema(
            id=rec.id,
            submission_intent_id=rec.submission_intent_id,
            application_intent_id=rec.application_intent_id,
            attempt_id=rec.attempt_id,
            applicant_profile_id=rec.applicant_profile_id,
            canonical_job_id=rec.canonical_job_id,
            employer_name=rec.employer_name,
            portal_id=rec.portal_id,
            confirmation_id=rec.confirmation_id,
            evidence_ref=rec.evidence_ref,
            document_versions=list(rec.document_versions_json or []),
            verification_state=EvidenceVerificationState(rec.verification_state),
            is_user_reported=rec.is_user_reported,
            report_summary=rec.report_summary,
            stage35_handoff=rec.stage35_handoff_json,  # type: ignore[arg-type]
            submitted_at=rec.submitted_at,
            created_at=rec.created_at,
        )

    async def list_receipts(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[SubmissionReceiptSchema]:
        stmt = select(ApplicationSubmissionReceiptModel).order_by(desc(ApplicationSubmissionReceiptModel.submitted_at)).limit(limit)
        if applicant_profile_id:
            stmt = stmt.where(ApplicationSubmissionReceiptModel.applicant_profile_id == applicant_profile_id)
        rows = (await session.execute(stmt)).scalars().all()
        return [self._serialize_receipt(r) for r in rows]

    async def list_approvals(
        self,
        session: AsyncSession,
        *,
        status: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        stmt = select(ApplicationSubmissionAuthorizationLinkModel).order_by(
            desc(ApplicationSubmissionAuthorizationLinkModel.created_at)
        )
        if status:
            stmt = stmt.where(ApplicationSubmissionAuthorizationLinkModel.decision == status)
        rows = (await session.execute(stmt)).scalars().all()
        return [
            {
                "id": r.id,
                "submission_intent_id": r.submission_intent_id,
                "applicant_profile_id": r.applicant_profile_id,
                "employer_name": r.employer_name,
                "canonical_job_id": r.canonical_job_id,
                "portal_origin": r.portal_origin,
                "dossier_version": r.dossier_version,
                "authorization_mode": r.authorization_mode,
                "submission_action": r.submission_action,
                "grant_ref": r.grant_ref,
                "sensitive_statement_hashes": r.sensitive_statement_hashes_json,
                "scope": r.scope_json,
                "decision": r.decision,
                "actor": r.actor,
                "notes": r.notes,
                "is_revoked": r.is_revoked,
                "expires_at": r.expires_at,
                "decided_at": r.decided_at,
                "created_at": r.created_at,
            }
            for r in rows
        ]

    async def list_reconciliation_cases(
        self,
        session: AsyncSession,
        *,
        only_unresolved: bool = False,
    ) -> list[ReconciliationCaseSchema]:
        stmt = select(ApplicationSubmissionReconciliationCaseModel).order_by(
            desc(ApplicationSubmissionReconciliationCaseModel.updated_at)
        )
        if only_unresolved:
            stmt = stmt.where(
                ApplicationSubmissionReconciliationCaseModel.result_state.in_(
                    [
                        ReconciliationResultState.STILL_UNKNOWN.value,
                        ReconciliationResultState.NEEDS_USER_REVIEW.value,
                        ReconciliationResultState.REQUIRES_AUTHENTICATION.value,
                        ReconciliationResultState.PORTAL_UNAVAILABLE.value,
                    ]
                )
            )
        rows = (await session.execute(stmt)).scalars().all()
        return [await self._serialize_reconciliation_case(session, r) for r in rows]

    async def _serialize_reconciliation_case(
        self,
        session: AsyncSession,
        r: ApplicationSubmissionReconciliationCaseModel,
    ) -> ReconciliationCaseSchema:
        checks = (
            await session.execute(
                select(ApplicationSubmissionReconciliationCheckModel)
                .where(ApplicationSubmissionReconciliationCheckModel.reconciliation_case_id == r.id)
                .order_by(ApplicationSubmissionReconciliationCheckModel.checked_at)
            )
        ).scalars().all()
        return ReconciliationCaseSchema(
            id=r.id,
            submission_intent_id=r.submission_intent_id,
            attempt_id=r.attempt_id,
            uncertainty_reason=r.uncertainty_reason,
            last_known_action=r.last_known_action,
            result_state=ReconciliationResultState(r.result_state),
            next_permitted_action=r.next_permitted_action,
            last_checked_at=r.last_checked_at,
            resolved_by=r.resolved_by,
            resolution_notes=r.resolution_notes,
            checks=[
                {
                    "id": c.id,
                    "check_kind": c.check_kind,
                    "observed_status": c.observed_status,
                    "evidence_summary": c.evidence_summary,
                    "checked_at": c.checked_at,
                }
                for c in checks
            ],
            created_at=r.created_at,
            updated_at=r.updated_at,
        )

    async def list_duplicate_checks(
        self,
        session: AsyncSession,
        *,
        limit: int = 100,
    ) -> list[DuplicateCheckSchema]:
        rows = (
            await session.execute(
                select(ApplicationSubmissionDuplicateCheckModel)
                .order_by(desc(ApplicationSubmissionDuplicateCheckModel.checked_at))
                .limit(limit)
            )
        ).scalars().all()
        return [
            DuplicateCheckSchema(
                id=r.id,
                submission_intent_id=r.submission_intent_id,
                applicant_profile_id=r.applicant_profile_id,
                canonical_job_id=r.canonical_job_id,
                duplicate_protection_key=r.duplicate_protection_key,
                history_classification=r.history_classification,  # type: ignore[arg-type]
                has_duplicate_blocker=r.has_duplicate_blocker,
                related_job_ids=list(r.related_job_ids_json or []),
                related_attempt_ids=list(r.related_attempt_ids_json or []),
                reason=r.reason,
                checked_at=r.checked_at,
            )
            for r in rows
        ]

    async def get_overview_stats(self, session: AsyncSession) -> SubmissionOverviewStats:
        intents = (await session.execute(select(ApplicationSubmissionIntentModel))).scalars().all()
        approvals = (
            await session.execute(
                select(ApplicationSubmissionAuthorizationLinkModel).where(
                    ApplicationSubmissionAuthorizationLinkModel.decision == "pending"
                )
            )
        ).scalars().all()
        receipts = (await session.execute(select(ApplicationSubmissionReceiptModel))).scalars().all()
        budget_snap = await submission_budget_controller.get_snapshot(session)

        return SubmissionOverviewStats(
            status="operational",
            prepared_awaiting_submission=sum(
                1
                for i in intents
                if i.submission_state in (SubmissionIntentState.CREATED.value, SubmissionIntentState.AWAITING_PREFLIGHT.value, SubmissionIntentState.AWAITING_AUTHORIZATION.value)
            ),
            authorized_ready_count=sum(
                1 for i in intents if i.submission_state in (SubmissionIntentState.AUTHORIZATION_VALID.value, SubmissionIntentState.READY_TO_SUBMIT.value)
            ),
            pending_approvals_count=len(approvals),
            active_attempts_count=sum(
                1 for i in intents if i.submission_state in (SubmissionIntentState.SUBMITTING.value, SubmissionIntentState.AWAITING_OUTCOME.value)
            ),
            confirmed_submissions_count=sum(
                1 for i in intents if i.submission_state == SubmissionIntentState.CONFIRMED_SUBMITTED.value
            ),
            definitively_failed_count=sum(
                1
                for i in intents
                if i.submission_state in (SubmissionIntentState.DEFINITIVELY_NOT_SUBMITTED.value, SubmissionIntentState.FAILED_BEFORE_SUBMISSION.value, SubmissionIntentState.PREFLIGHT_FAILED.value)
            ),
            unknown_outcomes_count=sum(
                1
                for i in intents
                if i.submission_state in (SubmissionIntentState.OUTCOME_UNKNOWN.value, SubmissionIntentState.REQUIRES_RECONCILIATION.value)
            ),
            duplicate_blocks_count=sum(
                1 for i in intents if i.submission_state == SubmissionIntentState.BLOCKED_AS_DUPLICATE.value
            ),
            receipts_count=len(receipts),
            budget_daily_remaining=budget_snap.daily_remaining,
        )

    async def get_diagnostics(self, session: AsyncSession) -> dict[str, Any]:
        stats = await self.get_overview_stats(session)
        errors = (
            await session.execute(
                select(ApplicationSubmissionErrorModel).order_by(desc(ApplicationSubmissionErrorModel.created_at)).limit(25)
            )
        ).scalars().all()
        audits = (
            await session.execute(
                select(ApplicationSubmissionAuditEventModel).order_by(desc(ApplicationSubmissionAuditEventModel.created_at)).limit(40)
            )
        ).scalars().all()
        checkpoints = (
            await session.execute(
                select(ApplicationSubmissionRecoveryCheckpointModel).order_by(desc(ApplicationSubmissionRecoveryCheckpointModel.created_at)).limit(25)
            )
        ).scalars().all()
        reviews = (
            await session.execute(
                select(ApplicationSubmissionReviewRequestModel).order_by(desc(ApplicationSubmissionReviewRequestModel.created_at)).limit(25)
            )
        ).scalars().all()
        return {
            "overview": stats.model_dump(mode="json"),
            "recent_errors": [
                {
                    "id": e.id,
                    "submission_intent_id": e.submission_intent_id,
                    "error_code": e.error_code,
                    "category": e.category,
                    "message": e.message,
                    "is_recoverable": e.is_recoverable,
                    "created_at": e.created_at,
                }
                for e in errors
            ],
            "audit_events": [
                {
                    "id": a.id,
                    "submission_intent_id": a.submission_intent_id,
                    "event_type": a.event_type,
                    "actor": a.actor,
                    "severity": a.severity,
                    "message": a.message,
                    "created_at": a.created_at,
                }
                for a in audits
            ],
            "checkpoints": [
                {
                    "id": c.id,
                    "submission_intent_id": c.submission_intent_id,
                    "attempt_id": c.attempt_id,
                    "milestone_name": c.milestone_name,
                    "submission_state": c.submission_state,
                    "dispatch_state": c.dispatch_state,
                    "created_at": c.created_at,
                }
                for c in checkpoints
            ],
            "review_requests": [
                {
                    "id": r.id,
                    "submission_intent_id": r.submission_intent_id,
                    "review_type": r.review_type,
                    "title": r.title,
                    "status": r.status,
                    "priority": r.priority,
                    "created_at": r.created_at,
                }
                for r in reviews
            ],
        }


application_submission_service = ApplicationSubmissionService()
