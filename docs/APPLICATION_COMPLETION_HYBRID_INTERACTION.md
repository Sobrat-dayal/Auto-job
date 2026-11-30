# Stage 33 — Hybrid Structural & Visual Form Interaction

## 1. Execution Strategy Hierarchy (`HybridFormExecutor`)

Defined in `services/api/app/recruitment/applications/completion/execution/hybrid_executor.py`:

1. **Structural DOM / Accessibility Priority**: `resolve_live_locator` sorts Stage 32 `LocatorCandidateSchema` entries by `priority_rank` and selects the first structural or ARIA locator resolving to a unique live DOM node (`count == 1`), assigning `ExecutionMethod.DOM_STRUCTURAL` or `ExecutionMethod.ACCESSIBILITY`.
2. **Radio Group Resolution**: Radio groups sharing a `name` attribute verify group presence (`count >= 1`) and select exact `<input type="radio" name="..." value="...">` controls cleanly.
3. **Playwright Action Execution**: Reuses Stage 16 `BrowserService.execute_action` for `FILL`, `CHECK`, and `SET_INPUT_FILES`, plus normalized option matching for native `<select>` dropdowns and custom combobox widgets.
4. **Fresh Visual Grounding Fallback**: Only when structural/ARIA locators fail or custom widgets require visual targeting AND `enable_visual_fallback=True`, `_execute_visual_fallback` runs.

## 2. Visual Viewport Alignment & Fresh Screenshot Safety

Before performing any coordinate click:
- Live browser `innerWidth`, `innerHeight`, `scrollX`, `scrollY`, and `devicePixelRatio` are queried directly from Playwright (`page.evaluate`).
- A fresh viewport PNG screenshot (`*_pre.png`) is saved under `settings.data_dir / "artifacts" / "completion_screenshots"`.
- If stored `VisualEvidenceSchema.coordinates_meta` differs in `viewport_width` or `device_pixel_ratio` (e.g., viewport resized from `1280px` to `800px`), `StaleFormStructureError` is raised immediately, refusing blind clicks.
- Stage 18/19 `VisualComputerService.ground_query` assists live coordinate lookup when structural bounds are unavailable, followed by post-action screenshot verification (`*_post.png`).
