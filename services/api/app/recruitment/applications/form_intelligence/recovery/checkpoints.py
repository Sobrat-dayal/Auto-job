"""Stage 20 Checkpoint Integration, Browser Crash Recovery, and Safe Cancellation (Stage 32)."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.computer.workflow_reliability.checkpoints.manager import CheckpointManager
from app.computer.workflow_reliability.contracts import CheckpointType
from app.db.models import (
    ApplicationFormAuditEventModel,
    ApplicationFormCheckpointModel,
    ApplicationFormInspectionModel,
)
from app.recruitment.applications.form_intelligence.contracts import InspectionStatus

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.recovery")


class FormInspectionRecoveryManager:
    """Coordinates durable inspection checkpoints, Stage 20 alignment, and safe recovery."""

    def __init__(self) -> None:
        self._stage20_mgr = CheckpointManager()

    async def save_checkpoint(
        self,
        session: AsyncSession,
        inspection_id: str,
        milestone_name: str,
        sequence_index: int,
        payload: dict[str, Any],
    ) -> ApplicationFormCheckpointModel:
        serialized = json.dumps(payload, sort_keys=True, default=str)
        state_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()

        # Record in Stage 20 reliability manager as well
        try:
            self._stage20_mgr.create_checkpoint(
                execution_id=inspection_id,
                procedure_id="stage32_form_inspection",
                step_index=sequence_index,
                checkpoint_type=CheckpointType.STEP,
                completed_step_ids=[milestone_name],
                verified_outputs={"milestone": milestone_name, "state_hash": state_hash},
            )
        except Exception as exc:
            logger.debug(f"Stage 20 checkpoint mirror warning: {exc}")

        chk = ApplicationFormCheckpointModel(
            inspection_id=inspection_id,
            milestone_name=milestone_name,
            sequence_index=sequence_index,
            state_hash=state_hash,
            state_payload_json=payload,
            is_recoverable=True,
        )
        session.add(chk)
        await session.flush()
        return chk

    async def get_checkpoints(
        self, session: AsyncSession, inspection_id: str
    ) -> list[ApplicationFormCheckpointModel]:
        stmt = (
            select(ApplicationFormCheckpointModel)
            .where(ApplicationFormCheckpointModel.inspection_id == inspection_id)
            .order_by(ApplicationFormCheckpointModel.sequence_index.asc(), ApplicationFormCheckpointModel.created_at.asc())
        )
        res = await session.execute(stmt)
        return list(res.scalars().all())

    async def recover_interrupted_inspection(
        self,
        session: AsyncSession,
        inspection: ApplicationFormInspectionModel,
    ) -> dict[str, Any]:
        """Reconciles durable checkpoints after a browser crash or backend restart without replaying unsafe actions."""
        checkpoints = await self.get_checkpoints(session, inspection.id)
        latest = checkpoints[-1] if checkpoints else None

        recovery_plan = {
            "inspection_id": inspection.id,
            "previous_status": inspection.status,
            "checkpoints_found": len(checkpoints),
            "latest_milestone": latest.milestone_name if latest else "none",
            "requires_browser_revalidation": True,
            "preserve_existing_snapshot": inspection.active_snapshot_id is not None,
            "replay_side_effects_blocked": True,
        }

        session.add(
            ApplicationFormAuditEventModel(
                inspection_id=inspection.id,
                intent_id=inspection.intent_id,
                event_type="inspection_recovered",
                actor="recovery_agent",
                severity="info",
                message=f"Recovered interrupted inspection '{inspection.id}' from milestone '{recovery_plan['latest_milestone']}'; live page revalidation required before trusting locators.",
                details_json=recovery_plan,
            )
        )
        await session.flush()
        return recovery_plan

    async def cancel_inspection(
        self,
        session: AsyncSession,
        inspection: ApplicationFormInspectionModel,
        reason: str,
        actor: str = "user",
    ) -> ApplicationFormInspectionModel:
        """Cleanly marks inspection cancelled while preserving completed local observations."""
        inspection.is_cancelled = True
        inspection.cancellation_reason = reason
        inspection.status = InspectionStatus.CANCELLED.value
        session.add(
            ApplicationFormAuditEventModel(
                inspection_id=inspection.id,
                intent_id=inspection.intent_id,
                event_type="application.form.inspection_cancelled",
                actor=actor,
                severity="warning",
                message=f"Inspection cancelled cleanly: {reason}",
                details_json={
                    "preserved_snapshot_id": inspection.active_snapshot_id,
                    "submission_confirmed": False,
                },
            )
        )
        await session.flush()
        return inspection


form_recovery_manager = FormInspectionRecoveryManager()
