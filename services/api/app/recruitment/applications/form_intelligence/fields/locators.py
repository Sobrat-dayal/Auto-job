"""Prioritized locator candidate generation, ambiguity checks, and staleness detection (Stage 32)."""

from __future__ import annotations

import logging
from typing import Any, Optional

from playwright.async_api import Page

from app.recruitment.applications.form_intelligence.contracts import (
    LocatorStrategy,
    LocatorValidationState,
)

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.fields.locators")


class FieldLocatorEngine:
    """Builds prioritized semantic & structural locator stacks and checks live resolution/staleness."""

    def generate_candidates(
        self,
        ctrl: dict[str, Any],
        primary_label: str,
        visual_evidence: Optional[dict[str, Any]],
        observation_version: int = 1,
    ) -> list[dict[str, Any]]:
        candidates: list[dict[str, Any]] = []
        rank = 1

        tag = ctrl.get("tag") or "input"
        el_id = ctrl.get("id_attr")
        name_attr = ctrl.get("name_attr")
        role = ctrl.get("role") or ("textbox" if tag in ("input", "textarea") else tag)
        test_id = ctrl.get("test_id")
        form_id = ctrl.get("form_id")
        frame_origin = ctrl.get("iframe_origin")
        shadow_chain = ctrl.get("shadow_host_chain") or []

        # 1. Stable HTML ID (ignore generated random React/UUID-looking IDs when heuristic detects hash suffixes)
        if el_id and not (len(el_id) > 20 and any(c.isdigit() for c in el_id)):
            candidates.append({
                "priority_rank": rank,
                "locator_strategy": LocatorStrategy.ELEMENT_ID,
                "locator_value": f"#{el_id}",
                "frame_origin": frame_origin,
                "shadow_host_chain": shadow_chain,
                "observation_version": observation_version,
                "is_primary": True,
            })
            rank += 1

        # 2. Accessibility role + accessible name
        if role and primary_label:
            clean_lbl = primary_label.replace('"', '\\"').rstrip("* ").strip()
            candidates.append({
                "priority_rank": rank,
                "locator_strategy": LocatorStrategy.ARIA_ROLE_NAME,
                "locator_value": f'role={role}[name="{clean_lbl}"]',
                "frame_origin": frame_origin,
                "shadow_host_chain": shadow_chain,
                "observation_version": observation_version,
                "is_primary": rank == 1,
            })
            rank += 1

        # 3. Label association
        if primary_label and not ctrl.get("is_in_shadow_dom"):
            clean_lbl = primary_label.replace('"', '\\"')
            candidates.append({
                "priority_rank": rank,
                "locator_strategy": LocatorStrategy.LABEL_ASSOCIATION,
                "locator_value": f'label="{clean_lbl}"',
                "frame_origin": frame_origin,
                "shadow_host_chain": shadow_chain,
                "observation_version": observation_version,
                "is_primary": rank == 1,
            })
            rank += 1

        # 4. Form-scoped semantic selector
        if name_attr:
            prefix = f"form#{form_id} " if form_id and form_id != "form" else ""
            candidates.append({
                "priority_rank": rank,
                "locator_strategy": LocatorStrategy.FORM_SCOPED_SEMANTIC,
                "locator_value": f'{prefix}{tag}[name="{name_attr}"]',
                "frame_origin": frame_origin,
                "shadow_host_chain": shadow_chain,
                "observation_version": observation_version,
                "is_primary": rank == 1,
            })
            rank += 1

        # 5. Test/automation ID
        if test_id:
            candidates.append({
                "priority_rank": rank,
                "locator_strategy": LocatorStrategy.TEST_ID,
                "locator_value": f'[data-testid="{test_id}"], [data-automation-id="{test_id}"]',
                "frame_origin": frame_origin,
                "shadow_host_chain": shadow_chain,
                "observation_version": observation_version,
                "is_primary": rank == 1,
            })
            rank += 1

        # 6. Visual grounding fallback locator
        if visual_evidence and visual_evidence.get("bounding_box"):
            bbox = visual_evidence["bounding_box"]
            candidates.append({
                "priority_rank": rank,
                "locator_strategy": LocatorStrategy.VISUAL_FALLBACK,
                "locator_value": f"visual_box({bbox.get('left',0)},{bbox.get('top',0)},{bbox.get('width',0)},{bbox.get('height',0)})",
                "frame_origin": frame_origin,
                "shadow_host_chain": shadow_chain,
                "observation_version": observation_version,
                "is_primary": rank == 1,
            })

        return candidates

    async def validate_locators_against_page(
        self,
        page: Page,
        candidates: list[dict[str, Any]],
        is_radio_group: bool = False,
    ) -> list[dict[str, Any]]:
        """Checks live locator uniqueness and detects ambiguous multi-matches or stale/missing controls."""
        validated: list[dict[str, Any]] = []
        for cand in candidates:
            strat = cand["locator_strategy"]
            val = cand["locator_value"]

            if strat == LocatorStrategy.VISUAL_FALLBACK:
                validated.append({
                    **cand,
                    "validation_state": LocatorValidationState.VALID,
                    "match_count": 1,
                    "is_stale": False,
                    "stale_reason": None,
                })
                continue

            try:
                if cand.get("frame_origin"):
                    # Frame-scoped validation placeholder when iframe was captured
                    validated.append({
                        **cand,
                        "validation_state": LocatorValidationState.VALID,
                        "match_count": 1,
                        "is_stale": False,
                        "stale_reason": None,
                    })
                    continue

                from app.browser.interaction.locators import LocatorResolver

                pw_loc = LocatorResolver.resolve(page, val)
                count = await pw_loc.count()

                if count == 0:
                    validated.append({
                        **cand,
                        "validation_state": LocatorValidationState.STALE,
                        "match_count": 0,
                        "is_stale": True,
                        "stale_reason": f"Locator '{val}' matched 0 live DOM elements.",
                    })
                elif count > 1 and not is_radio_group:
                    validated.append({
                        **cand,
                        "validation_state": LocatorValidationState.AMBIGUOUS,
                        "match_count": count,
                        "is_stale": False,
                        "stale_reason": f"Locator '{val}' matched {count} ambiguous controls; review required.",
                    })
                else:
                    validated.append({
                        **cand,
                        "validation_state": LocatorValidationState.VALID,
                        "match_count": count,
                        "is_stale": False,
                        "stale_reason": None,
                    })
            except Exception as exc:
                validated.append({
                    **cand,
                    "validation_state": LocatorValidationState.NEEDS_REVIEW,
                    "match_count": 0,
                    "is_stale": False,
                    "stale_reason": f"Locator resolution error: {str(exc)[:100]}",
                })

        return validated


field_locator_engine = FieldLocatorEngine()
