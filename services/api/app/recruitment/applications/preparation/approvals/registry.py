"""Approval Gate Registry, Standing Grant Integration, and Decision Management."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationApprovalRequirementModel,
    ApplicationIntentModel,
    ApplicationPreparationAuditEventModel,
)
from app.recruitment.applications.preparation.contracts import (
    ApprovalGateType,
    ApprovalRequirementResponse,
    ApprovalStatus,
)

logger = logging.getLogger("autonom.recruitment.applications.preparation.approvals.registry")


class ApprovalGateRegistry:
    """Manages approval gates, human reviews, and Stage 14 bounded authorizations."""

    async def create_gate_if_needed(
        self,
        session: AsyncSession,
        intent_id: str,
        gate_type: ApprovalGateType,
        title: str,
        reason: str,
        scope: dict[str, Any],
        is_standing_granted: bool = False,
    ) -> ApplicationApprovalRequirementModel:
        # Check if identical gate already exists for this intent
        stmt = select(ApplicationApprovalRequirementModel).where(
            ApplicationApprovalRequirementModel.intent_id == intent_id,
            ApplicationApprovalRequirementModel.gate_type == gate_type.value,
            ApplicationApprovalRequirementModel.status == ApprovalStatus.PENDING.value,
        )
        res = await session.execute(stmt)
        existing = res.scalars().first()
        if existing:
            return existing

        status = ApprovalStatus.APPROVED.value if is_standing_granted else ApprovalStatus.PENDING.value
        actor = "standing_grant_system" if is_standing_granted else None

        gate = ApplicationApprovalRequirementModel(
            intent_id=intent_id,
            gate_type=gate_type.value,
            title=title,
            reason=reason,
            scope_json=scope,
            status=status,
            decision_actor=actor,
            decided_at=datetime.now(timezone.utc) if is_standing_granted else None,
        )
        session.add(gate)
        await session.flush()
        return gate

    async def list_approvals(
        self,
        session: AsyncSession,
        intent_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[ApplicationApprovalRequirementModel]:
        stmt = select(ApplicationApprovalRequirementModel)
        if intent_id:
            stmt = stmt.where(ApplicationApprovalRequirementModel.intent_id == intent_id)
        if status:
            stmt = stmt.where(ApplicationApprovalRequirementModel.status == status)
        stmt = stmt.order_by(ApplicationApprovalRequirementModel.created_at.desc())
        res = await session.execute(stmt)
        return list(res.scalars().all())

    async def record_decision(
        self,
        session: AsyncSession,
        approval_id: str,
        decision: ApprovalStatus,
        actor: str = "user",
        note: Optional[str] = None,
    ) -> ApplicationApprovalRequirementModel:
        stmt = select(ApplicationApprovalRequirementModel).where(
            ApplicationApprovalRequirementModel.id == approval_id
        )
        res = await session.execute(stmt)
        gate = res.scalar_one_or_none()
        if not gate:
            raise ValueError(f"Approval requirement '{approval_id}' not found.")

        gate.status = decision.value
        gate.decision_actor = actor
        gate.decision_note = note
        gate.decided_at = datetime.now(timezone.utc)

        audit = ApplicationPreparationAuditEventModel(
            intent_id=gate.intent_id,
            action="approval_decision_recorded",
            actor=actor,
            details_json={"gate_type": gate.gate_type, "decision": decision.value, "note": note},
        )
        session.add(audit)
        await session.flush()
        return gate

    async def revoke_authorization(
        self, session: AsyncSession, intent_id: str, reason: str, actor: str = "user"
    ) -> int:
        stmt = select(ApplicationApprovalRequirementModel).where(
            ApplicationApprovalRequirementModel.intent_id == intent_id,
            ApplicationApprovalRequirementModel.status == ApprovalStatus.APPROVED.value,
        )
        res = await session.execute(stmt)
        gates = res.scalars().all()
        revoked_count = 0
        for g in gates:
            g.status = ApprovalStatus.REVOKED.value
            g.decision_note = f"Revoked: {reason}"
            revoked_count += 1

        audit = ApplicationPreparationAuditEventModel(
            intent_id=intent_id,
            action="authorization_revoked",
            actor=actor,
            details_json={"revoked_count": revoked_count, "reason": reason},
        )
        session.add(audit)
        await session.flush()
        return revoked_count

    def to_contract(self, model: ApplicationApprovalRequirementModel) -> ApprovalRequirementResponse:
        return ApprovalRequirementResponse(
            id=model.id,
            intent_id=model.intent_id,
            gate_type=ApprovalGateType(model.gate_type),
            title=model.title,
            reason=model.reason,
            scope=model.scope_json or {},
            status=ApprovalStatus(model.status),
            decision_actor=model.decision_actor,
            decision_note=model.decision_note,
            decided_at=model.decided_at,
            expires_at=model.expires_at,
            created_at=model.created_at,
        )


approval_gate_registry = ApprovalGateRegistry()
