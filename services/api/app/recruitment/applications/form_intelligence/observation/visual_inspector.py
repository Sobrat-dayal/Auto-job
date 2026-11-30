"""Visual form inspection, screenshot coordinate normalization, and visual fallback grounding (Stage 32)."""

from __future__ import annotations

import logging
import math
from typing import Any, Optional

from PIL import Image
from playwright.async_api import Page

from app.browser.artifacts.screenshots import BrowserScreenshotManager
from app.browser.contracts import BrowserScreenshotRequest
from app.recruitment.applications.form_intelligence.contracts import (
    CoordinateSystemMetadata,
    HybridConfidenceCategory,
    ScreenshotCaptureFrequency,
)
from app.visual.contracts import FrameMetadata
from app.visual.grounding.vision import VisualGroundingService, visual_grounding_service

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.observation.visual")


class VisualFormInspector:
    """Bridges Stage 16 screenshots and Stage 18/19 OCR/Visual grounding for incomplete structural controls."""

    def __init__(
        self,
        screenshot_manager: Optional[BrowserScreenshotManager] = None,
        grounding_service: Optional[VisualGroundingService] = None,
    ) -> None:
        self.screenshot_manager = screenshot_manager or BrowserScreenshotManager()
        self.grounding_service = grounding_service or visual_grounding_service

    async def capture_viewport_observation(
        self,
        page: Page,
        session_id: str,
        tab_id: str,
        viewport_meta: dict[str, Any],
        frequency: ScreenshotCaptureFrequency = ScreenshotCaptureFrequency.AFTER_NAVIGATION,
    ) -> dict[str, Any]:
        """Captures a bounded viewport screenshot and extracts visual candidate controls via OCR when useful."""
        full_page = frequency != ScreenshotCaptureFrequency.LOW_RESOURCE
        req = BrowserScreenshotRequest(tab_id=tab_id, full_page=full_page)
        resp = await self.screenshot_manager.capture(page, session_id=session_id, tab_id=tab_id, req=req)

        coords_meta = CoordinateSystemMetadata(
            viewport_width=int(viewport_meta.get("width", resp.width)),
            viewport_height=int(viewport_meta.get("height", resp.height)),
            device_pixel_ratio=float(viewport_meta.get("device_pixel_ratio", 1.0)),
            zoom_level=float(viewport_meta.get("zoom_level", 1.0)),
            scroll_x=int(viewport_meta.get("scroll_x", 0)),
            scroll_y=int(viewport_meta.get("scroll_y", 0)),
            display_scale=float(viewport_meta.get("device_pixel_ratio", 1.0)),
            frame_timestamp=resp.captured_at,
        )

        # Run lightweight offline WinRT OCR if screenshot exists to build visual grounding index
        visual_detections: list[dict[str, Any]] = []
        try:
            with Image.open(resp.screenshot_path) as img:
                frame_meta = FrameMetadata(
                    width=img.size[0],
                    height=img.size[1],
                    scale_factor=coords_meta.device_pixel_ratio,
                )
                detections = await self.grounding_service.detect_elements(img, metadata=frame_meta)
                for d in detections:
                    visual_detections.append({
                        "label": d.label,
                        "category": d.category.value,
                        "bounding_box": {
                            "left": d.bounding_box.left,
                            "top": d.bounding_box.top,
                            "width": d.bounding_box.width,
                            "height": d.bounding_box.height,
                        },
                        "normalized_box": {
                            "x": d.normalized_box.x,
                            "y": d.normalized_box.y,
                            "w": d.normalized_box.w,
                            "h": d.normalized_box.h,
                        },
                        "confidence": d.confidence,
                    })
        except Exception as exc:
            logger.debug(f"Visual OCR grounding skipped/partial on '{resp.screenshot_path}': {exc}")

        return {
            "screenshot_path": resp.screenshot_path,
            "coordinates_meta": coords_meta,
            "visual_detections": visual_detections,
        }

    def match_control_to_visual_evidence(
        self,
        dom_control: dict[str, Any],
        visual_obs: Optional[dict[str, Any]],
    ) -> Optional[dict[str, Any]]:
        """Matches a DOM or graphical control to captured screenshot regions and nearby visual text."""
        if not visual_obs:
            return None

        bbox = dom_control.get("bounding_box") or {}
        coords_meta: CoordinateSystemMetadata = visual_obs["coordinates_meta"]
        vw = max(1, coords_meta.viewport_width)
        vh = max(1, coords_meta.viewport_height)

        dom_w = bbox.get("width", 0)
        dom_h = bbox.get("height", 0)
        if dom_w <= 0 or dom_h <= 0:
            return None

        norm_box = {
            "x": round(bbox.get("left", 0) / vw, 4),
            "y": round(bbox.get("top", 0) / vh, 4),
            "w": round(dom_w / vw, 4),
            "h": round(dom_h / vh, 4),
        }

        # Find nearby or overlapping OCR detection for visual text verification
        cx = bbox.get("left", 0) + dom_w / 2.0
        cy = bbox.get("top", 0) + dom_h / 2.0
        best_text: Optional[str] = None
        best_dist = 999999.0

        for det in visual_obs.get("visual_detections", []):
            dbox = det.get("bounding_box") or {}
            dcx = dbox.get("left", 0) + dbox.get("width", 0) / 2.0
            dcy = dbox.get("top", 0) + dbox.get("height", 0) / 2.0
            dist = math.hypot(cx - dcx, cy - dcy)
            if dist < 240.0 and dist < best_dist:
                best_dist = dist
                best_text = det.get("label")

        confidence = (
            HybridConfidenceCategory.STRUCTURALLY_AND_VISUALLY_CONFIRMED
            if dom_control.get("labels")
            else HybridConfidenceCategory.VISUALLY_SUPPORTED
        )

        return {
            "screenshot_path": visual_obs.get("screenshot_path"),
            "coordinates_meta": coords_meta,
            "bounding_box": bbox,
            "normalized_box": norm_box,
            "visible_text": best_text,
            "grounding_confidence": confidence,
        }

    def check_coordinates_stale(
        self,
        recorded_meta: CoordinateSystemMetadata,
        current_viewport: dict[str, Any],
    ) -> tuple[bool, Optional[str]]:
        """Explicitly detects if viewport resize, zoom, scroll, or DPR shift invalidated visual coordinates."""
        if (
            recorded_meta.viewport_width != int(current_viewport.get("width", recorded_meta.viewport_width))
            or recorded_meta.viewport_height != int(current_viewport.get("height", recorded_meta.viewport_height))
        ):
            return True, "Browser viewport dimensions changed since visual grounding capture."
        if abs(recorded_meta.zoom_level - float(current_viewport.get("zoom_level", recorded_meta.zoom_level))) > 0.05:
            return True, "Browser zoom level changed since visual grounding capture."
        if (
            abs(recorded_meta.scroll_x - int(current_viewport.get("scroll_x", recorded_meta.scroll_x))) > 20
            or abs(recorded_meta.scroll_y - int(current_viewport.get("scroll_y", recorded_meta.scroll_y))) > 20
        ):
            return True, "Scroll offset shifted significantly since visual grounding capture."
        return False, None


visual_form_inspector = VisualFormInspector()
