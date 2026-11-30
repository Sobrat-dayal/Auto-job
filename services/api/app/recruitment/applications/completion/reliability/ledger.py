"""Durable Side-Effect Ledger & Outcome Uncertainty Reconciliation (Stage 33)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApplicationCompletionSideEffectModel
from app.recruitment.applications.completion.contracts import (
    CompletionSideEffectType,
    SideEffectOutcome,
)
from app.recruitment.applications.completion.errors import UnsafeRetryBlockedError


class SideEffectLedgerManager:
    """Persists external mutation attempts and enforces OutcomeUnknown reconciliation before retry."""

    async def record_attempt(
        self,
        session: AsyncSession,
        *,
        session_id: str,
        intent_id: str,
        step_key: str,
        field_id: Optional[str],
        action_type: str,
        side_effect_classification: CompletionSideEffectType,
        authorization_ref: Optional[str],
        input_fingerprint: str,
    ) -> ApplicationCompletionSideEffectModel:
        rec = ApplicationCompletionSideEffectModel(
            session_id=session_id,
            intent_id=intent_id,
            form_step_key=step_key,
            field_id=field_id,
            action_type=action_type,
            side_effect_classification=side_effect_classification.value,
            authorization_ref=authorization_ref,
            input_fingerprint=input_fingerprint,
            outcome=SideEffectOutcome.ATTEMPTED.value,
            retry_state="initial",
        )
        session.add(rec)
        await session.flush()
        return rec

    async def finalize_outcome(
        self,
        session: AsyncSession,
        rec: ApplicationCompletionSideEffectModel,
        *,
        outcome: SideEffectOutcome,
        evidence: str,
        retry_state: str = "none",
    ) -> None:
        rec.outcome = outcome.value
        rec.verification_evidence = evidence
        rec.retry_state = retry_state
        rec.ended_at = datetime.now(UTC)
        await session.flush()

    async def list_for_session(
        self, session: AsyncSession, session_id: str
    ) -> list[ApplicationCompletionSideEffectModel]:
        stmt = (
            select(ApplicationCompletionSideEffectModel)
            .where(ApplicationCompletionSideEffectModel.session_id == session_id)
            .order_by(desc(ApplicationCompletionSideEffectModel.started_at))
        )
        return list((await session.execute(stmt)).scalars().all())

    async def get_unknown_outcomes(
        self, session: AsyncSession, session_id: str
    ) -> list[ApplicationCompletionSideEffectModel]:
        stmt = select(ApplicationCompletionSideEffectModel).where(
            ApplicationCompletionSideEffectModel.session_id == session_id,
            ApplicationCompletionSideEffectModel.outcome == SideEffectOutcome.OUTCOME_UNKNOWN.value,
        )
        return list((await session.execute(stmt)).scalars().all())

    async def assert_safe_to_retry(
        self, session: AsyncSession, session_id: str, field_id: str
    ) -> None:
        stmt = select(ApplicationCompletionSideEffectModel).where(
            ApplicationCompletionSideEffectModel.session_id == session_id,
            ApplicationCompletionSideEffectModel.field_id == field_id,
            ApplicationCompletionSideEffectModel.outcome == SideEffectOutcome.OUTCOME_UNKNOWN.value,
        )
        unknowns = (await session.execute(stmt)).scalars().all()
        if unknowns:
            raise UnsafeRetryBlockedError(
                f"Blocked blind retry on field '{field_id}': prior external mutation ended in "
                "OutcomeUnknown and requires live portal reconciliation first."
            )


side_effect_ledger = SideEffectLedgerManager()
