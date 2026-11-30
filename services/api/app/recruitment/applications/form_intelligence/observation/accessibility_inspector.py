"""Accessibility tree inspection and DOM/AX reconciliation (Stage 32)."""

from __future__ import annotations

import logging
from typing import Any, Optional

from playwright.async_api import Page

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.observation.ax")


EXTRACT_AX_ATTRIBUTES_JS = """
() => {
    const axNodes = [];
    const selector = 'input, select, textarea, button, a[href], [role]';
    const els = Array.from(document.querySelectorAll(selector));
    for (const el of els) {
        const role = el.getAttribute('role') || el.tagName.toLowerCase();
        const ariaLabel = el.getAttribute('aria-label');
        const labelledBy = el.getAttribute('aria-labelledby');
        let accName = ariaLabel || '';
        if (!accName && labelledBy) {
            accName = labelledBy.split(/\\s+/).map(id => {
                const ref = document.getElementById(id);
                return ref ? (ref.innerText || ref.textContent || '').trim() : '';
            }).filter(Boolean).join(' ');
        }
        if (!accName && el.id) {
            try {
                const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
                if (lbl) accName = (lbl.innerText || lbl.textContent || '').trim();
            } catch (e) {}
        }
        if (!accName && el.tagName === 'BUTTON') {
            accName = (el.innerText || el.textContent || '').trim();
        }
        let accDesc = null;
        const describedBy = el.getAttribute('aria-describedby');
        if (describedBy) {
            accDesc = describedBy.split(/\\s+/).map(id => {
                const ref = document.getElementById(id);
                return ref ? (ref.innerText || ref.textContent || '').trim() : '';
            }).filter(Boolean).join(' ');
        }
        axNodes.push({
            id_attr: el.id || null,
            name_attr: el.getAttribute('name') || null,
            role: role,
            accessible_name: accName || null,
            accessible_description: accDesc,
            required: el.required || el.getAttribute('aria-required') === 'true',
            aria_required: el.getAttribute('aria-required') === 'true',
            disabled: Boolean(el.disabled || el.getAttribute('aria-disabled') === 'true'),
            checked: el.getAttribute('aria-checked') !== null ? el.getAttribute('aria-checked') === 'true' : (el.type === 'checkbox' || el.type === 'radio' ? Boolean(el.checked) : null),
            expanded: el.getAttribute('aria-expanded') !== null ? el.getAttribute('aria-expanded') === 'true' : null,
        });
    }
    return axNodes;
}
"""


class AccessibilityInspector:
    """Extracts Playwright accessibility snapshots and ARIA states and reconciles with DOM."""

    async def inspect_page_accessibility(self, page: Page) -> list[dict[str, Any]]:
        flattened: list[dict[str, Any]] = []

        # 1. Native Playwright AX Snapshot (if available in installed version)
        try:
            ax_api = getattr(page, "accessibility", None)
            if ax_api is not None and hasattr(ax_api, "snapshot"):
                snapshot = await ax_api.snapshot(interesting_only=False)
                if snapshot:
                    self._flatten_ax_tree(snapshot, flattened, parent_group=None)
        except Exception as exc:
            logger.debug(f"Playwright accessibility.snapshot unavailable or partial: {exc}")

        # 2. Computed ARIA / Accessible Name & Description extraction directly from live page
        try:
            aria_nodes = await page.evaluate(EXTRACT_AX_ATTRIBUTES_JS)
            for node in aria_nodes:
                node["source"] = "aria_computed"
                flattened.append(node)
        except Exception as exc:
            logger.warning(f"Error extracting computed ARIA nodes: {exc}")

        return flattened

    def _flatten_ax_tree(
        self,
        node: dict[str, Any],
        acc: list[dict[str, Any]],
        parent_group: Optional[str] = None,
    ) -> None:
        role = (node.get("role") or "").lower()
        name = (node.get("name") or "").strip()
        cur_group = name if role in ("group", "radiogroup", "fieldset", "region") and name else parent_group

        if role in (
            "textbox",
            "combobox",
            "listbox",
            "checkbox",
            "radio",
            "button",
            "link",
            "spinbutton",
            "searchbox",
            "switch",
        ):
            acc.append({
                "source": "ax_tree",
                "role": role,
                "accessible_name": name or None,
                "accessible_description": node.get("description"),
                "required": bool(node.get("required", False)),
                "disabled": bool(node.get("disabled", False)),
                "checked": node.get("checked"),
                "expanded": node.get("expanded"),
                "group_name": cur_group,
                "id_attr": None,
                "name_attr": None,
            })

        for child in node.get("children", []) or []:
            self._flatten_ax_tree(child, acc, parent_group=cur_group)

    def match_dom_to_ax(
        self,
        dom_control: dict[str, Any],
        ax_nodes: list[dict[str, Any]],
    ) -> tuple[Optional[dict[str, Any]], bool, Optional[str]]:
        """Matches a DOM control to an accessibility node and records contradictions."""
        dom_id = dom_control.get("id_attr")
        dom_name = dom_control.get("name_attr")

        matched_aria: Optional[dict[str, Any]] = None
        matched_ax: Optional[dict[str, Any]] = None

        for ax in ax_nodes:
            if ax.get("source") == "aria_computed":
                if dom_id and ax.get("id_attr") == dom_id:
                    matched_aria = ax
                    break
                if dom_name and ax.get("name_attr") == dom_name and ax.get("role") == (dom_control.get("role") or dom_control.get("tag")):
                    matched_aria = ax

        # Also check native ax_tree by matching accessible name + compatible role
        target_name = (
            (matched_aria.get("accessible_name") if matched_aria else None)
            or (dom_control.get("labels", [{}])[0].get("text") if dom_control.get("labels") else None)
            or dom_control.get("text")
        )
        if target_name:
            norm_t = target_name.lower().rstrip("* ").strip()
            for ax in ax_nodes:
                if ax.get("source") == "ax_tree":
                    ax_n = (ax.get("accessible_name") or "").lower().rstrip("* ").strip()
                    if ax_n and (ax_n == norm_t or norm_t in ax_n):
                        matched_ax = ax
                        break

        best = matched_ax or matched_aria
        if not best:
            return None, False, None

        # Contradiction checking
        contradictions: list[str] = []
        dom_req = bool(dom_control.get("required_attr"))
        ax_req = bool(best.get("required") or (matched_aria and matched_aria.get("aria_required")))
        if dom_req != ax_req and best.get("required") is not None:
            if (dom_control.get("tag") in ("input", "select", "textarea")) and not dom_req and ax_req:
                contradictions.append("AX indicates required state while HTML 'required' attribute is absent.")

        dom_enabled = bool(dom_control.get("enabled", True))
        ax_disabled = bool(best.get("disabled", False))
        if dom_enabled and ax_disabled:
            contradictions.append("AX tree reports control disabled while DOM appears enabled.")

        return (
            matched_aria or best,
            bool(contradictions),
            "; ".join(contradictions) if contradictions else None,
        )


accessibility_inspector = AccessibilityInspector()
