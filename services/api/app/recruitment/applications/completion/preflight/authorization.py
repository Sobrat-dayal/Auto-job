"""Stage 33 Per-Action & Preflight Authorization Gate (Stage 14 Grants + Stage 25 Policies)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationCompletionSensitiveApprovalModel,
    AuthorizationGrantRecord,
)
from app.recruitment.applications.completion.contracts import CompletionSideEffectType
from app.recruitment.applications.completion.errors import (
    AuthorizationBlockedError,
    EmergencyStopBlockedError,
    SubmissionBoundaryViolationError,
)
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    SemanticCategory,
)
from app.recruitment.applications.preparation.intake.policy_resolver import policy_resolver
from app.recruitment.policy.service import recruitment_policy_service
from app.security.authorization.contracts import (
    ActionEffect,
    ActorContext,
    AuthorizationRequest,
)
from app.security.authorization.emergency import get_emergency_stop_controller
from app.security.authorization.engine import AuthorizationEngine
from app.security.authorization.scopes import matches_resource_scope

logger = logging.getLogger("autonom.recruitment.applications.completion.preflight.auth")


class CompletionAuthorizationGate:
    """Enforces Emergency Stop, Stage 25 policies, Stage 14 grants, and sensitive/attestation approvals."""

    ORDINARY_PREFIX = "application.form.fill."
    ORDINARY_CAPS = {
        "application.form.fill.text",
        "application.form.fill.email",
        "application.form.fill.phone",
        "application.form.fill.address",
        "application.form.fill.education",
        "application.form.fill.employment",
        "application.form.fill.skills",
        "application.form.fill.screening",
        "application.form.select.dropdown",
        "application.form.select.radio",
        "application.form.select.checkbox",
        "application.form.fill.date",
    }

    SENSITIVE_CATEGORIES = {
        SemanticCategory.WORK_AUTHORIZATION.value,
        SemanticCategory.SPONSORSHIP.value,
        SemanticCategory.VOLUNTARY_DEMOGRAPHIC.value,
        SemanticCategory.LEGAL_DECLARATION.value,
        SemanticCategory.CONSENT_ACKNOWLEDGEMENT.value,
    }

    def assert_emergency_stop_clear(self) -> None:
        emergency_ctrl = get_emergency_stop_controller()
        if emergency_ctrl.is_emergency_stop_active or recruitment_policy_service.is_emergency_stop_active():
            raise EmergencyStopBlockedError(
                "Stage 14 Emergency Stop is ACTIVE. All form completion, uploads, and mutations are halted."
            )

    async def check_live_policy(
        self,
        session: AsyncSession,
        company_name: str,
        job_data: dict[str, Any],
        strategy_id: Optional[str] = None,
    ) -> None:
        """Re-checks Stage 25 employer restrictions and career policies dynamically mid-session."""
        is_allowed, reason = await policy_resolver.check_policy(
            session=session,
            company_name=company_name,
            job_data=job_data,
            strategy_id=strategy_id,
        )
        if not is_allowed:
            raise AuthorizationBlockedError(
                f"Stage 25 policy now blocks execution for '{company_name}': {reason}"
            )

        # Also inspect active CareerStrategy EmployerRestrictions directly (Stage 25 live updates)
        strat = (
            recruitment_policy_service.get_strategy(strategy_id)
            if strategy_id
            else None
        ) or recruitment_policy_service.get_active_strategy()
        if strat and company_name:
            emp_cfg = getattr(strat, "employers", None)
            if emp_cfg is not None:
                blocked = (
                    emp_cfg.get("blocked_employers", [])
                    if isinstance(emp_cfg, dict)
                    else getattr(emp_cfg, "blocked_employers", [])
                )
                comp_low = company_name.strip().lower()
                for item in blocked or []:
                    b_name = (
                        item.get("employer_name")
                        if isinstance(item, dict)
                        else getattr(item, "employer_name", str(item))
                    )
                    if b_name and str(b_name).strip().lower() == comp_low:
                        b_reason = (
                            item.get("reason")
                            if isinstance(item, dict)
                            else getattr(item, "reason", "Employer on blocklist")
                        )
                        raise AuthorizationBlockedError(
                            f"Stage 25 strategy policy now blocks execution for '{company_name}': {b_reason}"
                        )

    def resolve_capability_for_field(
        self,
        control_type: str,
        semantic_category: str,
        side_effect_type: CompletionSideEffectType,
    ) -> str:
        if side_effect_type == CompletionSideEffectType.FINAL_SUBMISSION:
            raise SubmissionBoundaryViolationError(
                "Final application submission capability does not exist in Stage 33."
            )

        sem = semantic_category.lower()
        ctrl = control_type.lower()

        if sem == SemanticCategory.RESUME_UPLOAD.value:
            return "application.form.attach.resume"
        if sem == SemanticCategory.COVER_LETTER_UPLOAD.value:
            return "application.form.attach.cover_letter"
        if ctrl in (ControlType.FILE_UPLOAD.value, ControlType.CUSTOM_DROPZONE.value):
            return "application.form.attach.supporting_document"

        if side_effect_type in (
            CompletionSideEffectType.POSSIBLE_REMOTE_AUTOSAVE,
            CompletionSideEffectType.CONFIRMED_REMOTE_DRAFT_MUTATION,
        ):
            if ctrl == ControlType.NAVIGATION_BUTTON.value:
                return "application.form.navigate.intermediate"
            return "application.form.save_draft"

        if ctrl == ControlType.NAVIGATION_BUTTON.value:
            return "application.form.navigate.intermediate"

        if ctrl in (
            ControlType.SELECT_DROPDOWN.value,
            ControlType.COMBOBOX.value,
            ControlType.SEARCH_SELECTOR.value,
            ControlType.MULTI_SELECT.value,
        ):
            return "application.form.select.dropdown"
        if ctrl == ControlType.RADIO_GROUP.value:
            return "application.form.select.radio"
        if ctrl == ControlType.CHECKBOX.value:
            return "application.form.select.checkbox"
        if ctrl == ControlType.DATE_INPUT.value:
            return "application.form.fill.date"

        sem_map = {
            SemanticCategory.EMAIL.value: "application.form.fill.email",
            SemanticCategory.PHONE.value: "application.form.fill.phone",
            SemanticCategory.CITY.value: "application.form.fill.address",
            SemanticCategory.STATE.value: "application.form.fill.address",
            SemanticCategory.COUNTRY.value: "application.form.fill.address",
            SemanticCategory.POSTAL_CODE.value: "application.form.fill.address",
            SemanticCategory.ADDRESS.value: "application.form.fill.address",
            SemanticCategory.EDUCATION.value: "application.form.fill.education",
            SemanticCategory.EMPLOYMENT_HISTORY.value: "application.form.fill.employment",
            SemanticCategory.SKILLS.value: "application.form.fill.skills",
            SemanticCategory.SCREENING_QUESTION.value: "application.form.fill.screening",
        }
        return sem_map.get(sem, "application.form.fill.text")

    async def authorize_action(
        self,
        session: AsyncSession,
        *,
        intent_id: str,
        session_id: str,
        actor_id: str,
        applicant_profile_id: str,
        capability_id: str,
        portal_url: str,
        company_name: str,
        side_effect_type: CompletionSideEffectType,
        field_id: Optional[str] = None,
        is_sensitive: bool = False,
        is_legal_attestation: bool = False,
        is_voluntary_disclosure: bool = False,
        statement_version_hash: Optional[str] = None,
        grant_refs: Optional[list[str]] = None,
        job_data: Optional[dict[str, Any]] = None,
        strategy_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Authorizes a single granular Stage 33 mutation action.

        Returns {"authorized": bool, "requires_approval": bool, "grant_ref": str | None, "reason": str}.
        """
        # 1. Fail-closed Emergency Stop
        self.assert_emergency_stop_clear()

        # 2. Never allow FinalSubmission
        if side_effect_type == CompletionSideEffectType.FINAL_SUBMISSION:
            raise SubmissionBoundaryViolationError(
                "Authorization blocked unconditionally: Stage 33 cannot authorize FinalSubmission."
            )

        # 3. Never allow UnknownExternalEffect without explicit resolution
        if side_effect_type == CompletionSideEffectType.UNKNOWN_EXTERNAL_EFFECT:
            return {
                "authorized": False,
                "requires_approval": True,
                "grant_ref": None,
                "reason": "Action carries UnknownExternalEffect and cannot run silently without review.",
            }

        # 4. Re-check live Stage 25 policy restrictions (handles mid-session policy changes!)
        await self.check_live_policy(
            session=session,
            company_name=company_name,
            job_data=job_data or {"company_name": company_name},
            strategy_id=strategy_id,
        )

        # 5. Sensitive Disclosures & Legal Attestations NEVER inherit generic fill grants
        if is_legal_attestation or side_effect_type in (
            CompletionSideEffectType.LEGAL_ATTESTATION,
            CompletionSideEffectType.CONSENT_ACTION,
        ) or is_sensitive or is_voluntary_disclosure:
            if not field_id:
                return {
                    "authorized": False,
                    "requires_approval": True,
                    "grant_ref": None,
                    "reason": "Sensitive question or legal attestation requires explicit scoped user approval.",
                }
            stmt = select(ApplicationCompletionSensitiveApprovalModel).where(
                ApplicationCompletionSensitiveApprovalModel.session_id == session_id,
                ApplicationCompletionSensitiveApprovalModel.field_id == field_id,
                ApplicationCompletionSensitiveApprovalModel.decision == "approved",
            )
            approval = (await session.execute(stmt)).scalar_one_or_none()
            if approval:
                now = datetime.now(UTC)
                exp = approval.expires_at
                if exp and exp.tzinfo is None:
                    exp = exp.replace(tzinfo=UTC)
                if exp and exp < now:
                    return {
                        "authorized": False,
                        "requires_approval": True,
                        "grant_ref": None,
                        "reason": "Scoped sensitive approval has expired.",
                    }
                if statement_version_hash and approval.statement_version_hash != statement_version_hash:
                    return {
                        "authorized": False,
                        "requires_approval": True,
                        "grant_ref": None,
                        "reason": "Legal statement text/version changed since approval was granted.",
                    }
                return {
                    "authorized": True,
                    "requires_approval": False,
                    "grant_ref": f"sensitive_approval:{approval.id}",
                    "reason": f"Explicit scoped sensitive approval verified ({approval.sensitivity_category}).",
                }
            return {
                "authorized": False,
                "requires_approval": True,
                "grant_ref": None,
                "reason": (
                    "Legal attestation or sensitive disclosure requires an explicit scoped approval "
                    "covering the exact statement and action."
                ),
            }

        # 6. Autosave / Remote Draft Mutation strictly requires application.form.save_draft (never generic fill)
        effective_cap = capability_id
        if side_effect_type in (
            CompletionSideEffectType.POSSIBLE_REMOTE_AUTOSAVE,
            CompletionSideEffectType.CONFIRMED_REMOTE_DRAFT_MUTATION,
        ):
            # Both save_draft AND explicit navigate.intermediate (when marked autosave_permitted) check grants
            pass

        # 7. Check explicit Stage 14 grants directly on active DB session first (handles uncommitted test setups cleanly too)
        grant_match = await self._find_matching_grant(
            session=session,
            intent_id=intent_id,
            actor_id=actor_id,
            capability_id=effective_cap,
            portal_url=portal_url,
            company_name=company_name,
            applicant_profile_id=applicant_profile_id,
            grant_refs=grant_refs,
            allow_ordinary_wildcard=(
                effective_cap in self.ORDINARY_CAPS
                and side_effect_type == CompletionSideEffectType.BROWSER_LOCAL_INPUT
            ),
        )
        if grant_match is not None:
            # Verify autosave grant additionally if control triggers remote autosave
            if side_effect_type in (
                CompletionSideEffectType.POSSIBLE_REMOTE_AUTOSAVE,
                CompletionSideEffectType.CONFIRMED_REMOTE_DRAFT_MUTATION,
            ) and effective_cap != "application.form.save_draft":
                draft_grant = await self._find_matching_grant(
                    session=session,
                    intent_id=intent_id,
                    actor_id=actor_id,
                    capability_id="application.form.save_draft",
                    portal_url=portal_url,
                    company_name=company_name,
                    applicant_profile_id=applicant_profile_id,
                    grant_refs=grant_refs,
                    allow_ordinary_wildcard=False,
                )
                if not draft_grant:
                    return {
                        "authorized": False,
                        "requires_approval": True,
                        "grant_ref": None,
                        "reason": "Action triggers employer autosave/draft mutation; 'application.form.save_draft' grant required.",
                    }
            return {
                "authorized": True,
                "requires_approval": False,
                "grant_ref": grant_match.id,
                "reason": f"Authorized via active Stage 14 grant '{grant_match.name}' ({grant_match.id}).",
            }

        # 8. Fallback: Evaluate via Stage 14 central AuthorizationEngine (handles explicit ApprovalRequest & Policies)
        auth_engine = AuthorizationEngine.get_instance()
        req = AuthorizationRequest(
            actor=ActorContext(
                actor_id=actor_id,
                actor_type="user" if actor_id not in ("agent", "supervisor") else actor_id,
                agent_id="application_agent" if actor_id == "agent" else None,
                workflow_id=intent_id,
            ),
            capability_id=effective_cap,
            action=effective_cap,
            resource_type="application_form_control",
            resource_id=field_id or intent_id,
            resource_scope={
                "url": portal_url,
                "company": company_name,
                "intent_id": intent_id,
                "applicant_profile_id": applicant_profile_id,
            },
            parameters={"side_effect": side_effect_type.value},
        )
        decision = await auth_engine.evaluate(req)
        if decision.outcome == ActionEffect.ALLOW:
            return {
                "authorized": True,
                "requires_approval": False,
                "grant_ref": decision.grant_id or decision.policy_id or decision.decision_id,
                "reason": decision.explanation,
            }

        return {
            "authorized": False,
            "requires_approval": True,
            "grant_ref": None,
            "reason": f"No active scoped grant for '{effective_cap}': {decision.explanation}",
        }

    async def _find_matching_grant(
        self,
        session: AsyncSession,
        *,
        intent_id: str,
        actor_id: str,
        capability_id: str,
        portal_url: str,
        company_name: str,
        applicant_profile_id: str,
        grant_refs: Optional[list[str]],
        allow_ordinary_wildcard: bool,
    ) -> Optional[AuthorizationGrantRecord]:
        now = datetime.now(UTC)
        stmt = select(AuthorizationGrantRecord).where(
            AuthorizationGrantRecord.is_revoked.is_(False),
        )
        records = (await session.execute(stmt)).scalars().all()
        req_scope = {
            "url": portal_url,
            "company": company_name,
            "intent_id": intent_id,
            "applicant_profile_id": applicant_profile_id,
        }

        for grant in records:
            if grant_refs and grant.id not in grant_refs and grant.workflow_id != intent_id and grant.subject_id != "*":
                continue
            exp = grant.valid_until
            if exp:
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=UTC)
                if exp <= now:
                    continue
            if grant.max_uses is not None and grant.use_count >= grant.max_uses:
                continue
            if grant.workflow_id and grant.workflow_id != intent_id:
                continue
            if grant.subject_id not in ("*", actor_id, "application_agent", "supervisor"):
                continue

            allowed_caps = list(grant.allowed_capabilities_json or [])
            cap_ok = capability_id in allowed_caps
            # Allow category wildcards ONLY within matching explicit prefix (never global '*' wildcard)
            if not cap_ok:
                cap_ok = any(
                    isinstance(c, str)
                    and c.endswith(".*")
                    and c not in ("*", "application.*", "application.form.*")
                    and (c != "application.form.fill.*" or allow_ordinary_wildcard)
                    and capability_id.startswith(c[:-1])
                    for c in allowed_caps
                )
            # Allow explicit ordinary-fill group wildcard ONLY for ordinary non-sensitive BrowserLocalInput fields
            if not cap_ok and allow_ordinary_wildcard and "application.form.fill.*" in allowed_caps:
                cap_ok = True
            if not cap_ok and allow_ordinary_wildcard and "application.form.ordinary" in allowed_caps:
                cap_ok = True
            if not cap_ok:
                continue

            scope_ok = matches_resource_scope(req_scope, grant.resource_scope_json or {})
            if not scope_ok:
                continue
            if (grant.resource_scope_json or {}).get("intent_id") and (
                grant.resource_scope_json["intent_id"] != intent_id
            ):
                continue

            return grant
        return None


completion_authorization_gate = CompletionAuthorizationGate()
