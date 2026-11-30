"""Hybrid Structural (DOM/AX) + Visual Fallback Interaction Executor (Stage 33)."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Optional

from playwright.async_api import Page

from app.browser.contracts import (
    BrowserActionRequest,
    BrowserActionStatus,
    BrowserActionType,
)
from app.browser.interaction.locators import LocatorResolver
from app.browser.service import BrowserService
from app.core.config import settings
from app.recruitment.applications.completion.contracts import ExecutionMethod
from app.recruitment.applications.completion.errors import (
    StaleFormStructureError,
    SubmissionBoundaryViolationError,
)
from app.recruitment.applications.completion.security.submission_guard import (
    submission_boundary_guard,
)
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FormFieldSchema,
)
from app.visual.contracts import FrameMetadata
from app.visual.service import VisualComputerService

logger = logging.getLogger("autonom.recruitment.applications.completion.execution.hybrid")


class HybridFormExecutor:
    """Reuses Stage 16 Playwright and Stage 18/19 Visual Grounding for verified form interaction."""

    def __init__(
        self,
        browser_service: Optional[BrowserService] = None,
        visual_service: Optional[VisualComputerService] = None,
    ) -> None:
        self.browser_service = browser_service or BrowserService.get_instance()
        self.visual_service = visual_service or VisualComputerService.get_instance()

    async def resolve_live_locator(
        self,
        page: Page,
        field: FormFieldSchema,
    ) -> tuple[Optional[str], ExecutionMethod, str]:
        """Selects the most reliable non-ambiguous live locator, preferring semantic DOM -> AX -> visual."""
        if field.is_submission_control:
            raise SubmissionBoundaryViolationError(
                f"Refused resolving locator for submission control '{field.field_key}'."
            )

        sorted_cands = sorted(field.locators, key=lambda loc: loc.priority_rank)
        for cand in sorted_cands:
            if cand.locator_strategy.value == "visual_fallback":
                continue
            try:
                pw_loc = LocatorResolver.resolve(page, cand.locator_value)
                count = await pw_loc.count()
                if count == 1:
                    method = (
                        ExecutionMethod.ACCESSIBILITY
                        if cand.locator_strategy.value in ("aria_role_name", "label_association")
                        else ExecutionMethod.DOM_STRUCTURAL
                    )
                    return cand.locator_value, method, f"Verified unique match via {cand.locator_strategy.value}"
            except Exception:
                continue

        # Check if radio group shares name across multiple inputs cleanly
        if field.control_type == ControlType.RADIO_GROUP:
            for cand in sorted_cands:
                if cand.locator_strategy.value == "visual_fallback":
                    continue
                try:
                    pw_loc = LocatorResolver.resolve(page, cand.locator_value)
                    if await pw_loc.count() >= 1:
                        return cand.locator_value, ExecutionMethod.DOM_STRUCTURAL, "Verified radio group locator"
                except Exception:
                    continue

        # Check fresh visual fallback candidate
        if field.visual_evidence:
            fresh_ve = next((v for v in field.visual_evidence if not v.is_stale), None)
            if fresh_ve and fresh_ve.bounding_box:
                return (
                    f"visual_box({fresh_ve.bounding_box.get('left', 0)},{fresh_ve.bounding_box.get('top', 0)},"
                    f"{fresh_ve.bounding_box.get('width', 0)},{fresh_ve.bounding_box.get('height', 0)})",
                    ExecutionMethod.VISUAL_FALLBACK,
                    "No unique DOM/AX selector matched; selected fresh visual grounding target.",
                )

        return None, ExecutionMethod.DOM_STRUCTURAL, "All structural locators failed (0 or ambiguous >1 matches)."

    async def execute_field_interaction(
        self,
        *,
        db_session: Any,
        browser_session_id: str,
        page: Page,
        field: FormFieldSchema,
        target_value: str,
        preferred_locator: Optional[str] = None,
        allow_visual_fallback: bool = True,
    ) -> dict[str, Any]:
        """Executes a single non-submission field interaction via Stage 16 BrowserService or Visual fallback."""
        submission_boundary_guard.assert_not_submission_control(
            control_text=field.question_text,
            is_submission_control=field.is_submission_control,
        )

        live_session = self.browser_service.session_manager.get_live_session(browser_session_id)
        if not live_session:
            raise RuntimeError(f"Live Playwright session '{browser_session_id}' unavailable.")

        locator_str = preferred_locator
        method = ExecutionMethod.DOM_STRUCTURAL
        reason = "pre_validated_locator"
        if not locator_str:
            locator_str, method, reason = await self.resolve_live_locator(page, field)

        if not locator_str:
            raise StaleFormStructureError(
                f"Cannot execute field '{field.field_key}': {reason}"
            )

        t0 = time.perf_counter()

        # Route visual fallback cleanly using fresh viewport screenshot & live box check
        if method == ExecutionMethod.VISUAL_FALLBACK or locator_str.startswith("visual_box("):
            if not allow_visual_fallback:
                raise StaleFormStructureError(
                    f"Field '{field.field_key}' requires visual fallback, which is disabled."
                )
            res = await self._execute_visual_fallback(
                page=page,
                browser_session_id=browser_session_id,
                field=field,
                target_value=target_value,
            )
            res["duration_ms"] = round((time.perf_counter() - t0) * 1000, 2)
            return res

        # Deterministic DOM / AX execution via Stage 16 ActionExecutor / BrowserService
        ctrl = field.control_type
        if ctrl in (ControlType.TEXTAREA, ControlType.TEXT_INPUT, ControlType.EMAIL_INPUT, ControlType.TELEPHONE_INPUT, ControlType.NUMBER_INPUT, ControlType.URL_INPUT, ControlType.DATE_INPUT):
            req = BrowserActionRequest(
                action_type=BrowserActionType.FILL,
                target_locator=locator_str,
                parameters={"value": str(target_value)},
            )
            resp = await self.browser_service.execute_action(db_session, browser_session_id, req)
            if resp.status != BrowserActionStatus.SUCCEEDED:
                raise RuntimeError(resp.error_message or f"Failed filling '{field.field_key}'")
            return {
                "success": True,
                "execution_method": method,
                "locator_used": locator_str,
                "outcome_detail": resp.result or {},
                "duration_ms": resp.duration_ms,
            }

        if ctrl == ControlType.SELECT_DROPDOWN:
            return await self._select_dropdown_option(page, locator_str, target_value, method, t0)

        if ctrl in (ControlType.COMBOBOX, ControlType.SEARCH_SELECTOR):
            return await self._interact_combobox(page, locator_str, target_value, method, t0)

        if ctrl == ControlType.RADIO_GROUP:
            return await self._select_radio_option(page, field, target_value, method, t0)

        if ctrl == ControlType.CHECKBOX:
            checked = str(target_value).strip().lower() in ("true", "yes", "1", "checked", "agree")
            req = BrowserActionRequest(
                action_type=BrowserActionType.CHECK,
                target_locator=locator_str,
                parameters={"checked": checked},
            )
            resp = await self.browser_service.execute_action(db_session, browser_session_id, req)
            if resp.status != BrowserActionStatus.SUCCEEDED:
                raise RuntimeError(resp.error_message or f"Failed toggling checkbox '{field.field_key}'")
            return {
                "success": True,
                "execution_method": method,
                "locator_used": locator_str,
                "outcome_detail": resp.result or {},
                "duration_ms": resp.duration_ms,
            }

        if ctrl == ControlType.CUSTOM_WIDGET:
            if allow_visual_fallback:
                res = await self._execute_visual_fallback(
                    page=page,
                    browser_session_id=browser_session_id,
                    field=field,
                    target_value=target_value,
                    fallback_locator=locator_str,
                )
                res["duration_ms"] = round((time.perf_counter() - t0) * 1000, 2)
                return res

        # Default controlled click/fill fallback for unknown text-like control
        loc = LocatorResolver.resolve(page, locator_str)
        await loc.click(timeout=5000)
        await page.keyboard.type(str(target_value))
        return {
            "success": True,
            "execution_method": method,
            "locator_used": locator_str,
            "outcome_detail": {"typed_chars": len(str(target_value))},
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    async def _select_dropdown_option(
        self,
        page: Page,
        locator_str: str,
        target_value: str,
        method: ExecutionMethod,
        t0: float,
    ) -> dict[str, Any]:
        loc = LocatorResolver.resolve(page, locator_str)
        # Inspect actual live options first (never assume stale list!)
        live_options = await loc.evaluate(
            "(el) => Array.from(el.options || []).map(o => ({label: (o.text || '').trim(), value: o.value, disabled: !!o.disabled}))"
        )
        tgt_lower = str(target_value).strip().lower()
        chosen_val = None
        chosen_lbl = None
        for opt in live_options:
            if opt.get("disabled"):
                continue
            if opt["value"].strip().lower() == tgt_lower or opt["label"].strip().lower() == tgt_lower:
                chosen_val = opt["value"]
                chosen_lbl = opt["label"]
                break
        if chosen_val is None:
            raise ValueError(
                f"Approved value '{target_value}' does not match any enabled option on dropdown '{locator_str}'."
            )
        selected = await loc.select_option(value=chosen_val, timeout=5000)
        return {
            "success": True,
            "execution_method": method,
            "locator_used": locator_str,
            "outcome_detail": {
                "selected_values": selected,
                "selected_label": chosen_lbl,
                "live_options": live_options,
            },
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    async def _interact_combobox(
        self,
        page: Page,
        locator_str: str,
        target_value: str,
        method: ExecutionMethod,
        t0: float,
    ) -> dict[str, Any]:
        loc = LocatorResolver.resolve(page, locator_str)
        await loc.click(timeout=5000)
        tag = await loc.evaluate("(el) => el.tagName.toLowerCase()")
        if tag in ("input", "textarea"):
            await loc.fill(str(target_value), timeout=5000)
        # Check controlled ARIA listbox options matching target_value exactly
        list_id = await loc.get_attribute("aria-controls") or await loc.get_attribute("aria-owns")
        selected_label = str(target_value)
        if list_id:
            opts = page.locator(f"#{list_id} [role='option'], #{list_id} li")
            cnt = await opts.count()
            for idx in range(cnt):
                txt = (await opts.nth(idx).inner_text()).strip()
                if txt.lower() == str(target_value).strip().lower():
                    await opts.nth(idx).click(timeout=3000)
                    selected_label = txt
                    break
        return {
            "success": True,
            "execution_method": method,
            "locator_used": locator_str,
            "outcome_detail": {"selected_label": selected_label},
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    async def _select_radio_option(
        self,
        page: Page,
        field: FormFieldSchema,
        target_value: str,
        method: ExecutionMethod,
        t0: float,
    ) -> dict[str, Any]:
        tgt_lower = str(target_value).strip().lower()
        name_attr = field.field_key
        # Match radio item inside group cleanly by value or option label
        matched_opt = None
        for opt in field.options:
            if (opt.option_value or "").strip().lower() == tgt_lower or opt.option_label.strip().lower() == tgt_lower:
                matched_opt = opt
                break
        val_to_pick = matched_opt.option_value if (matched_opt and matched_opt.option_value) else target_value
        sel = f'input[type="radio"][name="{name_attr}"][value="{val_to_pick}"]'
        loc = page.locator(sel)
        if await loc.count() == 0:
            # Try label lookup
            loc = page.get_by_label(matched_opt.option_label if matched_opt else target_value)
        if await loc.count() == 0:
            raise StaleFormStructureError(
                f"Radio option '{target_value}' not found for group '{field.field_key}'."
            )
        await loc.first.check(timeout=5000)
        return {
            "success": True,
            "execution_method": method,
            "locator_used": sel,
            "outcome_detail": {
                "selected_label": matched_opt.option_label if matched_opt else target_value,
                "selected_value": val_to_pick,
            },
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    async def _execute_visual_fallback(
        self,
        *,
        page: Page,
        browser_session_id: str,
        field: FormFieldSchema,
        target_value: str,
        fallback_locator: Optional[str] = None,
    ) -> dict[str, Any]:
        """Validates current viewport & fresh screenshot before clicking grounded visual target."""
        from io import BytesIO

        from PIL import Image

        # 1. Re-capture live viewport frame and validate viewport alignment (never trust stale screenshot coords)
        vp = await page.evaluate(
            "() => ({w: window.innerWidth, h: window.innerHeight, sx: window.scrollX, sy: window.scrollY, dpr: window.devicePixelRatio || 1})"
        )
        shot_dir = Path(settings.data_dir) / "artifacts" / "completion_screenshots"
        shot_dir.mkdir(parents=True, exist_ok=True)
        shot_path = shot_dir / f"{browser_session_id}_{field.field_key}_pre.png"
        png_bytes = await page.screenshot(path=str(shot_path))

        img = Image.open(BytesIO(png_bytes))
        meta = FrameMetadata(width=img.size[0], height=img.size[1])

        target_x: Optional[float] = None
        target_y: Optional[float] = None

        # Validate fresh OCR / visual grounding OR recalculate live element bounding box if DOM node exists
        if fallback_locator:
            try:
                loc = LocatorResolver.resolve(page, fallback_locator)
                box = await loc.bounding_box()
                if box and box["width"] > 0 and box["height"] > 0:
                    target_x = box["x"] + box["width"] / 2.0
                    target_y = box["y"] + box["height"] / 2.0
            except Exception:
                pass

        if target_x is None and field.visual_evidence:
            fresh_ve = next((v for v in field.visual_evidence if not v.is_stale), None)
            if not fresh_ve:
                raise StaleFormStructureError(
                    f"Visual evidence for '{field.field_key}' is stale; visual action blocked."
                )
            cm = fresh_ve.coordinates_meta
            if cm.viewport_width != vp["w"] or abs(cm.device_pixel_ratio - vp["dpr"]) > 0.05:
                raise StaleFormStructureError(
                    f"Viewport shifted ({cm.viewport_width}px -> {vp['w']}px); stale visual coordinates rejected."
                )
            bb = fresh_ve.bounding_box or {}
            if bb.get("width", 0) > 0:
                target_x = float(bb.get("left", 0)) + float(bb.get("width", 0)) / 2.0
                target_y = float(bb.get("top", 0)) + float(bb.get("height", 0)) / 2.0

        # Optionally invoke Stage 18 VisualGroundingService query if label known
        if target_x is None and field.question_text:
            try:
                gr = await self.visual_service.ground_query(img, meta, field.question_text)
                if gr and gr.selected_target and gr.selected_target.bounding_box:
                    bb = gr.selected_target.bounding_box
                    target_x = float(bb.x + bb.width / 2.0)
                    target_y = float(bb.y + bb.height / 2.0)
            except Exception:
                pass

        if target_x is None or target_y is None:
            raise StaleFormStructureError(
                f"Cannot visually ground fresh coordinates for control '{field.field_key}'."
            )

        # Execute coordinate click inside isolated Playwright viewport (avoids hijacking host OS mouse in tests)
        await page.mouse.click(target_x, target_y)
        if field.control_type in (ControlType.CUSTOM_WIDGET, ControlType.TEXT_INPUT, ControlType.COMBOBOX):
            # Only type if control is not strictly toggle-only
            if str(target_value).lower() not in ("click", "toggle"):
                await page.keyboard.type(str(target_value))

        # Capture post-action verification screenshot
        post_shot_path = shot_dir / f"{browser_session_id}_{field.field_key}_post.png"
        await page.screenshot(path=str(post_shot_path))

        return {
            "success": True,
            "execution_method": ExecutionMethod.VISUAL_FALLBACK,
            "locator_used": f"visual_point({round(target_x, 1)},{round(target_y, 1)})",
            "outcome_detail": {
                "viewport": vp,
                "pre_screenshot": str(shot_path),
                "post_screenshot": str(post_shot_path),
            },
            "screenshot_ref": str(post_shot_path),
        }


hybrid_form_executor = HybridFormExecutor()
