"""Inspection authorization & Stage 14 / Stage 25 / Stage 31 policy enforcement."""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.recruitment.applications.form_intelligence.contracts import InspectionMode
from app.recruitment.applications.form_intelligence.errors import (
    AuthorizationBlockedError,
    EmergencyStopBlockedError,
)
from app.recruitment.applications.preparation.intake.policy_resolver import policy_resolver
from app.recruitment.applications.preparation.intents.registry import intent_registry
from app.recruitment.policy.service import recruitment_policy_service
from app.security.authorization.contracts import (
    ActionEffect,
    ActorContext,
    AuthorizationRequest,
    PermissionCategory,
    RiskLevel,
)
from app.security.authorization.emergency import get_emergency_stop_controller
from app.security.authorization.engine import AuthorizationEngine

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.portals.auth")


class FormInspectionAuthorizer:
    """Enforces Stage 14, Stage 25, and Stage 31 security checks prior to opening browser portals."""

    async def authorize_inspection(
        self,
        session: AsyncSession,
        intent_id: str,
        actor_id: str,
        target_url: str,
        inspection_mode: InspectionMode,
        grant_id: Optional[str] = None,
        agent_id: str = "application_agent",
    ) -> dict[str, Any]:
        # 1. Fail-closed Emergency Stop checks (both global Stage 14 and Stage 25 policy controller)
        emergency_ctrl = get_emergency_stop_controller()
        if emergency_ctrl.is_emergency_stop_active or recruitment_policy_service.is_emergency_stop_active():
            raise EmergencyStopBlockedError(
                "Stage 14 Emergency Stop is ACTIVE. All job application form inspections are halted."
            )

        # 2. Resolve Stage 31 Intent and validate owner scope
        intent = await intent_registry.get_by_id(session, intent_id)
        if not intent:
            raise AuthorizationBlockedError(f"Stage 31 application intent '{intent_id}' not found.")

        if intent.owner_id and actor_id not in ("system", "admin", "supervisor", "agent"):
            allowed_owners = {intent.owner_id}
            if intent.owner_id == "default_user":
                allowed_owners.add("autonom-desktop-local")
            if actor_id not in allowed_owners:
                raise AuthorizationBlockedError(
                    f"Cross-profile access denied: actor '{actor_id}' does not own intent '{intent_id}'."
                )

        if intent.status in ("cancelled", "rejected", "archived"):
            raise AuthorizationBlockedError(
                f"Cannot inspect form for intent '{intent_id}' in terminal state '{intent.status}'."
            )

        # 3. Check Stage 25 Employer Blocklist & Policy Constraints
        from app.recruitment.applications.preparation.intake.job_resolver import canonical_job_resolver

        job_data = await canonical_job_resolver.resolve_job(session, intent.canonical_job_id)
        company_name = job_data.get("company_name") or ""
        is_allowed, block_reason = await policy_resolver.check_policy(
            session=session,
            company_name=company_name,
            job_data=job_data,
            strategy_id=intent.career_strategy_id,
        )
        if not is_allowed:
            raise AuthorizationBlockedError(
                f"Stage 25 policy blocks inspection for '{company_name}': {block_reason}"
            )

        # 4. Evaluate Stage 14 Authorization Engine
        # Note: Read-only structural/visual inspection has CapabilityCategory.BROWSER and RiskLevel.LOW/MODERATE
        # unless restricted, and never authorizes form_fill or submission.
        auth_engine = AuthorizationEngine.get_instance()
        _ = RiskLevel.LOW if inspection_mode != InspectionMode.FIXTURE_TEST else RiskLevel.LOW
        _ = PermissionCategory.READ
        req = AuthorizationRequest(
            actor=ActorContext(
                actor_id=actor_id,
                actor_type="user" if actor_id != "agent" else "agent",
                agent_id=agent_id if actor_id == "agent" else None,
                workflow_id=intent.id,
            ),
            capability_id="browser_inspect_dom",
            action="application.form.inspect_portal",
            resource_type="browser_portal",
            resource_id=intent.canonical_job_id,
            resource_scope={
                "url": target_url,
                "company": company_name,
                "intent_id": intent.id,
                "applicant_profile_id": intent.applicant_profile_id,
            },
            parameters={"mode": inspection_mode.value, "grant_id": grant_id},
        )
        decision = await auth_engine.evaluate(req)
        if decision.outcome == ActionEffect.DENY:
            raise AuthorizationBlockedError(
                f"Stage 14 Authorization denied inspection: {decision.explanation} ({decision.reason_code.value})"
            )

        return {
            "authorized": True,
            "intent": intent,
            "job_data": job_data,
            "decision_reason": decision.reason_code.value,
            "grant_ref": decision.grant_id or grant_id or "pol_system_read_baseline",
        }


form_inspection_authorizer = FormInspectionAuthorizer()
