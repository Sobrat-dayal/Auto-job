"""Stage 32 Tests: Structural DOM, Accessibility, Custom Widgets, Uploads, Iframes & Shadow DOM."""

from uuid import uuid4
import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FieldRequiredness,
    FormCoverageState,
    FormInspectRequest,
    InspectionMode,
    SemanticCategory,
)
from app.recruitment.applications.form_intelligence.service import form_intelligence_service
from app.recruitment.applications.preparation.contracts import IntentCreateRequest
from app.recruitment.applications.preparation.intents.registry import intent_registry


@pytest.mark.asyncio
async def test_basic_html_form_inspection_zero_fill_zero_submit():
    """Required Test 131: Basic HTML Form."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="basic-apply">
        <h2>Personal Details</h2>
        <label for="first_name">First Name *</label>
        <input id="first_name" name="first_name" type="text" required />
        <label for="last_name">Last Name *</label>
        <input id="last_name" name="last_name" type="text" required />
        <label for="email">Email *</label>
        <input id="email" name="email" type="email" required />
        <label for="phone">Phone</label>
        <input id="phone" name="phone" type="tel" />
        <label for="city">City</label>
        <input id="city" name="city" type="text" />
        <label for="resume">Resume Upload *</label>
        <input id="resume" name="resume" type="file" accept=".pdf,.docx" required />
        <button id="submit-btn" type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_basic_{uuid4().hex[:8]}", display_title="Backend Dev", normalized_title="backend dev", status="active"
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
                target_url="https://fixture.local/basic",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
        )
        assert summary.submission_confirmed is False
        assert summary.completion_executed is False
        assert summary.active_snapshot_id is not None

        snap = await form_intelligence_service.get_form_snapshot(session, summary.active_snapshot_id)
        assert snap.submission_boundary_detected is True
        assert snap.coverage_state == FormCoverageState.FULL_FORM_OBSERVED

        cats = {f.field_key: f.semantic_category for f in snap.fields}
        assert cats["first_name"] == SemanticCategory.FIRST_NAME
        assert cats["last_name"] == SemanticCategory.LAST_NAME
        assert cats["email"] == SemanticCategory.EMAIL
        assert cats["phone"] == SemanticCategory.PHONE
        assert cats["city"] == SemanticCategory.CITY
        assert cats["resume"] == SemanticCategory.RESUME_UPLOAD
        assert cats["submit-btn"] == SemanticCategory.SUBMIT_ACTION

        resume_fld = next(f for f in snap.fields if f.field_key == "resume")
        assert resume_fld.control_type == ControlType.FILE_UPLOAD
        assert resume_fld.requiredness == FieldRequiredness.EXPLICITLY_REQUIRED
        assert any(r.rule_type == "allowed_extensions" and ".pdf" in (r.rule_value or "") for r in resume_fld.validation_rules)


@pytest.mark.asyncio
async def test_accessibility_custom_combobox_radio_and_upload_controls():
    """Required Tests 132, 139, 140."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="ax-form">
        <span id="lbl-city">Preferred Work City</span>
        <div id="city-combo" role="combobox" aria-labelledby="lbl-city" aria-describedby="city-hint" aria-controls="city-opts" aria-required="true" tabindex="0"></div>
        <div id="city-hint">Type a metropolitan area</div>
        <ul id="city-opts" role="listbox">
          <li role="option" data-value="sf">San Francisco</li>
          <li role="option" data-value="ny">New York</li>
        </ul>

        <fieldset>
          <legend>Preferred Work Arrangement</legend>
          <label><input type="radio" name="work_mode" value="remote" required /> Remote</label>
          <label><input type="radio" name="work_mode" value="hybrid" /> Hybrid</label>
        </fieldset>

        <div id="cl-drop" data-dropzone="true" aria-label="Cover Letter Upload">Drop cover letter PDF</div>
        <label for="transcript">Academic Transcript</label>
        <input id="transcript" name="transcript" type="file" accept="application/pdf" />

        <button type="submit">Apply</button>
      </form>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_ax_{uuid4().hex[:8]}", display_title="UX Engineer", normalized_title="ux engineer", status="active"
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
                target_url="https://fixture.local/ax",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
        )
        snap = await form_intelligence_service.get_form_snapshot(session, summary.active_snapshot_id)

        combo = next(f for f in snap.fields if f.field_key == "city-combo")
        assert combo.control_type == ControlType.COMBOBOX
        assert "Preferred Work City" in combo.question_text
        assert [o.option_label for o in combo.options] == ["San Francisco", "New York"]
        assert combo.requiredness == FieldRequiredness.EXPLICITLY_REQUIRED

        radio = next(f for f in snap.fields if f.control_type == ControlType.RADIO_GROUP)
        assert "Preferred Work Arrangement" in radio.question_text
        assert len(radio.options) == 2

        cl = next(f for f in snap.fields if f.field_key == "cl-drop")
        assert cl.control_type == ControlType.CUSTOM_DROPZONE
        assert cl.semantic_category == SemanticCategory.COVER_LETTER_UPLOAD

        tr = next(f for f in snap.fields if f.field_key == "transcript")
        assert tr.semantic_category == SemanticCategory.TRANSCRIPT_UPLOAD


@pytest.mark.asyncio
async def test_shadow_dom_open_and_closed_plus_iframe():
    """Required Tests 147 & 148: Shadow DOM & Iframe support with honest limitations."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="outer-form">
        <open-input-host id="open-host"></open-input-host>
        <closed-custom-widget id="closed-host" data-shadow-mode="closed" style="display:inline-block;width:200px;height:40px;"></closed-custom-widget>
        <iframe id="same-frame" srcdoc="<form><label for='gh'>GitHub Profile</label><input id='gh' name='github' type='url'/></form>"></iframe>
        <button type="submit">Submit</button>
      </form>
      <script>
        const openHost = document.getElementById('open-host');
        const sr = openHost.attachShadow({mode: 'open'});
        sr.innerHTML = '<label for="shadow_mail">Shadow Email</label><input id="shadow_mail" name="shadow_mail" type="email" required />';

        const closedHost = document.getElementById('closed-host');
        const csr = closedHost.attachShadow({mode: 'closed'});
        csr.innerHTML = '<input id="secret_inside" type="text" />';
      </script>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_sh_{uuid4().hex[:8]}", display_title="Web Components Eng", normalized_title="web components", status="active"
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
                target_url="https://fixture.local/shadow",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
        )
        snap = await form_intelligence_service.get_form_snapshot(session, summary.active_snapshot_id)

        # Open shadow input must be inspected
        shadow_fld = next((f for f in snap.fields if f.field_key == "shadow_mail"), None)
        assert shadow_fld is not None
        assert shadow_fld.is_in_shadow_dom is True
        assert shadow_fld.shadow_host_accessible is True
        assert shadow_fld.semantic_category == SemanticCategory.EMAIL

        # Same-origin iframe input must be inspected
        iframe_fld = next((f for f in snap.fields if f.field_key == "gh"), None)
        assert iframe_fld is not None
        assert iframe_fld.semantic_category == SemanticCategory.GITHUB_URL

        # Closed shadow host internals MUST NOT be falsely extracted, limitation recorded
        secret_fld = next((f for f in snap.fields if f.field_key == "secret_inside"), None)
        assert secret_fld is None
        closed_marker = next((f for f in snap.fields if not f.shadow_host_accessible), None)
        assert closed_marker is not None
        assert any("Closed Shadow DOM" in lim for lim in snap.limitations)

