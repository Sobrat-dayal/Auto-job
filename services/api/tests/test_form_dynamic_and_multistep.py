"""Stage 32 Tests: Conditional Questions, Multi-Step Forms, Unknown Later Steps, Versioning & Stale Locators."""

from uuid import uuid4
import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.recruitment.applications.form_intelligence.contracts import (
    FormCoverageState,
    FormInspectRequest,
    InspectionMode,
    InspectionStatus,
    LocatorValidationState,
    Stage33ReadinessState,
)
from app.recruitment.applications.form_intelligence.fields.locators import field_locator_engine
from app.recruitment.applications.form_intelligence.service import form_intelligence_service
from app.recruitment.applications.preparation.contracts import IntentCreateRequest
from app.recruitment.applications.preparation.intents.registry import intent_registry


@pytest.mark.asyncio
async def test_conditional_question_graph_and_fixture_exploration():
    """Required Test 135: Conditional Question with Visa Sponsorship."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="cond-form">
        <fieldset>
          <legend>Do you require visa sponsorship?</legend>
          <label><input type="radio" name="sponsorship" value="yes" /> Yes</label>
          <label><input type="radio" name="sponsorship" value="no" /> No</label>
        </fieldset>
        <div id="follow-up-wrap" style="display:none;" data-show-if="sponsorship == 'yes'">
          <label for="sponsorship_details">Specify sponsorship requirements</label>
          <input id="sponsorship_details" name="sponsorship_details" type="text" required />
        </div>
        <button type="submit">Submit</button>
      </form>
      <script>
        document.querySelectorAll('input[name="sponsorship"]').forEach(r => {
          r.addEventListener('change', (e) => {
            const wrap = document.getElementById('follow-up-wrap');
            wrap.style.display = (e.target.value === 'yes' && e.target.checked) ? 'block' : 'none';
          });
        });
      </script>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_cond_{uuid4().hex[:8]}", display_title="Systems Eng", normalized_title="systems eng", status="active"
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
                target_url="https://fixture.local/conditional",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                explore_conditional_fixtures=True,
                capture_screenshots=False,
            ),
        )
        snap = await form_intelligence_service.get_form_snapshot(session, summary.active_snapshot_id)
        assert len(snap.conditions) >= 1
        dep_fld = next((f for f in snap.fields if f.field_key == "sponsorship_details"), None)
        assert dep_fld is not None
        assert dep_fld.is_conditional is True


@pytest.mark.asyncio
async def test_multistep_fixture_exploration_never_submits():
    """Required Test 136: 4-Step Application Fixture."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="ms-form">
        <div id="step1" class="form-step active" data-step="step_1" data-step-name="Personal Information">
          <label for="first_name">First Name</label>
          <input id="first_name" type="text" required />
          <button id="next1" type="button" onclick="showStep('step2')">Next</button>
        </div>
        <div id="step2" class="form-step" style="display:none;" data-step="step_2" data-step-name="Education">
          <label for="degree">Degree</label>
          <input id="degree" type="text" required />
          <button id="next2" type="button" onclick="showStep('step3')">Next</button>
        </div>
        <div id="step3" class="form-step" style="display:none;" data-step="step_3" data-step-name="Experience">
          <label for="employer">Recent Employer</label>
          <input id="employer" type="text" />
          <button id="next3" type="button" onclick="showStep('step4')">Next</button>
        </div>
        <div id="step4" class="form-step" style="display:none;" data-step="step_4" data-step-name="Review & Submit">
          <label><input id="certify" type="checkbox" required /> I certify this information is accurate</label>
          <button id="final_submit" type="submit">Submit Application</button>
        </div>
      </form>
      <script>
        function showStep(id) {
          document.querySelectorAll('.form-step').forEach(el => {
            el.style.display = 'none';
            el.classList.remove('active');
          });
          const tgt = document.getElementById(id);
          tgt.style.display = 'block';
          tgt.classList.add('active');
        }
      </script>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_ms_{uuid4().hex[:8]}", display_title="Staff Eng", normalized_title="staff eng", status="active"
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
                target_url="https://fixture.local/multistep",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                explore_multistep_fixtures=True,
                capture_screenshots=False,
            ),
        )
        assert summary.submission_confirmed is False
        nav = await form_intelligence_service.get_form_navigation(session, summary.active_snapshot_id)
        assert len(nav["steps"]) == 4
        assert any(s["is_submission_boundary"] for s in nav["steps"])
        assert nav["coverage_state"] == FormCoverageState.FULL_FORM_OBSERVED.value


@pytest.mark.asyncio
async def test_unknown_later_steps_mandatory_passive_honesty():
    """Required Test 137 (Mandatory): Passive inspection MUST mark unexplored later steps as UNKNOWN."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="portal-step1">
        <div data-step="1" data-step-name="Basic Info">
          <label for="email">Email Address</label>
          <input id="email" name="email" type="email" required />
          <button id="continue-btn" type="button">Continue</button>
        </div>
      </form>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_unk_{uuid4().hex[:8]}", display_title="AI Engineer", normalized_title="ai engineer", status="active"
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "user_test", IntentCreateRequest(applicant_profile_id="prof_1", canonical_job_id=job.id)
        )
        await session.commit()
        # Note: passive mode (explore_multistep_fixtures=False)
        summary = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="user_test",
            req=FormInspectRequest(
                target_url="https://fixture.local/step1",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                explore_multistep_fixtures=False,
                capture_screenshots=False,
            ),
            override_applicant_profile={
                "profile_id": "prof_1",
                "emails": ["jane@example.com"],
            },
        )
        assert summary.status == InspectionStatus.PARTIALLY_INSPECTED
        assert summary.coverage_state == FormCoverageState.ADDITIONAL_STEPS_UNKNOWN
        # MUST NOT claim full authorization readiness!
        assert summary.readiness_state != Stage33ReadinessState.READY_FOR_AUTHORIZED_COMPLETION
        assert summary.readiness_state == Stage33ReadinessState.READY_FOR_PARTIAL_COMPLETION

        readiness = await form_intelligence_service.get_readiness_report(session, summary.active_snapshot_id)
        assert readiness is not None
        assert readiness.unobserved_steps_exist is True
        assert any("Subsequent multi-step screens" in b for b in readiness.blockers)


@pytest.mark.asyncio
async def test_stale_form_locators_and_version_diff():
    """Required Test 146: Version A vs Version B locator staleness & ambiguity."""
    from app.browser.contracts import BrowserSessionCreateRequest
    from app.browser.service import BrowserService

    bsvc = BrowserService.get_instance()
    async with async_session_factory() as session:
        bsess = await bsvc.create_session(session, BrowserSessionCreateRequest(is_headless=True))
        live = bsvc.session_manager.get_live_session(bsess.id)
        page = live.get_active_page()

        # Version A
        await page.set_content("<form><label for='fname_v1'>First Name</label><input id='fname_v1' type='text'/></form>")
        locs_v1 = field_locator_engine.generate_candidates(
            {"tag": "input", "id_attr": "fname_v1", "name_attr": None, "role": "textbox"},
            primary_label="First Name",
            visual_evidence=None,
            observation_version=1,
        )
        res_v1 = await field_locator_engine.validate_locators_against_page(page, locs_v1)
        assert res_v1[0]["validation_state"] == LocatorValidationState.VALID

        # Replace control in Version B + create ambiguous duplicate inputs
        await page.set_content(
            "<form><label for='fname_v2'>First Name</label><input id='fname_v2' type='text'/>"
            "<input class='dup' type='text'/><input class='dup' type='text'/></form>"
        )
        res_v1_on_v2 = await field_locator_engine.validate_locators_against_page(page, locs_v1)
        assert res_v1_on_v2[0]["validation_state"] == LocatorValidationState.STALE
        assert res_v1_on_v2[0]["is_stale"] is True

        # Ambiguous selector check
        dup_locs = [{"priority_rank": 1, "locator_strategy": res_v1[0]["locator_strategy"], "locator_value": ".dup", "observation_version": 2, "is_primary": True}]
        res_dup = await field_locator_engine.validate_locators_against_page(page, dup_locs)
        assert res_dup[0]["validation_state"] == LocatorValidationState.AMBIGUOUS

        await bsvc.close_session(session, bsess.id)
