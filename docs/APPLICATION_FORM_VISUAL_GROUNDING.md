# Application Form Visual Grounding & OCR

## 1. Overview (`VisualFormInspector`)

Implemented in [visual_inspector.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/observation/visual_inspector.py). Provides visual page screenshots, viewport metadata persistence, and WinRT OCR token/line extraction wrapped safely around Playwright viewports and AUTONOM's Stage 18/19 visual grounding primitives.

## 2. Capture & Metadata Pipeline

1. **Screenshot Capture**: Captures PNG viewport screenshot bytes to scoped local artifact storage when `capture_screenshots=True` and inspection mode is `HYBRID` or `FIXTURE_TEST`.
2. **Coordinate Provenance**: Records exact viewport dimensions (`viewport_width`, `viewport_height`), `device_scale_factor` (`1.0` default in Playwright unless configured), scroll offsets (`scroll_x`, `scroll_y`), and `coordinate_validity` (`valid` vs `invalidated_by_viewport_change`).
3. **OCR Fallback Extraction**: Runs Windows OCR when DOM/AX labels are sparse (e.g., canvas widgets, icon-only controls, or unlabelled visual groups) to correlate nearby visible text labels by bounding-box spatial proximity (`min_distance`).

## 3. Responsive Coordinate Safety

Stage 32 strictly avoids brittle absolute pixel-coordinate reliance across responsive layouts:
- Structural DOM and ARIA locators always take precedence over pixel coordinates (`validate_coordinate_freshness`).
- If the viewport width/height, DPI scale factor, or scroll offset changes after snapshot capture (e.g. responsive resize from desktop `1280px` to mobile `375px`), visual coordinates are marked invalid/stale (`invalidate_visual_coordinates`) while structural locators (`data-testid`, `id`, `aria-label`) remain valid.
- Sensitive fields (e.g., EEO disclosures, SSN/government IDs) respect `redact_sensitive_screenshots` settings so sensitive personal details are masked before long-term screenshot retention.
