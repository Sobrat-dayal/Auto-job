"""Conditional field dependency graph and fixture-safe conditional exploration (Stage 32)."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional

from playwright.async_api import Page

from app.recruitment.applications.form_intelligence.contracts import (
    InspectionMode,
    PredicateOperator,
)

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.dynamic.conditions")


class ConditionalLogicAnalyzer:
    """Builds typed conditional dependency graphs and performs passive or fixture-only conditional analysis."""

    SHOW_IF_ATTR_RE = re.compile(r"^\s*([a-zA-Z0-9_\-]+)\s*(==|!=|includes|selected)\s*['\"]?([^'\"]+)['\"]?\s*$")

    def parse_declarative_conditions(
        self,
        reconciled_controls: list[dict[str, Any]],
        field_key_to_id: dict[str, str],
    ) -> list[dict[str, Any]]:
        """Extracts passively observable conditional dependencies declared via DOM attributes."""
        conditions: list[dict[str, Any]] = []
        for item in reconciled_controls:
            ctrl = item["dom_control"]
            cond_attrs = ctrl.get("conditional_attrs") or {}
            dep_key = self._build_control_key(ctrl)
            dep_field_id = field_key_to_id.get(dep_key)
            if not dep_field_id:
                continue

            for attr_key, expr in cond_attrs.items():
                if not expr:
                    continue
                if "show-if" in attr_key or "depends-on" in attr_key or "condition" in attr_key:
                    parsed = self._parse_predicate_expression(expr)
                    src_key = parsed.get("source_key")
                    src_field_id = self._find_field_id_by_name(src_key, field_key_to_id)
                    if src_field_id and src_field_id != dep_field_id:
                        conditions.append({
                            "source_field_id": src_field_id,
                            "target_field_id": dep_field_id,
                            "predicate_operator": parsed.get("operator", PredicateOperator.UNKNOWN_PREDICATE),
                            "expected_value": parsed.get("expected_value"),
                            "effect_type": "show_and_require",
                            "is_observed": True,
                            "evidence_source": f"dom_attribute:{attr_key}",
                        })
        return conditions

    def _parse_predicate_expression(self, expr: str) -> dict[str, Any]:
        expr = expr.strip()
        # JSON predicate format check
        if expr.startswith("{"):
            try:
                obj = json.loads(expr)
                op_str = str(obj.get("operator", "equals")).lower()
                op = (
                    PredicateOperator(op_str)
                    if op_str in PredicateOperator._value2member_map_
                    else PredicateOperator.UNKNOWN_PREDICATE
                )
                return {
                    "source_key": obj.get("field"),
                    "operator": op,
                    "expected_value": obj.get("value"),
                }
            except Exception:
                pass

        m = self.SHOW_IF_ATTR_RE.match(expr)
        if m:
            src, raw_op, val = m.group(1), m.group(2).lower(), m.group(3)
            op_map = {
                "==": PredicateOperator.EQUALS,
                "!=": PredicateOperator.NOT_EQUALS,
                "includes": PredicateOperator.INCLUDES,
                "selected": PredicateOperator.IS_SELECTED,
            }
            return {
                "source_key": src,
                "operator": op_map.get(raw_op, PredicateOperator.EQUALS),
                "expected_value": val,
            }

        # Fallback simple field name
        return {
            "source_key": expr,
            "operator": PredicateOperator.IS_SELECTED,
            "expected_value": "true",
        }

    async def probe_fixture_conditional_branches(
        self,
        page: Page,
        inspection_mode: InspectionMode,
        explore_permitted: bool,
        controlling_candidates: list[dict[str, Any]],
        field_key_to_id: dict[str, str],
        dom_inspector: Any,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Controlled exploration strictly limited to local synthetic fixtures (InspectionMode.FIXTURE_TEST).

        Never sends applicant facts or interacts with real employer portals.
        Cleanly restores fixture state after observing newly revealed controls.
        """
        if inspection_mode != InspectionMode.FIXTURE_TEST or not explore_permitted:
            return [], []

        discovered_conditions: list[dict[str, Any]] = []
        revealed_controls: list[dict[str, Any]] = []

        # Collect existing visible field keys before probing
        baseline_dom = await dom_inspector.inspect_page(page)
        baseline_visible_keys = {
            self._build_control_key(c)
            for c in baseline_dom.get("controls", [])
            if c.get("visible", True)
        }

        for item in controlling_candidates:
            ctrl = item["dom_control"]
            ctrl_key = self._build_control_key(ctrl)
            src_field_id = field_key_to_id.get(ctrl_key)
            if not src_field_id:
                continue

            tag = ctrl.get("tag")
            name_attr = ctrl.get("name_attr")

            # Test radio groups (e.g., Yes/No sponsorship question) or select dropdowns with finite options
            if ctrl.get("is_aggregated_radio_group") and name_attr:
                members = ctrl.get("radio_members") or []
                for mem in members:
                    val = mem.get("attributes", {}).get("value") or ""
                    sel = f'input[type="radio"][name="{name_attr}"][value="{val}"]' if val else None
                    if not sel:
                        continue
                    try:
                        loc = page.locator(sel).first
                        was_checked = await loc.is_checked()
                        await loc.check()
                        after_dom = await dom_inspector.inspect_page(page)
                        for ac in after_dom.get("controls", []):
                            ac_key = self._build_control_key(ac)
                            if ac.get("visible", True) and ac_key not in baseline_visible_keys:
                                revealed_controls.append(ac)
                                discovered_conditions.append({
                                    "source_field_id": src_field_id,
                                    "dependent_key": ac_key,
                                    "predicate_operator": PredicateOperator.EQUALS,
                                    "expected_value": val,
                                    "effect_type": "show_and_require" if (ac.get("required_attr") or ac.get("aria_required")) else "show",
                                    "is_observed": True,
                                    "evidence_source": "fixture_conditional_exploration",
                                })
                        # Restore synthetic fixture state if not originally checked
                        if not was_checked:
                            await page.evaluate(
                                "(s) => { const el = document.querySelector(s); if (el) { el.checked = false; el.dispatchEvent(new Event('change', {bubbles:true})); } }",
                                sel,
                            )
                    except Exception as exc:
                        logger.debug(f"Fixture radio explore skipped for '{sel}': {exc}")

            elif tag == "select" and ctrl.get("id_attr"):
                sel = f"#{ctrl['id_attr']}"
                for opt in ctrl.get("options", []):
                    val = opt.get("value")
                    if not val:
                        continue
                    try:
                        await page.locator(sel).select_option(val)
                        after_dom = await dom_inspector.inspect_page(page)
                        for ac in after_dom.get("controls", []):
                            ac_key = self._build_control_key(ac)
                            if ac.get("visible", True) and ac_key not in baseline_visible_keys:
                                revealed_controls.append(ac)
                                discovered_conditions.append({
                                    "source_field_id": src_field_id,
                                    "dependent_key": ac_key,
                                    "predicate_operator": PredicateOperator.EQUALS,
                                    "expected_value": val,
                                    "effect_type": "show",
                                    "is_observed": True,
                                    "evidence_source": "fixture_conditional_exploration",
                                })
                        await page.locator(sel).select_option(index=0)
                    except Exception:
                        pass

        return discovered_conditions, revealed_controls

    @staticmethod
    def _build_control_key(ctrl: dict[str, Any]) -> str:
        return (
            ctrl.get("id_attr")
            or ctrl.get("name_attr")
            or f"{ctrl.get('tag')}_{ctrl.get('order_index', 0)}"
        )

    @staticmethod
    def _find_field_id_by_name(src_key: Optional[str], field_key_to_id: dict[str, str]) -> Optional[str]:
        if not src_key:
            return None
        if src_key in field_key_to_id:
            return field_key_to_id[src_key]
        for k, fid in field_key_to_id.items():
            if src_key.lower() in k.lower():
                return fid
        return None


conditional_logic_analyzer = ConditionalLogicAnalyzer()
