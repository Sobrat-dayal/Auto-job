"""Hybrid Observation Engine reconciling DOM, Accessibility, and Visual signals (Stage 32)."""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.recruitment.applications.form_intelligence.contracts import HybridConfidenceCategory
from app.recruitment.applications.form_intelligence.observation.accessibility_inspector import (
    accessibility_inspector,
)
from app.recruitment.applications.form_intelligence.observation.visual_inspector import (
    visual_form_inspector,
)

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.observation.hybrid")


class HybridObservationReconciler:
    """Fuses DOM, Accessibility, Visual, and structural metadata into normalized observations."""

    def reconcile_controls(
        self,
        dom_result: dict[str, Any],
        ax_nodes: list[dict[str, Any]],
        visual_obs: Optional[dict[str, Any]] = None,
    ) -> list[dict[str, Any]]:
        reconciled: list[dict[str, Any]] = []
        raw_controls = dom_result.get("controls", [])

        # Aggregate radio buttons sharing the same `name_attr` into a single RadioGroup logical control!
        radio_groups: dict[str, dict[str, Any]] = {}
        non_radio_controls: list[dict[str, Any]] = []

        for ctrl in raw_controls:
            tag = ctrl.get("tag", "")
            type_attr = ctrl.get("type_attr", "")
            name_attr = ctrl.get("name_attr")

            if tag == "input" and type_attr == "radio" and name_attr:
                grp_key = f"radio:{ctrl.get('form_id')}:{name_attr}"
                if grp_key not in radio_groups:
                    radio_groups[grp_key] = {
                        **ctrl,
                        "is_aggregated_radio_group": True,
                        "radio_members": [ctrl],
                        "options": [
                            {
                                "label": (ctrl.get("labels", [{}])[0].get("text") if ctrl.get("labels") else None)
                                or ctrl.get("attributes", {}).get("value")
                                or "Option",
                                "value": ctrl.get("attributes", {}).get("value") or "",
                                "group": ctrl.get("section_name"),
                                "disabled": not ctrl.get("enabled", True),
                                "order_index": 0,
                            }
                        ],
                    }
                    # Prefer legend / question label for group-level question text
                    legend_lbls = [lbl for lbl in ctrl.get("labels", []) if lbl.get("source") in ("legend", "aria_labelledby", "aria_label")]
                    if legend_lbls:
                        radio_groups[grp_key]["labels"] = legend_lbls
                else:
                    grp = radio_groups[grp_key]
                    grp["radio_members"].append(ctrl)
                    opt_idx = len(grp["options"])
                    grp["options"].append({
                        "label": (ctrl.get("labels", [{}])[0].get("text") if ctrl.get("labels") else None)
                        or ctrl.get("attributes", {}).get("value")
                        or f"Option {opt_idx + 1}",
                        "value": ctrl.get("attributes", {}).get("value") or "",
                        "group": ctrl.get("section_name"),
                        "disabled": not ctrl.get("enabled", True),
                        "order_index": opt_idx,
                    })
                    if ctrl.get("required_attr") or ctrl.get("aria_required"):
                        grp["required_attr"] = True
            else:
                non_radio_controls.append(ctrl)

        combined_controls = non_radio_controls + list(radio_groups.values())
        combined_controls.sort(key=lambda c: c.get("order_index", 0))

        for ctrl in combined_controls:
            ax_match, has_contradiction, contradiction_notes = accessibility_inspector.match_dom_to_ax(
                ctrl, ax_nodes
            )
            vis_match = visual_form_inspector.match_control_to_visual_evidence(ctrl, visual_obs)

            has_dom_label = bool(ctrl.get("labels"))
            has_ax_name = bool(ax_match and ax_match.get("accessible_name"))
            has_vis_box = bool(vis_match and vis_match.get("bounding_box", {}).get("width", 0) > 0)

            if has_contradiction:
                confidence = HybridConfidenceCategory.CONFLICTED
            elif has_dom_label and has_vis_box:
                confidence = HybridConfidenceCategory.STRUCTURALLY_AND_VISUALLY_CONFIRMED
            elif has_dom_label:
                confidence = HybridConfidenceCategory.STRUCTURALLY_VERIFIED
            elif has_ax_name:
                confidence = HybridConfidenceCategory.ACCESSIBILITY_SUPPORTED
            elif has_vis_box and vis_match and vis_match.get("visible_text"):
                confidence = HybridConfidenceCategory.VISUALLY_SUPPORTED
            elif has_vis_box:
                confidence = HybridConfidenceCategory.AMBIGUOUS
            else:
                confidence = HybridConfidenceCategory.NOT_RECOGNIZED

            reconciled.append({
                "dom_control": ctrl,
                "ax_evidence": ax_match,
                "ax_has_contradiction": has_contradiction,
                "ax_contradiction_notes": contradiction_notes,
                "visual_evidence": vis_match,
                "hybrid_confidence": confidence,
            })

        # Add closed shadow hosts as explicitly non-recognized/limited visual items if invisible to DOM
        for sh in dom_result.get("shadow_inventory", []):
            if not sh.get("accessible", True) and sh.get("bounding_box", {}).get("width", 0) > 0:
                reconciled.append({
                    "dom_control": {
                        "order_index": 9999,
                        "tag": sh.get("host_tag", "custom-element"),
                        "type_attr": "custom_widget",
                        "role": "unknown",
                        "id_attr": sh.get("host_id"),
                        "name_attr": None,
                        "text": "",
                        "visible": True,
                        "enabled": True,
                        "is_in_shadow_dom": True,
                        "shadow_host_accessible": False,
                        "labels": [],
                        "options": [],
                        "limitations": [
                            "Closed Shadow DOM or opaque custom element detected; internal inputs cannot be inspected structurally."
                        ],
                        "bounding_box": sh["bounding_box"],
                        "attributes": {},
                    },
                    "ax_evidence": None,
                    "ax_has_contradiction": False,
                    "ax_contradiction_notes": None,
                    "visual_evidence": visual_form_inspector.match_control_to_visual_evidence(
                        {"bounding_box": sh["bounding_box"], "labels": []}, visual_obs
                    ),
                    "hybrid_confidence": HybridConfidenceCategory.AMBIGUOUS,
                })

        return reconciled


hybrid_observation_reconciler = HybridObservationReconciler()
