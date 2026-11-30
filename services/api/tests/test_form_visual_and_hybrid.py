"""Stage 32 Tests: Visual Fallback Grounding, Coordinate Metadata, and Responsive Layout Invalidation."""

from uuid import uuid4
import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.recruitment.applications.form_intelligence.contracts import (
    FormInspectRequest,
    HybridConfidenceCategory,
    InspectionMode,
)
from app.recruitment.applications.form_intelligence.service import form_intelligence_service
from app.recruitment.applications.preparation.contracts import IntentCreateRequest
from app.recruitment.applications.preparation.intents.registry import intent_registry


@pytest.mark.asyncio
async def test_visual_fallback_and_responsive_coordinate_invalidation():
    """Required Tests 133 & 134: Visual fallback screenshot capture + viewport shift invalidation."""
    html = """
    <!DOCTYPE html>
    <html><body style="margin:0;padding:24px;">
      <form id="vis-form">
        <label for="email">Work Email</label>
        <input id="email" name="email" type="email" style="display:block;margin-bottom:16px;" required />
        <!-- Graphical custom control with incomplete semantic attributes -->
        <div id="custom-widget" data-custom-control="true" role="textbox" tabindex="0"
             style="width:240px;height:36px;border:1px solid #333;background:#fff;padding:4px;">Enter Portfolio Note</div>
        <button id="submit-btn" type="submit">Apply</button>
      </form>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_vis_{uuid4().hex[:8]}", display_title="Visual Designer", normalized_title="visual designer", status="active"
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "user_test", IntentCreateRequest(applicant_profile_id="prof_1", canonical_job_id=job.id)
        )
        await session.commit()
        summary = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="user_test",
            req=FormInspectRequest(
                target_url="https://fixture.local/visual",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=True,
                viewport_width=1280,
                viewport_height=800,
            ),
        )
        snap = await form_intelligence_service.get_form_snapshot(session, summary.active_snapshot_id)

        email_fld = next(f for f in snap.fields if f.field_key == "email")
        assert email_fld.hybrid_confidence in (
            HybridConfidenceCategory.STRUCTURALLY_AND_VISUALLY_CONFIRMED,
            HybridConfidenceCategory.STRUCTURALLY_VERIFIED,
        )
        assert len(email_fld.visual_evidence) == 1
        assert email_fld.visual_evidence[0].coordinates_meta.viewport_width == 1280
        assert email_fld.visual_evidence[0].is_stale is False

        custom_fld = next(f for f in snap.fields if f.field_key == "custom-widget")
        assert len(custom_fld.visual_evidence) == 1
        assert custom_fld.visual_evidence[0].bounding_box.get("width", 0) >= 200

        # Simulate responsive resize to narrow viewport -> visual coordinates MUST invalidate cleanly!
        inval_res = await form_intelligence_service.invalidate_visual_and_locators_on_change(
            session,
            snapshot_id=snap.id,
            current_viewport={"width": 480, "height": 700, "zoom_level": 1.0, "scroll_x": 0, "scroll_y": 0},
        )
        assert inval_res["invalidated_visual_boxes"] >= 2

        updated_snap = await form_intelligence_service.get_form_snapshot(session, snap.id)
        assert updated_snap.is_stale is True
        upd_custom = next(f for f in updated_snap.fields if f.field_key == "custom-widget")
        assert upd_custom.visual_evidence[0].is_stale is True
