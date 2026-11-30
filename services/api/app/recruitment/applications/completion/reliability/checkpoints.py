"""Persistent 8-Milestone Checkpoints & Crash Recovery Manager (Stage 33 + Stage 20 Integration)."""

from __future__ import annotations

import hashlib
import json
from typing import Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.computer.workflow_reliability.checkpoints.manager import CheckpointManager
from app.computer.workflow_reliability.contracts import CheckpointType
from app.db.models import (
    ApplicationCompletionCheckpointModel,
    ApplicationCompletionRecoveryEventModel,
    ApplicationCompletionSessionModel,
)


class CompletionCheckpointRecoveryManager:
    """Manages durable SQLite checkpoints + Stage 20 integrity hashes + safe crash reconciliation."""

    def __init__(self) -> None:
        self._stage20_mgr = CheckpointManager()

    async def save_checkpoint(
        self,
        session: AsyncSession,
        *,
        completion_session: ApplicationCompletionSessionModel,
        milestone_name: str,
        sequence_index: int,
        completed_action_ids: list[str],
        field_verifications: dict[str, str],
        attachment_states: dict[str, str],
        outstanding_reviews: list[str],
        side_effect_refs: list[str],
    ) -> ApplicationCompletionCheckpointModel:
        # Never persist secrets or raw sensitive answers inside checkpoint state!
        payload = {
            "session_id": completion_session.id,
            "milestone": milestone_name,
            "step": completion_session.current_step_key,
            "form_version": completion_session.form_version,
            "completed_action_ids": completed_action_ids,
            "field_verifications": field_verifications,
            "attachment_states": attachment_states,
            "outstanding_reviews": outstanding_reviews,
            "side_effect_refs": side_effect_refs,
        }
        state_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

        # Mirror into Stage 20 CheckpointManager for integrity continuity
        self._stage20_mgr.create_checkpoint(
            execution_id=completion_session.id,
            procedure_id=f"stage33_completion:{completion_session.intent_id}",
            procedure_version=completion_session.active_plan_version,
            step_index=sequence_index,
            checkpoint_type=CheckpointType.STEP,
            completed_step_ids=completed_action_ids,
            verified_outputs={"field_count": len(field_verifications), "attachment_count": len(attachment_states)},
            side_effect_ledger_ids=side_effect_refs,
            step_id=completion_session.current_step_key,
        )

        chk = ApplicationCompletionCheckpointModel(
            session_id=completion_session.id,
            milestone_name=milestone_name,
            sequence_index=sequence_index,
            plan_version=completion_session.active_plan_version,
            current_step_key=completion_session.current_step_key,
            form_schema_version=completion_session.form_version,
            completed_action_ids_json=completed_action_ids,
            field_verifications_json=field_verifications,
            attachment_states_json=attachment_states,
            outstanding_reviews_json=outstanding_reviews,
            side_effect_refs_json=side_effect_refs,
            authorization_snapshot_json={
                "grant_refs": completion_session.authorization_grant_refs_json or [],
                "policy_version": completion_session.policy_version,
            },
            state_hash=state_hash,
        )
        session.add(chk)
        await session.flush()
        completion_session.last_checkpoint_id = chk.id
        await session.flush()
        return chk

    async def get_latest_checkpoint(
        self, session: AsyncSession, session_id: str
    ) -> Optional[ApplicationCompletionCheckpointModel]:
        stmt = (
            select(ApplicationCompletionCheckpointModel)
            .where(ApplicationCompletionCheckpointModel.session_id == session_id)
            .order_by(desc(ApplicationCompletionCheckpointModel.sequence_index))
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def list_checkpoints(
        self, session: AsyncSession, session_id: str
    ) -> list[ApplicationCompletionCheckpointModel]:
        stmt = (
            select(ApplicationCompletionCheckpointModel)
            .where(ApplicationCompletionCheckpointModel.session_id == session_id)
            .order_by(ApplicationCompletionCheckpointModel.sequence_index.asc())
        )
        return list((await session.execute(stmt)).scalars().all())

    async def record_recovery_event(
        self,
        session: AsyncSession,
        *,
        session_id: str,
        checkpoint_id: Optional[str],
        failure_type: str,
        summary: str,
        reconciled_unknown_outcomes: int,
        resumed_from_step: Optional[str],
        outcome: str,
    ) -> ApplicationCompletionRecoveryEventModel:
        ev = ApplicationCompletionRecoveryEventModel(
            session_id=session_id,
            checkpoint_id=checkpoint_id,
            failure_type=failure_type,
            reconciliation_summary=summary,
            reconciled_unknown_outcomes=reconciled_unknown_outcomes,
            resumed_from_step=resumed_from_step,
            outcome=outcome,
        )
        session.add(ev)
        await session.flush()
        return ev


completion_recovery_manager = CompletionCheckpointRecoveryManager()
