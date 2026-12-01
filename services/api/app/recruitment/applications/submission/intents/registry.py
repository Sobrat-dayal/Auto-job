"""Stage 34 Submission Intent Registry, Canonical Cycle Key Builder & State Machine."""

from __future__ import annotations

import logging
from typing import Any, Optional
from urllib.parse import urlparse

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionIntentVersionModel,
)
from app.recruitment.applications.submission.contracts import (
    SubmissionAuthorizationMode,
    SubmissionIntentState,
)
from app.recruitment.applications.submission.errors import IntentNotFoundError

logger = logging.getLogger("autonom.recruitment.applications.submission.intents")


def build_duplicate_protection_key(
    applicant_profile_id: str,
    canonical_job_id: str,
    recruitment_cycle_ref: str = "cycle_default",
) -> str:
    """Canonical identity key uniting applicant, canonical job ID, and recruitment cycle (never job title)."""
    cycle = (recruitment_cycle_ref or "cycle_default").strip().lower()
    return f"{applicant_profile_id.strip()}::{canonical_job_id.strip()}::{cycle}"


class SubmissionIntentRegistry:
    """Creates, queries, and version-transitions Stage 34 Submission Intent records."""

    VALID_TRANSITIONS: dict[SubmissionIntentState, set[SubmissionIntentState]] = {
        SubmissionIntentState.CREATED: {
            SubmissionIntentState.AWAITING_PREFLIGHT,
            SubmissionIntentState.PREFLIGHT_RUNNING,
            SubmissionIntentState.BLOCKED_BY_POLICY,
            SubmissionIntentState.BLOCKED_AS_DUPLICATE,
            SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION,
            SubmissionIntentState.FAILED_BEFORE_SUBMISSION,
        },
        SubmissionIntentState.AWAITING_PREFLIGHT: {
            SubmissionIntentState.PREFLIGHT_RUNNING,
            SubmissionIntentState.BLOCKED_BY_POLICY,
            SubmissionIntentState.BLOCKED_AS_DUPLICATE,
            SubmissionIntentState.SUSPENDED,
            SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION,
        },
        SubmissionIntentState.PREFLIGHT_RUNNING: {
            SubmissionIntentState.PREFLIGHT_FAILED,
            SubmissionIntentState.AWAITING_AUTHORIZATION,
            SubmissionIntentState.AUTHORIZATION_VALID,
            SubmissionIntentState.BLOCKED_BY_POLICY,
            SubmissionIntentState.BLOCKED_AS_DUPLICATE,
            SubmissionIntentState.SUSPENDED,
        },
        SubmissionIntentState.PREFLIGHT_FAILED: {
            SubmissionIntentState.PREFLIGHT_RUNNING,
            SubmissionIntentState.AWAITING_AUTHORIZATION,
            SubmissionIntentState.BLOCKED_BY_POLICY,
            SubmissionIntentState.BLOCKED_AS_DUPLICATE,
            SubmissionIntentState.SUSPENDED,
            SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION,
            SubmissionIntentState.FAILED_BEFORE_SUBMISSION,
        },
        SubmissionIntentState.AWAITING_AUTHORIZATION: {
            SubmissionIntentState.AUTHORIZATION_VALID,
            SubmissionIntentState.PREFLIGHT_RUNNING,
            SubmissionIntentState.BLOCKED_BY_POLICY,
            SubmissionIntentState.SUSPENDED,
            SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION,
        },
        SubmissionIntentState.AUTHORIZATION_VALID: {
            SubmissionIntentState.RESERVED,
            SubmissionIntentState.READY_TO_SUBMIT,
            SubmissionIntentState.PREFLIGHT_RUNNING,
            SubmissionIntentState.BLOCKED_BY_POLICY,
            SubmissionIntentState.BLOCKED_AS_DUPLICATE,
            SubmissionIntentState.SUSPENDED,
            SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION,
        },
        SubmissionIntentState.RESERVED: {
            SubmissionIntentState.READY_TO_SUBMIT,
            SubmissionIntentState.SUBMITTING,
            SubmissionIntentState.SUSPENDED,
            SubmissionIntentState.BLOCKED_BY_POLICY,
            SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION,
            SubmissionIntentState.FAILED_BEFORE_SUBMISSION,
        },
        SubmissionIntentState.READY_TO_SUBMIT: {
            SubmissionIntentState.SUBMITTING,
            SubmissionIntentState.PREFLIGHT_RUNNING,
            SubmissionIntentState.SUSPENDED,
            SubmissionIntentState.BLOCKED_BY_POLICY,
            SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION,
            SubmissionIntentState.FAILED_BEFORE_SUBMISSION,
        },
        SubmissionIntentState.SUBMITTING: {
            SubmissionIntentState.AWAITING_OUTCOME,
            SubmissionIntentState.CONFIRMED_SUBMITTED,
            SubmissionIntentState.DEFINITIVELY_NOT_SUBMITTED,
            SubmissionIntentState.OUTCOME_UNKNOWN,
            SubmissionIntentState.REQUIRES_RECONCILIATION,
            SubmissionIntentState.SUSPENDED,
        },
        SubmissionIntentState.AWAITING_OUTCOME: {
            SubmissionIntentState.CONFIRMED_SUBMITTED,
            SubmissionIntentState.DEFINITIVELY_NOT_SUBMITTED,
            SubmissionIntentState.OUTCOME_UNKNOWN,
            SubmissionIntentState.REQUIRES_RECONCILIATION,
        },
        SubmissionIntentState.DEFINITIVELY_NOT_SUBMITTED: {
            SubmissionIntentState.PREFLIGHT_RUNNING,
            SubmissionIntentState.READY_TO_SUBMIT,
            SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION,
            SubmissionIntentState.FAILED_BEFORE_SUBMISSION,
        },
        SubmissionIntentState.OUTCOME_UNKNOWN: {
            SubmissionIntentState.REQUIRES_RECONCILIATION,
            SubmissionIntentState.CONFIRMED_SUBMITTED,
            SubmissionIntentState.DEFINITIVELY_NOT_SUBMITTED,
        },
        SubmissionIntentState.REQUIRES_RECONCILIATION: {
            SubmissionIntentState.CONFIRMED_SUBMITTED,
            SubmissionIntentState.DEFINITIVELY_NOT_SUBMITTED,
            SubmissionIntentState.OUTCOME_UNKNOWN,
            SubmissionIntentState.SUSPENDED,
        },
        SubmissionIntentState.SUSPENDED: {
            SubmissionIntentState.PREFLIGHT_RUNNING,
            SubmissionIntentState.AWAITING_PREFLIGHT,
            SubmissionIntentState.AWAITING_AUTHORIZATION,
            SubmissionIntentState.REQUIRES_RECONCILIATION,
            SubmissionIntentState.CONFIRMED_SUBMITTED,
            SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION,
        },
        SubmissionIntentState.BLOCKED_BY_POLICY: {
            SubmissionIntentState.PREFLIGHT_RUNNING,
            SubmissionIntentState.SUSPENDED,
            SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION,
        },
    }

    async def get_by_id(
        self, session: AsyncSession, submission_intent_id: str
    ) -> Optional[ApplicationSubmissionIntentModel]:
        res = await session.execute(
            select(ApplicationSubmissionIntentModel).where(
                ApplicationSubmissionIntentModel.id == submission_intent_id
            )
        )
        return res.scalar_one_or_none()

    async def get_by_id_or_raise(
        self, session: AsyncSession, submission_intent_id: str
    ) -> ApplicationSubmissionIntentModel:
        rec = await self.get_by_id(session, submission_intent_id)
        if not rec:
            raise IntentNotFoundError(f"Submission intent '{submission_intent_id}' not found.")
        return rec

    async def list_intents(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
        state: Optional[str] = None,
        owner_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[ApplicationSubmissionIntentModel]:
        stmt = select(ApplicationSubmissionIntentModel)
        if applicant_profile_id:
            stmt = stmt.where(
                ApplicationSubmissionIntentModel.applicant_profile_id == applicant_profile_id
            )
        if state:
            stmt = stmt.where(ApplicationSubmissionIntentModel.submission_state == state)
        if owner_id:
            stmt = stmt.where(ApplicationSubmissionIntentModel.owner_id == owner_id)
        res = await session.execute(
            stmt.order_by(desc(ApplicationSubmissionIntentModel.created_at)).limit(limit)
        )
        return list(res.scalars().all())

    async def create_intent(
        self,
        session: AsyncSession,
        *,
        application_intent_id: str,
        completion_session_id: Optional[str],
        owner_id: str,
        applicant_profile_id: str,
        canonical_job_id: str,
        recruitment_cycle_ref: str,
        employer_id: Optional[str],
        employer_name: Optional[str],
        job_title: Optional[str],
        portal_id: str,
        approved_destination_url: str,
        dossier_id: Optional[str],
        dossier_version: int,
        form_snapshot_id: Optional[str],
        form_version: int,
        policy_version: str,
        career_strategy_id: Optional[str],
        authorization_mode: SubmissionAuthorizationMode,
        actor: str = "system",
    ) -> ApplicationSubmissionIntentModel:
        parsed = urlparse(approved_destination_url)
        portal_origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else approved_destination_url
        dup_key = build_duplicate_protection_key(
            applicant_profile_id, canonical_job_id, recruitment_cycle_ref
        )

        rec = ApplicationSubmissionIntentModel(
            application_intent_id=application_intent_id,
            completion_session_id=completion_session_id,
            owner_id=owner_id,
            applicant_profile_id=applicant_profile_id,
            canonical_job_id=canonical_job_id,
            recruitment_cycle_ref=recruitment_cycle_ref,
            employer_id=employer_id,
            employer_name=employer_name,
            job_title=job_title,
            portal_id=portal_id,
            portal_origin=portal_origin,
            approved_destination_url=approved_destination_url,
            dossier_id=dossier_id,
            dossier_version=dossier_version,
            form_snapshot_id=form_snapshot_id,
            form_version=form_version,
            policy_version=policy_version,
            career_strategy_id=career_strategy_id,
            duplicate_protection_key=dup_key,
            authorization_mode=authorization_mode.value,
            authorization_state="unverified",
            submission_state=SubmissionIntentState.CREATED.value,
            version=1,
        )
        session.add(rec)
        await session.flush()

        session.add(
            ApplicationSubmissionIntentVersionModel(
                submission_intent_id=rec.id,
                version_number=1,
                from_state=None,
                to_state=SubmissionIntentState.CREATED.value,
                reason="Created Stage 34 submission intent bound to Stage 31/32/33 context.",
                actor=actor,
                snapshot_json={
                    "duplicate_protection_key": dup_key,
                    "portal_origin": portal_origin,
                    "dossier_version": dossier_version,
                    "form_version": form_version,
                },
            )
        )
        await session.flush()
        return rec

    async def transition_state(
        self,
        session: AsyncSession,
        rec: ApplicationSubmissionIntentModel,
        to_state: SubmissionIntentState,
        *,
        reason: str,
        actor: str = "system",
        error_message: Optional[str] = None,
        extra: Optional[dict[str, Any]] = None,
    ) -> None:
        from_state = SubmissionIntentState(rec.submission_state)
        if from_state == to_state and not error_message:
            return

        # Never leave CONFIRMED_SUBMITTED
        if from_state == SubmissionIntentState.CONFIRMED_SUBMITTED and to_state != SubmissionIntentState.CONFIRMED_SUBMITTED:
            return

        allowed = self.VALID_TRANSITIONS.get(from_state, set())
        if to_state not in allowed and to_state != SubmissionIntentState.SUSPENDED:
            logger.debug(
                "Cross-phase transition %s -> %s on submission_intent=%s",
                from_state.value,
                to_state.value,
                rec.id,
            )

        rec.submission_state = to_state.value
        rec.version += 1
        if error_message is not None:
            rec.error_message = error_message

        session.add(
            ApplicationSubmissionIntentVersionModel(
                submission_intent_id=rec.id,
                version_number=rec.version,
                from_state=from_state.value,
                to_state=to_state.value,
                reason=reason,
                actor=actor,
                snapshot_json=extra or {},
            )
        )
        await session.flush()


submission_intent_registry = SubmissionIntentRegistry()
