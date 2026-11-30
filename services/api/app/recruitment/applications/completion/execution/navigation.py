"""Multi-Step Intermediate Navigation Controller & Auth Wall Pause Handler (Stage 33)."""

from __future__ import annotations

import logging
from typing import Any, Optional

from playwright.async_api import Page
from sqlalchemy.ext.asyncio import AsyncSession

from app.browser.interaction.locators import LocatorResolver
from app.db.models import (
    ApplicationCompletionNavigationActionModel,
    ApplicationCompletionReviewRequestModel,
    ApplicationCompletionSessionModel,
)
from app.recruitment.applications.completion.contracts import (
    CompletionSideEffectType,
    SideEffectOutcome,
)
from app.recruitment.applications.completion.preflight.authorization import (
    completion_authorization_gate,
)
from app.recruitment.applications.completion.reliability.ledger import side_effect_ledger
from app.recruitment.applications.completion.security.submission_guard import (
    submission_boundary_guard,
)
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FormFieldSchema,
    FormSnapshotSchema,
    PortalAuthState,
)
from app.recruitment.applications.form_intelligence.sessions.manager import (
    form_browser_session_manager,
)

logger = logging.getLogger("autonom.recruitment.applications.completion.execution.navigation")


class MultiStepNavigationController:
    """Safely executes authorized intermediate step transitions without crossing Submission boundaries."""

    async def check_auth_or_challenge_wall(self, page: Page) -> PortalAuthState:
        return await form_browser_session_manager.detect_portal_auth_state(page)

    async def evaluate_and_execute_step_advance(
        self,
        session: AsyncSession,
        *,
        completion_session: ApplicationCompletionSessionModel,
        snapshot: FormSnapshotSchema,
        page: Page,
        actor_id: str,
        company_name: str,
        grant_refs: list[str],
        allow_draft_save: bool = False,
        job_data: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Inspects next-step buttons on current step, blocking ambiguous/submit controls."""
        cur_step_obj = next((s for s in snapshot.steps if s.is_current), None)
        next_btn: Optional[FormFieldSchema] = None

        # Find visible navigation button on current step
        for fld in snapshot.fields:
            if not fld.is_visible:
                continue
            if cur_step_obj and fld.step_id and fld.step_id != cur_step_obj.id:
                continue
            if fld.control_type in (ControlType.SUBMISSION_CONTROL, ControlType.NAVIGATION_BUTTON):
                txt_lower = (fld.question_text or "").lower()
                if "previous" in txt_lower or "back" in txt_lower:
                    continue
                next_btn = fld
                break

        if not next_btn:
            return {"advanced": False, "reason": "no_forward_button_found", "boundary_reached": True}

        btn_text = next_btn.question_text or next_btn.field_key
        is_last = cur_step_obj.is_submission_boundary if cur_step_obj else False

        # Inspect live DOM attributes directly when structural evidence attributes are incomplete
        loc_val = next_btn.locators[0].locator_value if next_btn.locators else f"#{next_btn.field_key}"
        live_attrs: dict[str, Any] = {}
        try:
            pw_loc = LocatorResolver.resolve(page, loc_val)
            if await pw_loc.count() >= 1:
                live_attrs = await pw_loc.first.evaluate(
                    """(el) => ({
                        type: el.getAttribute('type') || '',
                        onclick: el.getAttribute('onclick') || '',
                        formaction: el.getAttribute('formaction') || '',
                        dataNextStep: el.getAttribute('data-next-step') || '',
                        dataStepNext: el.getAttribute('data-step-next') || '',
                        dataAmbiguous: el.getAttribute('data-ambiguous-submit') || '',
                        dataMaySubmit: el.getAttribute('data-may-submit') || '',
                        dataSubmits: el.getAttribute('data-submits-application') || '',
                    })"""
                )
        except Exception:
            pass

        # 1. Hard Submission Boundary Check!
        if next_btn.is_submission_control or submission_boundary_guard.SUBMIT_TEXT_RE.search(btn_text):
            session.add(
                ApplicationCompletionNavigationActionModel(
                    session_id=completion_session.id,
                    from_step_key=completion_session.current_step_key,
                    to_step_key=None,
                    control_label=btn_text,
                    locator_used=next_btn.field_key,
                    side_effect_type=CompletionSideEffectType.FINAL_SUBMISSION.value,
                    is_submission_boundary=True,
                    blocked_by_guard=True,
                    outcome="blocked_boundary",
                    explanation="Stage 33 SubmissionBoundaryGuard halted before final Submit control.",
                )
            )
            await session.flush()
            return {"advanced": False, "reason": "submission_boundary_reached", "boundary_reached": True}

        # 2. Ambiguous Continue Check (Required Test 148!)
        has_following_step = len([s for s in snapshot.steps if s.step_order > (cur_step_obj.step_order if cur_step_obj else 1)]) > 0
        onclick_attr = f"{live_attrs.get('onclick', '')} {live_attrs.get('formaction', '')}".strip()
        has_ambiguous_flag = (
            live_attrs.get("dataAmbiguous") in ("true", "1")
            or live_attrs.get("dataMaySubmit") in ("true", "1")
            or live_attrs.get("dataSubmits") in ("true", "1")
        )
        has_explicit_step_attr = bool(live_attrs.get("dataNextStep") or live_attrs.get("dataStepNext"))
        for se in next_btn.structural_evidence or []:
            attrs = se.raw_attributes or {}
            if attrs.get("onclick") or attrs.get("data-submits-application") or attrs.get("formaction"):
                onclick_attr = f"{onclick_attr} {attrs.get('onclick', '')} {attrs.get('formaction', '')}".strip()
            if attrs.get("data-ambiguous-submit") in ("true", "1") or attrs.get("data-may-submit") in ("true", "1"):
                has_ambiguous_flag = True
            if attrs.get("data-next-step") or attrs.get("data-step-next"):
                has_explicit_step_attr = True

        explicit_safe = (not has_ambiguous_flag) and (
            has_explicit_step_attr
            or (has_following_step and not is_last)
            or "showstep" in onclick_attr.lower()
        )
        effective_last_step = False if explicit_safe else (is_last or has_ambiguous_flag)
        is_ambig, ambig_reason = submission_boundary_guard.is_ambiguous_navigation(
            control_text=btn_text,
            has_observed_next_step=(has_following_step or has_explicit_step_attr) and not has_ambiguous_flag,
            is_last_observed_step=effective_last_step,
            explicit_next_step_confirmed=explicit_safe,
            onclick_or_action=onclick_attr,
        )
        if is_ambig:
            session.add(
                ApplicationCompletionNavigationActionModel(
                    session_id=completion_session.id,
                    from_step_key=completion_session.current_step_key,
                    to_step_key=None,
                    control_label=btn_text,
                    locator_used=next_btn.field_key,
                    side_effect_type=CompletionSideEffectType.UNKNOWN_EXTERNAL_EFFECT.value,
                    is_ambiguous_boundary=True,
                    blocked_by_guard=True,
                    outcome="review_required",
                    explanation=ambig_reason,
                )
            )
            session.add(
                ApplicationCompletionReviewRequestModel(
                    session_id=completion_session.id,
                    intent_id=completion_session.intent_id,
                    field_id=next_btn.id,
                    review_type="ambiguous_navigation_boundary",
                    title=f"Clarify Navigation Action '{btn_text}'",
                    details=ambig_reason,
                    priority="critical",
                    status="pending",
                )
            )
            await session.flush()
            return {
                "advanced": False,
                "reason": "ambiguous_navigation_blocked",
                "boundary_reached": True,
                "ambiguous": True,
            }

        # 3. Check intermediate navigation authorization & autosave risk
        is_autosave_btn = "save" in btn_text.lower() or snapshot.autosave_detected
        se_type = (
            CompletionSideEffectType.POSSIBLE_REMOTE_AUTOSAVE
            if is_autosave_btn
            else CompletionSideEffectType.BROWSER_STATE_MUTATION
        )
        cap_id = (
            "application.form.save_draft"
            if is_autosave_btn and not allow_draft_save
            else "application.form.navigate.intermediate"
        )
        auth = await completion_authorization_gate.authorize_action(
            session=session,
            intent_id=completion_session.intent_id,
            session_id=completion_session.id,
            actor_id=actor_id,
            applicant_profile_id=completion_session.applicant_profile_id,
            capability_id=cap_id,
            portal_url=completion_session.approved_destination_url,
            company_name=company_name,
            side_effect_type=se_type,
            field_id=next_btn.id,
            grant_refs=grant_refs,
            job_data=job_data,
        )
        if not auth["authorized"]:
            session.add(
                ApplicationCompletionNavigationActionModel(
                    session_id=completion_session.id,
                    from_step_key=completion_session.current_step_key,
                    to_step_key=None,
                    control_label=btn_text,
                    locator_used=next_btn.field_key,
                    side_effect_type=se_type.value,
                    blocked_by_guard=True,
                    outcome="blocked_unauthorized",
                    explanation=auth["reason"],
                )
            )
            await session.flush()
            return {"advanced": False, "reason": auth["reason"], "boundary_reached": False}

        # 4. Execute safe click on intermediate Next button
        locator_str = next_btn.locators[0].locator_value if next_btn.locators else f"#{next_btn.field_key}"
        se = await side_effect_ledger.record_attempt(
            session=session,
            session_id=completion_session.id,
            intent_id=completion_session.intent_id,
            step_key=completion_session.current_step_key,
            field_id=next_btn.id,
            action_type="intermediate_step_navigation",
            side_effect_classification=se_type,
            authorization_ref=auth.get("grant_ref"),
            input_fingerprint=f"nav:{next_btn.field_key}",
        )
        pw_loc = LocatorResolver.resolve(page, locator_str)
        await pw_loc.click(timeout=5000)
        await side_effect_ledger.finalize_outcome(
            session, se, outcome=SideEffectOutcome.COMPLETED, evidence=f"Clicked '{btn_text}'"
        )

        session.add(
            ApplicationCompletionNavigationActionModel(
                session_id=completion_session.id,
                from_step_key=completion_session.current_step_key,
                to_step_key="next_step",
                control_label=btn_text,
                locator_used=locator_str,
                side_effect_type=se_type.value,
                authorization_grant_ref=auth.get("grant_ref"),
                outcome="navigated",
                explanation=f"Safely navigated past intermediate control '{btn_text}'.",
            )
        )
        await session.flush()
        return {"advanced": True, "reason": "navigated", "boundary_reached": False}


navigation_controller = MultiStepNavigationController()
