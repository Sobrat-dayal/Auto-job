"""Multi-Step Form Modeling, Navigation Graph Construction, and Safe Multi-Step Fixture Exploration (Stage 32)."""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FormCoverageState,
    InspectionMode,
    SideEffectRisk,
)

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.dynamic.multistep")


class MultiStepFormModeler:
    """Models multi-step forms honestly, distinguishing observed steps/edges from unknown later steps."""

    NEXT_BTN_RE = re.compile(r"\b(next|continue|proceed|save\s*&\s*continue|step\s+\d+)\b", re.I)
    PREV_BTN_RE = re.compile(r"\b(previous|back|prior\s+step)\b", re.I)

    def build_step_and_graph(
        self,
        dom_result: dict[str, Any],
        classified_fields: list[dict[str, Any]],
        provider_id: str,
        inspection_mode: InspectionMode,
        extra_observed_steps: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        """Constructs step nodes, navigation edges, and honest FormCoverageState."""
        step_markers = dom_result.get("step_markers") or []
        nav_buttons = [
            f for f in classified_fields if f["control_type"] in (ControlType.NAVIGATION_BUTTON, ControlType.SUBMISSION_CONTROL)
        ]

        next_btns = [f for f in nav_buttons if self.NEXT_BTN_RE.search(f.get("question_text", ""))]
        submit_btns = [f for f in nav_buttons if f["control_type"] == ControlType.SUBMISSION_CONTROL]

        steps: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []

        if extra_observed_steps:
            # Fixture multi-step exploration supplied verified steps
            for s in extra_observed_steps:
                steps.append(s)
            coverage = (
                FormCoverageState.FULL_FORM_OBSERVED
                if any(s.get("is_submission_boundary") for s in steps)
                else FormCoverageState.MULTIPLE_STEPS_INSPECTED
            )
            for idx in range(len(steps) - 1):
                edges.append({
                    "from_step_key": steps[idx]["step_key"],
                    "to_step_key": steps[idx + 1]["step_key"],
                    "target_step_label": steps[idx + 1]["step_name"],
                    "edge_type": "next",
                    "is_observed": True,
                    "is_inferred": False,
                    "trigger_control_label": "Next",
                    "side_effect_risk": SideEffectRisk.NAVIGATION_ONLY_SUPPORTED,
                })
            return {
                "steps": steps,
                "edges": edges,
                "coverage_state": coverage,
                "unobserved_steps_exist": coverage != FormCoverageState.FULL_FORM_OBSERVED,
            }

        # Single-pass / Passive inspection
        sections = sorted({
            f.get("section_name") for f in classified_fields if f.get("section_name")
        })
        cur_step_key = "step_1"
        cur_step_name = (
            step_markers[0].get("step_name")
            if step_markers and step_markers[0].get("step_name")
            else "Current Observed Application Step"
        )
        has_submit_now = bool(submit_btns) and not bool(next_btns)

        steps.append({
            "step_key": cur_step_key,
            "step_name": cur_step_name,
            "step_order": 1,
            "is_current": True,
            "is_observed": True,
            "is_review_step": "review" in cur_step_name.lower(),
            "is_submission_boundary": bool(submit_btns),
            "exploration_restricted": inspection_mode != InspectionMode.FIXTURE_TEST,
            "navigation_controls": [
                {"label": nb.get("question_text"), "risk": nb.get("side_effect_risk")}
                for nb in nav_buttons
            ],
            "sections": sections,
        })

        # Honest Coverage Evaluation:
        # If there is a Next/Continue button and no submission control on this view (or additional step markers exist)
        # we MUST NOT claim full form coverage!
        has_unexplored_next = bool(next_btns) or len(step_markers) > 1
        if has_unexplored_next:
            coverage = FormCoverageState.ADDITIONAL_STEPS_UNKNOWN
            unknown_step_key = "step_unknown_later"
            steps.append({
                "step_key": unknown_step_key,
                "step_name": "Unobserved Subsequent Steps",
                "step_order": 2,
                "is_current": False,
                "is_observed": False,
                "is_review_step": False,
                "is_submission_boundary": False,
                "exploration_restricted": True,
                "navigation_controls": [],
                "sections": [],
            })
            trigger_lbl = next_btns[0].get("question_text", "Next") if next_btns else "Next Step"
            trigger_risk = next_btns[0].get("side_effect_risk", SideEffectRisk.UNKNOWN_RISK) if next_btns else SideEffectRisk.UNKNOWN_RISK
            edges.append({
                "from_step_key": cur_step_key,
                "to_step_key": unknown_step_key,
                "target_step_label": "Subsequent Step (Not Observed in Passive Stage 32)",
                "edge_type": "unknown",
                "is_observed": False,
                "is_inferred": True,
                "trigger_control_label": trigger_lbl,
                "side_effect_risk": trigger_risk,
            })
        elif has_submit_now:
            coverage = FormCoverageState.FULL_FORM_OBSERVED
        else:
            coverage = FormCoverageState.CURRENT_STEP_INSPECTED

        return {
            "steps": steps,
            "edges": edges,
            "coverage_state": coverage,
            "unobserved_steps_exist": has_unexplored_next,
        }


multistep_form_modeler = MultiStepFormModeler()
