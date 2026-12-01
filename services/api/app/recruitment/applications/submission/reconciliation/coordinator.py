"""Uncertain Outcome Reconciliation, Crash Recovery & Safe Retry Guard (Stage 34)."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationSubmissionAttemptEventModel,
    ApplicationSubmissionAttemptModel,
    ApplicationSubmissionAuditEventModel,
    ApplicationSubmissionBudgetReservationModel,
    ApplicationSubmissionConfirmationEvidenceModel,
    ApplicationSubmissionConfirmationIdentifierModel,
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionReconciliationCaseModel,
    ApplicationSubmissionReconciliationCheckModel,
    ApplicationSubmissionReviewRequestModel,
    ApplicationSubmissionSideEffectModel,
)
from app.events.models import EventType
from app.recruitment.applications.submission.budgets.controller import (
    submission_budget_controller,
)
from app.recruitment.applications.submission.confirmation.receipt import receipt_builder
from app.recruitment.applications.submission.contracts import (
    DispatchState,
    EvidenceVerificationState,
    ManualSubmissionRecordRequest,
    ReconciliationCheckRequest,
    ReconciliationResultState,
    SubmissionIntentState,
    SubmissionOutcomeClassification,
)
from app.recruitment.applications.submission.duplicates.reservations import (
    submission_reservation_manager,
)
from app.recruitment.applications.submission.errors import (
    DuplicateSubmissionError,
    ReconciliationNotFoundError,
    UnsafeRetrySubmissionError,
)
from app.recruitment.applications.submission.events import publish_submission_event
from app.recruitment.applications.submission.intents.registry import (
    submission_intent_registry,
)


def _strip_html(raw: str) -> str:
    text = re.sub(r"<script[^>]*>.*?</script>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


class ReconciliationCoordinator:
    """Reconciles uncertain submission outcomes without blind duplicate submission retries."""

    async def open_or_get_case(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        attempt: ApplicationSubmissionAttemptModel,
        uncertainty_reason: str,
        last_known_action: str,
        next_permitted_action: str = "run_authorized_reconciliation",
        create_review_request: bool = True,
        review_type: str = "outcome_reconciliation",
    ) -> ApplicationSubmissionReconciliationCaseModel:
        existing = (
            await session.execute(
                select(ApplicationSubmissionReconciliationCaseModel).where(
                    ApplicationSubmissionReconciliationCaseModel.attempt_id == attempt.id
                )
            )
        ).scalar_one_or_none()
        if existing:
            return existing

        case = ApplicationSubmissionReconciliationCaseModel(
            submission_intent_id=intent.id,
            attempt_id=attempt.id,
            uncertainty_reason=uncertainty_reason,
            last_known_action=last_known_action,
            result_state=ReconciliationResultState.STILL_UNKNOWN.value,
            next_permitted_action=next_permitted_action,
        )
        session.add(case)
        await session.flush()

        if create_review_request:
            session.add(
                ApplicationSubmissionReviewRequestModel(
                    submission_intent_id=intent.id,
                    attempt_id=attempt.id,
                    review_type=review_type,
                    title=f"Verify Uncertain Submission ({intent.employer_name or 'Employer'})",
                    details=uncertainty_reason,
                    scope_json={"reconciliation_case_id": case.id},
                    priority="high",
                    status="pending",
                )
            )

        session.add(
            ApplicationSubmissionAuditEventModel(
                submission_intent_id=intent.id,
                attempt_id=attempt.id,
                event_type=EventType.APPLICATION_SUBMISSION_RECONCILIATION_STARTED,
                actor="system",
                severity="warning",
                message=f"Opened reconciliation case: {uncertainty_reason}",
                details_json={"reconciliation_case_id": case.id, "last_known_action": last_known_action},
            )
        )
        await session.flush()

        await publish_submission_event(
            EventType.APPLICATION_SUBMISSION_RECONCILIATION_STARTED,
            {
                "submission_intent_id": intent.id,
                "attempt_id": attempt.id,
                "reconciliation_case_id": case.id,
            },
        )
        return case

    async def get_case_or_raise(
        self,
        session: AsyncSession,
        case_id: str,
    ) -> ApplicationSubmissionReconciliationCaseModel:
        case = (
            await session.execute(
                select(ApplicationSubmissionReconciliationCaseModel).where(
                    ApplicationSubmissionReconciliationCaseModel.id == case_id
                )
            )
        ).scalar_one_or_none()
        if not case:
            raise ReconciliationNotFoundError(f"Reconciliation case '{case_id}' was not found.")
        return case

    async def assert_safe_to_retry(
        self,
        session: AsyncSession,
        intent_id: str,
    ) -> Optional[str]:
        """Raises UnsafeRetrySubmissionError or DuplicateSubmissionError if retrying could duplicate an application."""
        attempts = (
            await session.execute(
                select(ApplicationSubmissionAttemptModel)
                .where(ApplicationSubmissionAttemptModel.submission_intent_id == intent_id)
                .order_by(desc(ApplicationSubmissionAttemptModel.attempt_number))
            )
        ).scalars().all()
        if not attempts:
            return None

        latest = attempts[0]
        if latest.outcome_classification == SubmissionOutcomeClassification.CONFIRMED_SUBMITTED.value:
            raise DuplicateSubmissionError(
                f"Attempt '{latest.id}' is already ConfirmedSubmitted; retry permanently blocked."
            )

        uncertain_outcomes = {
            SubmissionOutcomeClassification.OUTCOME_UNKNOWN.value,
            SubmissionOutcomeClassification.REQUIRES_RECONCILIATION.value,
            SubmissionOutcomeClassification.SUBMISSION_IN_PROGRESS.value,
        }
        if (
            latest.outcome_classification in uncertain_outcomes
            or latest.dispatch_state == DispatchState.DISPATCHED_AWAITING_OUTCOME.value
        ):
            case = (
                await session.execute(
                    select(ApplicationSubmissionReconciliationCaseModel).where(
                        ApplicationSubmissionReconciliationCaseModel.attempt_id == latest.id
                    )
                )
            ).scalar_one_or_none()
            if case and case.result_state == ReconciliationResultState.CONFIRMED_NOT_SUBMITTED.value:
                return latest.id
            raise UnsafeRetrySubmissionError(
                f"Cannot retry attempt '{latest.id}' while outcome is uncertain ('{latest.outcome_classification}'). "
                "Run reconciliation or obtain ConfirmedNotSubmitted resolution first."
            )

        if latest.outcome_classification in (
            SubmissionOutcomeClassification.DEFINITIVELY_NOT_SUBMITTED.value,
            SubmissionOutcomeClassification.VALIDATION_REJECTED_BEFORE_SUBMISSION.value,
            SubmissionOutcomeClassification.AUTHENTICATION_REQUIRED.value,
            SubmissionOutcomeClassification.ACCESS_REJECTED.value,
        ) and latest.dispatch_state == DispatchState.NOT_DISPATCHED.value:
            return latest.id

        # If dispatched earlier and not explicitly verified not submitted, require ConfirmedNotSubmitted
        case = (
            await session.execute(
                select(ApplicationSubmissionReconciliationCaseModel).where(
                    ApplicationSubmissionReconciliationCaseModel.attempt_id == latest.id
                )
            )
        ).scalar_one_or_none()
        if case and case.result_state == ReconciliationResultState.CONFIRMED_NOT_SUBMITTED.value:
            return latest.id

        raise UnsafeRetrySubmissionError(
            f"Attempt '{latest.id}' (dispatch='{latest.dispatch_state}', outcome='{latest.outcome_classification}') "
            "cannot be retried without confirmed non-submission."
        )

    async def run_reconciliation(
        self,
        session: AsyncSession,
        *,
        case_id: str,
        req: ReconciliationCheckRequest,
        actor_id: str,
        document_versions: Optional[list[dict[str, Any]]] = None,
    ) -> ApplicationSubmissionReconciliationCaseModel:
        case = await self.get_case_or_raise(session, case_id)
        intent = await submission_intent_registry.get_by_id_or_raise(session, case.submission_intent_id)
        attempt = (
            await session.execute(
                select(ApplicationSubmissionAttemptModel).where(
                    ApplicationSubmissionAttemptModel.id == case.attempt_id
                )
            )
        ).scalar_one()

        result_state = ReconciliationResultState.STILL_UNKNOWN
        observed_status = "uncertain"
        check_kind = "reconciliation_check"
        summary = "No conclusive submission evidence supplied."
        conf_id: Optional[str] = None
        verification_state = EvidenceVerificationState.UNCERTAIN
        is_user_reported = False

        # 1. Official Provider API status check
        if req.provider_status_payload is not None:
            check_kind = "official_provider_status"
            st = str(req.provider_status_payload.get("status") or "").lower()
            conf_id = req.provider_status_payload.get("confirmation_id") or req.provider_status_payload.get("application_id")
            if st in ("submitted", "received", "confirmed", "active"):
                result_state = ReconciliationResultState.CONFIRMED_PREVIOUSLY_SUBMITTED
                observed_status = st
                verification_state = EvidenceVerificationState.EXTERNALLY_VERIFIED
                summary = f"Official provider status confirmed prior application receipt (status='{st}')."
            elif st in ("not_submitted", "not_found", "none", "draft"):
                result_state = ReconciliationResultState.CONFIRMED_NOT_SUBMITTED
                observed_status = st
                summary = f"Official provider status confirmed application was NOT submitted (status='{st}')."
            elif st in ("unavailable", "timeout", "503"):
                result_state = ReconciliationResultState.PORTAL_UNAVAILABLE
                observed_status = st
                summary = "Employer provider status check unavailable; outcome remains uncertain."
            else:
                result_state = ReconciliationResultState.STILL_UNKNOWN
                observed_status = st or "unknown"
                summary = f"Provider status returned ambiguous state '{observed_status}'."

        # 2. Authorized Portal Dashboard HTML inspection
        elif req.portal_dashboard_html is not None:
            check_kind = "portal_dashboard_read"
            clean = _strip_html(req.portal_dashboard_html)
            lowered = clean.lower()
            if any(k in lowered for k in ("sign in", "log in required", "captcha", "verify you are human")):
                result_state = ReconciliationResultState.REQUIRES_AUTHENTICATION
                observed_status = "authentication_required"
                summary = "Portal dashboard requires user sign-in or CAPTCHA before reconciliation can verify status."
            elif any(
                k in lowered
                for k in (
                    "no application on file",
                    "have not applied",
                    "not submitted",
                    "draft application",
                    "application incomplete",
                )
            ):
                result_state = ReconciliationResultState.CONFIRMED_NOT_SUBMITTED
                observed_status = "not_submitted"
                summary = "Authorized portal dashboard confirms no submitted application exists on file."
            elif any(
                k in lowered
                for k in (
                    "application submitted",
                    "application received",
                    "applied on",
                    "under review",
                    "in review",
                    "received your application",
                    "thank you for applying",
                )
            ):
                result_state = ReconciliationResultState.CONFIRMED_PREVIOUSLY_SUBMITTED
                observed_status = "previously_submitted"
                verification_state = EvidenceVerificationState.EXTERNALLY_VERIFIED
                m = re.search(
                    r"(?:confirmation|application|reference)\s*(?:id|number|no\.?|#)\s*[:=#-]?\s*([A-Z0-9][A-Z0-9\-_]{3,35})",
                    clean,
                    re.IGNORECASE,
                )
                if m and m.group(1).upper() != intent.canonical_job_id.upper():
                    conf_id = m.group(1).strip()
                summary = "Authorized employer portal dashboard shows existing submitted application; duplicate retry blocked."
            else:
                result_state = ReconciliationResultState.STILL_UNKNOWN
                observed_status = "unrecognized_dashboard_state"
                summary = "Portal dashboard did not conclusively confirm or deny application receipt."

        # 3. Manual review decision
        elif req.manual_outcome:
            check_kind = "manual_user_resolution"
            is_user_reported = True
            mo = req.manual_outcome.lower().strip()
            if mo in ("confirmed_submitted", "previously_submitted", "submitted"):
                result_state = ReconciliationResultState.CONFIRMED_PREVIOUSLY_SUBMITTED
                observed_status = "user_confirmed_submitted"
                conf_id = req.manual_confirmation_id
                verification_state = EvidenceVerificationState.USER_REPORTED
                summary = req.notes or "User manually confirmed that the application was received by employer portal."
            elif mo in ("confirmed_not_submitted", "not_submitted"):
                result_state = ReconciliationResultState.CONFIRMED_NOT_SUBMITTED
                observed_status = "user_confirmed_not_submitted"
                summary = req.notes or "User verified that no application was submitted; safe retry unlocked."
            else:
                result_state = ReconciliationResultState.NEEDS_USER_REVIEW
                observed_status = mo
                summary = req.notes or "Reconciliation deferred for user review."

        session.add(
            ApplicationSubmissionReconciliationCheckModel(
                reconciliation_case_id=case.id,
                check_kind=check_kind,
                observed_status=observed_status,
                evidence_summary=summary,
                metadata_json={"actor_id": actor_id, "confirmation_id": conf_id},
            )
        )

        case.result_state = result_state.value
        case.last_checked_at = datetime.now(UTC)
        case.resolution_notes = summary
        if result_state == ReconciliationResultState.CONFIRMED_PREVIOUSLY_SUBMITTED:
            case.resolved_by = actor_id
            case.next_permitted_action = "none_submission_complete"
            await self._finalize_reconciled_confirmed(
                session=session,
                intent=intent,
                attempt=attempt,
                conf_id=conf_id,
                summary=summary,
                verification_state=verification_state,
                is_user_reported=is_user_reported,
                document_versions=document_versions,
            )
        elif result_state == ReconciliationResultState.CONFIRMED_NOT_SUBMITTED:
            case.resolved_by = actor_id
            case.next_permitted_action = "safe_retry_permitted"
            await self._finalize_reconciled_not_submitted(
                session=session,
                intent=intent,
                attempt=attempt,
                summary=summary,
            )
        else:
            case.next_permitted_action = "user_review_or_recheck_required"

        session.add(
            ApplicationSubmissionAuditEventModel(
                submission_intent_id=intent.id,
                attempt_id=attempt.id,
                event_type=EventType.APPLICATION_SUBMISSION_RECONCILIATION_COMPLETED,
                actor=actor_id,
                severity="info",
                message=f"Reconciliation completed -> '{result_state.value}': {summary}",
                details_json={"reconciliation_case_id": case.id, "result_state": result_state.value},
            )
        )
        await session.flush()

        await publish_submission_event(
            EventType.APPLICATION_SUBMISSION_RECONCILIATION_COMPLETED,
            {
                "submission_intent_id": intent.id,
                "attempt_id": attempt.id,
                "reconciliation_case_id": case.id,
                "result_state": result_state.value,
            },
        )
        return case

    async def _finalize_reconciled_confirmed(
        self,
        *,
        session: AsyncSession,
        intent: ApplicationSubmissionIntentModel,
        attempt: ApplicationSubmissionAttemptModel,
        conf_id: Optional[str],
        summary: str,
        verification_state: EvidenceVerificationState,
        is_user_reported: bool,
        document_versions: Optional[list[dict[str, Any]]],
    ) -> None:
        now = datetime.now(UTC)
        attempt.current_state = SubmissionIntentState.CONFIRMED_SUBMITTED.value
        attempt.outcome_classification = SubmissionOutcomeClassification.CONFIRMED_SUBMITTED.value
        attempt.outcome_summary = summary
        attempt.confirmation_id_observed = conf_id
        attempt.is_historical_immutable = True
        attempt.completed_at = attempt.completed_at or now

        ev_hash = hashlib.sha256(f"reconcile|{attempt.id}|{summary}|{conf_id or 'NONE'}".encode()).hexdigest()
        ev = ApplicationSubmissionConfirmationEvidenceModel(
            attempt_id=attempt.id,
            submission_intent_id=intent.id,
            employer_name=intent.employer_name or attempt.employer_name,
            canonical_job_id=intent.canonical_job_id,
            portal_id=intent.portal_id,
            observed_url=intent.approved_destination_url,
            evidence_type="user_reported" if is_user_reported else "reconciliation_verification",
            authoritative_message=summary,
            extracted_identifier=conf_id,
            identifier_absent=(conf_id is None),
            evidence_hash=ev_hash,
            verification_state=verification_state.value,
            metadata_json={"source": "reconciliation"},
        )
        session.add(ev)
        await session.flush()

        if conf_id:
            session.add(
                ApplicationSubmissionConfirmationIdentifierModel(
                    evidence_id=ev.id,
                    attempt_id=attempt.id,
                    identifier_value=conf_id,
                    identifier_kind="reconciled_confirmation_id",
                    source_label="reconciliation",
                    verified_not_job_posting_id=True,
                )
            )

        # Finalize side-effect, reservation, and budget
        se = (
            await session.execute(
                select(ApplicationSubmissionSideEffectModel).where(
                    ApplicationSubmissionSideEffectModel.attempt_id == attempt.id
                )
            )
        ).scalar_one_or_none()
        if se:
            se.outcome = "confirmed_reconciled"
            se.verification_evidence = summary
            se.finalized_at = now

        if intent.active_reservation_id:
            await submission_reservation_manager.release_or_finalize_reservation(
                session,
                intent.active_reservation_id,
                final_status="finalized_confirmed",
                attempt_id=attempt.id,
            )

        bres = (
            await session.execute(
                select(ApplicationSubmissionBudgetReservationModel)
                .where(ApplicationSubmissionBudgetReservationModel.submission_intent_id == intent.id)
                .order_by(desc(ApplicationSubmissionBudgetReservationModel.reserved_at))
            )
        ).scalars().first()
        if bres:
            await submission_budget_controller.settle_slot(session, bres, status="confirmed", attempt_id=attempt.id)

        await receipt_builder.build_or_get_receipt(
            session,
            intent=intent,
            attempt=attempt,
            evidence=ev,
            verification_state=verification_state,
            is_user_reported=is_user_reported,
            report_summary=summary,
            document_versions=document_versions,
            reconciliation_state=ReconciliationResultState.CONFIRMED_PREVIOUSLY_SUBMITTED.value,
        )

        # Resolve open review requests
        pending_reviews = (
            await session.execute(
                select(ApplicationSubmissionReviewRequestModel).where(
                    ApplicationSubmissionReviewRequestModel.submission_intent_id == intent.id,
                    ApplicationSubmissionReviewRequestModel.status == "pending",
                )
            )
        ).scalars().all()
        for rev in pending_reviews:
            rev.status = "resolved"
            rev.decision_notes = summary
            rev.resolved_at = now

        await submission_intent_registry.transition_state(
            session,
            intent,
            SubmissionIntentState.CONFIRMED_SUBMITTED,
            reason=summary,
            actor="reconciliation",
        )

    async def _finalize_reconciled_not_submitted(
        self,
        *,
        session: AsyncSession,
        intent: ApplicationSubmissionIntentModel,
        attempt: ApplicationSubmissionAttemptModel,
        summary: str,
    ) -> None:
        now = datetime.now(UTC)
        attempt.current_state = SubmissionIntentState.DEFINITIVELY_NOT_SUBMITTED.value
        attempt.outcome_classification = SubmissionOutcomeClassification.DEFINITIVELY_NOT_SUBMITTED.value
        attempt.outcome_summary = summary
        attempt.completed_at = attempt.completed_at or now

        se = (
            await session.execute(
                select(ApplicationSubmissionSideEffectModel).where(
                    ApplicationSubmissionSideEffectModel.attempt_id == attempt.id
                )
            )
        ).scalar_one_or_none()
        if se:
            se.outcome = "confirmed_not_submitted"
            se.verification_evidence = summary
            se.finalized_at = now

        if intent.active_reservation_id:
            await submission_reservation_manager.release_or_finalize_reservation(
                session,
                intent.active_reservation_id,
                final_status="released",
                attempt_id=attempt.id,
            )
            intent.active_reservation_id = None

        bres = (
            await session.execute(
                select(ApplicationSubmissionBudgetReservationModel)
                .where(ApplicationSubmissionBudgetReservationModel.submission_intent_id == intent.id)
                .order_by(desc(ApplicationSubmissionBudgetReservationModel.reserved_at))
            )
        ).scalars().first()
        if bres:
            await submission_budget_controller.settle_slot(session, bres, status="released", attempt_id=attempt.id)

        await submission_intent_registry.transition_state(
            session,
            intent,
            SubmissionIntentState.DEFINITIVELY_NOT_SUBMITTED,
            reason=summary,
            actor="reconciliation",
        )

    async def record_manual_user_submission(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        req: ManualSubmissionRecordRequest,
        actor_id: str,
        document_versions: Optional[list[dict[str, Any]]] = None,
    ) -> ApplicationSubmissionAttemptModel:
        """Records user-reported manual completion cleanly, never labeled externally_verified."""
        attempts_count = len(
            (
                await session.execute(
                    select(ApplicationSubmissionAttemptModel).where(
                        ApplicationSubmissionAttemptModel.submission_intent_id == intent.id
                    )
                )
            ).scalars().all()
        )
        now = datetime.now(UTC)
        attempt = ApplicationSubmissionAttemptModel(
            submission_intent_id=intent.id,
            attempt_number=attempts_count + 1,
            applicant_profile_id=intent.applicant_profile_id,
            canonical_job_id=intent.canonical_job_id,
            employer_name=intent.employer_name or "Employer",
            portal_id=intent.portal_id,
            destination_url=req.observed_url or intent.approved_destination_url,
            form_version=intent.form_version,
            payload_fingerprint=f"manual_{intent.id}",
            grant_ref=f"manual_user_{actor_id}",
            execution_method="manual_user_reported",
            current_state=SubmissionIntentState.CONFIRMED_SUBMITTED.value,
            dispatch_state=DispatchState.RESPONSE_RECEIVED.value,
            outcome_classification=SubmissionOutcomeClassification.CONFIRMED_SUBMITTED.value,
            outcome_summary=req.confirmation_text,
            confirmation_id_observed=req.confirmation_id,
            is_historical_immutable=True,
            dispatched_at=now,
            completed_at=now,
        )
        session.add(attempt)
        await session.flush()

        session.add(
            ApplicationSubmissionAttemptEventModel(
                attempt_id=attempt.id,
                submission_intent_id=intent.id,
                event_type="manual_user_submission_recorded",
                stage_label="confirmation",
                details=f"User manually completed and recorded submission ({actor_id}).",
            )
        )
        intent.active_attempt_id = attempt.id
        await session.flush()

        await self._finalize_reconciled_confirmed(
            session=session,
            intent=intent,
            attempt=attempt,
            conf_id=req.confirmation_id,
            summary=req.confirmation_text,
            verification_state=EvidenceVerificationState.USER_REPORTED,
            is_user_reported=True,
            document_versions=document_versions,
        )
        # Close open reconciliation cases if any
        cases = (
            await session.execute(
                select(ApplicationSubmissionReconciliationCaseModel).where(
                    ApplicationSubmissionReconciliationCaseModel.submission_intent_id == intent.id
                )
            )
        ).scalars().all()
        for c in cases:
            if c.result_state == ReconciliationResultState.STILL_UNKNOWN.value:
                c.result_state = ReconciliationResultState.CONFIRMED_PREVIOUSLY_SUBMITTED.value
                c.resolved_by = actor_id
                c.next_permitted_action = "none_submission_complete"
                c.resolution_notes = "Resolved via manual user submission record."
        await session.flush()
        return attempt


reconciliation_coordinator = ReconciliationCoordinator()
