"""Idempotent Field-Level Execution Plan Compiler (Stage 33)."""

from __future__ import annotations

import hashlib
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationCompletionExecutionPlanModel,
    ApplicationCompletionPlanStepModel,
)
from app.recruitment.applications.completion.contracts import (
    CompletionSideEffectType,
    ExecutionMethod,
)
from app.recruitment.applications.completion.planning.side_effects import (
    completion_side_effect_classifier,
)
from app.recruitment.applications.completion.preflight.authorization import (
    completion_authorization_gate,
)
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FormSnapshotSchema,
)


class ExecutionPlanCompiler:
    """Compiles deterministic, idempotent field execution plans excluding FinalSubmission controls."""

    async def compile_or_reuse_plan(
        self,
        session: AsyncSession,
        *,
        session_id: str,
        intent_id: str,
        snapshot: FormSnapshotSchema,
        execution_mode: str = "hybrid",
    ) -> ApplicationCompletionExecutionPlanModel:
        idem_raw = f"{session_id}:{snapshot.id}:v{snapshot.version_number}:{execution_mode}"
        idem_key = hashlib.sha256(idem_raw.encode("utf-8")).hexdigest()[:48]

        existing = (
            await session.execute(
                select(ApplicationCompletionExecutionPlanModel).where(
                    ApplicationCompletionExecutionPlanModel.idempotency_key == idem_key
                )
            )
        ).scalar_one_or_none()
        if existing:
            return existing

        max_ver = (
            await session.execute(
                select(func.max(ApplicationCompletionExecutionPlanModel.plan_version)).where(
                    ApplicationCompletionExecutionPlanModel.session_id == session_id
                )
            )
        ).scalar() or 0

        plan = ApplicationCompletionExecutionPlanModel(
            session_id=session_id,
            intent_id=intent_id,
            form_snapshot_id=snapshot.id,
            form_version=snapshot.version_number,
            plan_version=max_ver + 1,
            idempotency_key=idem_key,
            total_steps=0,
            status="compiled",
            submission_excluded=True,
            plan_summary_json={"execution_mode": execution_mode, "current_step": snapshot.current_step_key},
        )
        session.add(plan)
        await session.flush()

        step_order = 1
        step_by_id = {s.id: s.step_key for s in snapshot.steps}

        for fld in snapshot.fields:
            # INVARIANT: Submission controls are NEVER added as executable plan steps!
            if fld.is_submission_control or fld.control_type == ControlType.SUBMISSION_CONTROL:
                continue

            se_type = completion_side_effect_classifier.classify_field_action(
                fld,
                autosave_detected_on_form=snapshot.autosave_detected,
            )
            if se_type == CompletionSideEffectType.FINAL_SUBMISSION:
                continue

            cap_id = completion_authorization_gate.resolve_capability_for_field(
                fld.control_type.value,
                fld.semantic_category.value,
                se_type,
            )

            pref_method, fallback_method = self._choose_methods(fld.control_type, fld.locators, execution_mode)
            action_cat = self._categorize_step(fld.control_type)
            ver_method = self._choose_verification_method(fld.control_type, pref_method)
            step_key = step_by_id.get(fld.step_id or "", snapshot.current_step_key)

            session.add(
                ApplicationCompletionPlanStepModel(
                    plan_id=plan.id,
                    session_id=session_id,
                    step_order=step_order,
                    step_key=step_key,
                    field_id=fld.id,
                    action_category=action_cat,
                    capability_id=cap_id,
                    expected_control_type=fld.control_type.value,
                    required_input_type=fld.semantic_category.value,
                    preferred_method=pref_method.value,
                    fallback_method=fallback_method.value if fallback_method else None,
                    side_effect_type=se_type.value,
                    preconditions_json=[
                        "portal_origin_verified",
                        "form_version_matched",
                        "locator_unique_or_visual_fresh",
                        "emergency_stop_inactive",
                        f"grant_verified:{cap_id}",
                    ],
                    postconditions_json=[ver_method, "no_unexpected_navigation", "no_final_submission"],
                    retry_policy_json={
                        "max_retries": 0
                        if completion_side_effect_classifier.requires_remote_reconciliation(se_type)
                        else 2,
                        "require_live_reconciliation": completion_side_effect_classifier.requires_remote_reconciliation(
                            se_type
                        ),
                    },
                    verification_method=ver_method,
                    status="pending",
                )
            )
            step_order += 1

        plan.total_steps = step_order - 1
        await session.flush()
        return plan

    def _choose_methods(
        self,
        ctrl_type: ControlType,
        locators: list[Any],
        execution_mode: str,
    ) -> tuple[ExecutionMethod, Optional[ExecutionMethod]]:
        has_structural = any(
            getattr(loc, "locator_strategy", None) != "visual_fallback" for loc in (locators or [])
        )
        has_visual = any(getattr(loc, "locator_strategy", None) == "visual_fallback" for loc in (locators or []))

        if ctrl_type == ControlType.CUSTOM_WIDGET and not has_structural:
            return ExecutionMethod.VISUAL_FALLBACK, ExecutionMethod.HYBRID
        if has_structural:
            pref = ExecutionMethod.DOM_STRUCTURAL
            if any(getattr(loc, "locator_strategy", None) == "aria_role_name" for loc in (locators or [])):
                pref = ExecutionMethod.DOM_STRUCTURAL
            fb = ExecutionMethod.VISUAL_FALLBACK if (has_visual and execution_mode != "structural") else ExecutionMethod.ACCESSIBILITY
            return pref, fb
        return ExecutionMethod.VISUAL_FALLBACK, None

    @staticmethod
    def _categorize_step(ctrl_type: ControlType) -> str:
        if ctrl_type in (ControlType.FILE_UPLOAD, ControlType.CUSTOM_DROPZONE):
            return "file_attachment"
        if ctrl_type in (
            ControlType.SELECT_DROPDOWN,
            ControlType.COMBOBOX,
            ControlType.SEARCH_SELECTOR,
            ControlType.MULTI_SELECT,
            ControlType.RADIO_GROUP,
            ControlType.CHECKBOX,
        ):
            return "selection"
        if ctrl_type == ControlType.NAVIGATION_BUTTON:
            return "navigation"
        return "field_input"

    @staticmethod
    def _choose_verification_method(ctrl_type: ControlType, method: ExecutionMethod) -> str:
        if method == ExecutionMethod.VISUAL_FALLBACK:
            return "visual_state_and_ocr_verification"
        if ctrl_type in (ControlType.FILE_UPLOAD, ControlType.CUSTOM_DROPZONE):
            return "attachment_dom_and_confirmation_verification"
        if ctrl_type in (ControlType.SELECT_DROPDOWN, ControlType.RADIO_GROUP, ControlType.CHECKBOX):
            return "selection_readback_verification"
        return "dom_input_value_readback"


execution_plan_compiler = ExecutionPlanCompiler()
