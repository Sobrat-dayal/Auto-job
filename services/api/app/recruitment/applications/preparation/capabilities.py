"""Agent Capabilities for Stage 31 Application Preparation & Workflow."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.recruitment.applications.preparation.contracts import (
    ApprovalDecisionRequest,
    ApprovalStatus,
    IntentCreateRequest,
)
from app.recruitment.applications.preparation.service import application_preparation_service

logger = logging.getLogger("autonom.recruitment.applications.preparation.capabilities")


class ApplicationPreparationCapabilities:
    """Registers agent capabilities under application.* namespace."""

    @staticmethod
    async def create_intent(
        session: AsyncSession, owner_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        req = IntentCreateRequest(**data)
        intent, is_new = await application_preparation_service.create_intent(session, owner_id, req)
        res = intent.model_dump(mode="json")
        res["is_new"] = is_new
        return res

    @staticmethod
    async def inspect_intent(session: AsyncSession, intent_id: str) -> dict[str, Any]:
        intent = await application_preparation_service.get_intent(session, intent_id)
        return intent.model_dump(mode="json")

    @staticmethod
    async def cancel_intent(
        session: AsyncSession, intent_id: str, reason: str = "Cancelled by user", actor: str = "agent"
    ) -> dict[str, Any]:
        intent = await application_preparation_service.cancel_intent(session, intent_id, reason=reason, actor=actor)
        return intent.model_dump(mode="json")

    @staticmethod
    async def run_preflight(session: AsyncSession, intent_id: str) -> dict[str, Any]:
        report = await application_preparation_service.run_preflight(session, intent_id)
        return report.model_dump(mode="json")

    @staticmethod
    async def prepare_dossier(
        session: AsyncSession, intent_id: str, actor: str = "agent"
    ) -> dict[str, Any]:
        dossier = await application_preparation_service.prepare_dossier(session, intent_id, actor=actor)
        return dossier.model_dump(mode="json")

    @staticmethod
    async def inspect_dossier(session: AsyncSession, dossier_id: str) -> dict[str, Any]:
        dossier = await application_preparation_service.get_dossier(session, dossier_id)
        return dossier.model_dump(mode="json")

    @staticmethod
    async def evaluate_readiness(session: AsyncSession, intent_id: str) -> dict[str, Any]:
        readiness = await application_preparation_service.evaluate_readiness(session, intent_id)
        return readiness.model_dump(mode="json")

    @staticmethod
    async def create_plan(
        session: AsyncSession, intent_id: str, dossier_id: str
    ) -> dict[str, Any]:
        plan = await application_preparation_service.create_plan(session, intent_id, dossier_id)
        return plan.model_dump(mode="json")

    @staticmethod
    async def inspect_plan(session: AsyncSession, plan_id: str) -> dict[str, Any]:
        plan = await application_preparation_service.get_plan(session, plan_id)
        return plan.model_dump(mode="json")

    @staticmethod
    async def execute_local_plan(
        session: AsyncSession, plan_id: str, actor: str = "agent"
    ) -> dict[str, Any]:
        plan = await application_preparation_service.execute_local_plan(session, plan_id, actor=actor)
        return plan.model_dump(mode="json")

    @staticmethod
    async def list_approvals(
        session: AsyncSession, intent_id: Optional[str] = None, status: Optional[str] = None
    ) -> list[dict[str, Any]]:
        items = await application_preparation_service.list_approvals(session, intent_id=intent_id, status=status)
        return [i.model_dump(mode="json") for i in items]

    @staticmethod
    async def decide_approval(
        session: AsyncSession, approval_id: str, decision: str, actor: str = "user", note: Optional[str] = None
    ) -> dict[str, Any]:
        req = ApprovalDecisionRequest(decision=ApprovalStatus(decision), actor=actor, note=note)
        gate = await application_preparation_service.record_approval_decision(session, approval_id, req)
        return gate.model_dump(mode="json")


application_preparation_capabilities = ApplicationPreparationCapabilities()
