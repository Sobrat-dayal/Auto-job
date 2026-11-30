"""Live Form Revalidation, Conditional Follow-Up Exploration & Dynamic Reinspection (Stage 33)."""

from __future__ import annotations

import logging
from typing import Any, Optional

from playwright.async_api import Page
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationCompletionConditionalBranchModel,
    ApplicationCompletionSessionModel,
)
from app.recruitment.applications.completion.errors import StaleFormStructureError
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FormInspectRequest,
    FormSnapshotSchema,
    InspectionMode,
)
from app.recruitment.applications.form_intelligence.fields.locators import (
    field_locator_engine,
)
from app.recruitment.applications.form_intelligence.observation.dom_inspector import (
    structural_dom_inspector,
)
from app.recruitment.applications.form_intelligence.service import form_intelligence_service

logger = logging.getLogger("autonom.recruitment.applications.completion.dynamic.reinspector")


class DynamicFormReinspector:
    """Revalidates live DOM/locators against Stage 32 schemas and triggers Stage 32 reinspection on mutations."""

    async def validate_live_schema_and_locators(
        self,
        *,
        page: Page,
        expected_snapshot: FormSnapshotSchema,
    ) -> dict[str, Any]:
        """Checks current DOM controls and locators against stored Stage 32 snapshot."""
        dom_res = await structural_dom_inspector.inspect_page(page)
        live_controls = dom_res.get("controls", [])
        live_keys = {
            (c.get("id_attr") or c.get("name_attr") or c.get("tag"))
            for c in live_controls
            if c.get("visible", True)
        }
        stored_keys = {
            f.field_key
            for f in expected_snapshot.fields
            if f.is_visible and not f.is_submission_control
        }

        stale_fields: list[str] = []
        for fld in expected_snapshot.fields:
            if not fld.is_visible or fld.is_submission_control:
                continue
            if fld.control_type == ControlType.RADIO_GROUP:
                try:
                    if await page.locator(f'input[type="radio"][name="{fld.field_key}"]').count() >= 1:
                        continue
                except Exception:
                    pass
            cands = [
                {
                    "locator_strategy": loc.locator_strategy,
                    "locator_value": loc.locator_value,
                    "frame_origin": loc.frame_origin,
                }
                for loc in fld.locators
            ]
            if not cands:
                continue
            checked = await field_locator_engine.validate_locators_against_page(page, cands)
            if not any(c["validation_state"].value == "valid" for c in checked):
                stale_fields.append(fld.field_key)

        missing_from_dom = stored_keys - live_keys
        new_in_dom = live_keys - stored_keys
        material_drift = bool(stale_fields) or bool(missing_from_dom)

        return {
            "is_valid": not material_drift,
            "material_drift": material_drift,
            "stale_fields": stale_fields,
            "missing_keys": sorted(missing_from_dom),
            "new_keys": sorted(new_in_dom),
            "live_controls_count": len(live_controls),
        }

    async def reinspect_with_stage32(
        self,
        session: AsyncSession,
        *,
        completion_session: ApplicationCompletionSessionModel,
        actor_id: str,
        page: Page,
        override_profile: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Captures current live DOM HTML safely and delegates full Stage 32 reinspection cleanly."""
        html = await page.content()
        prev_snapshot_id = completion_session.form_snapshot_id
        # Commit current write lock cleanly so Stage 32 internal Auth audit never hits SQLite lock waits
        await session.commit()

        summary = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=completion_session.intent_id,
            actor_id=actor_id,
            req=FormInspectRequest(
                target_url=completion_session.approved_destination_url,
                inspection_mode=InspectionMode.FIXTURE_TEST
                if completion_session.is_fixture_mode
                else InspectionMode.HYBRID,
                existing_browser_session_id=completion_session.browser_session_id,
                html_fixture_content=html if completion_session.is_fixture_mode else None,
                capture_screenshots=False,
            ),
            override_applicant_profile=override_profile,
        )
        if not summary.active_snapshot_id:
            raise StaleFormStructureError(
                f"Stage 32 reinspection failed to capture active snapshot for session '{completion_session.id}'."
            )

        new_snap = await form_intelligence_service.get_form_snapshot(session, summary.active_snapshot_id)
        completion_session.form_snapshot_id = new_snap.id
        completion_session.form_version = new_snap.version_number
        completion_session.current_step_key = new_snap.current_step_key
        await session.flush()

        return {
            "previous_snapshot_id": prev_snapshot_id,
            "new_snapshot": new_snap,
            "summary": summary,
        }

    async def record_conditional_reveal(
        self,
        session: AsyncSession,
        *,
        completion_session: ApplicationCompletionSessionModel,
        trigger_field_id: str,
        trigger_question: str,
        approved_value: str,
        prev_snapshot_id: str,
        new_snapshot: FormSnapshotSchema,
        prev_field_keys: set[str],
    ) -> list[str]:
        """Persists newly discovered dependent fields from live conditional branch changes."""
        revealed = [f for f in new_snapshot.fields if f.field_key not in prev_field_keys and f.is_visible]
        revealed_ids = [f.id for f in revealed]
        session.add(
            ApplicationCompletionConditionalBranchModel(
                session_id=completion_session.id,
                trigger_field_id=trigger_field_id,
                trigger_question=trigger_question,
                approved_trigger_value=approved_value,
                previous_snapshot_id=prev_snapshot_id,
                new_snapshot_id=new_snapshot.id,
                revealed_field_ids_json=revealed_ids,
                sensitive_reevaluation_triggered=True,
                status="reinspected",
            )
        )
        await session.flush()
        return revealed_ids


dynamic_form_reinspector = DynamicFormReinspector()
