"""Stage 33 Tests: Basic Form Completion, Dropdowns, Experience Integrity, Education, Screening Answers & Missing Facts."""

from uuid import uuid4

import pytest

from app.db.engine import async_session_factory
from app.db.models import AuthorizationGrantRecord, CanonicalJobModel
from app.recruitment.applications.completion.contracts import (
    CompletionSessionCreateRequest,
    CompletionSessionState,
    CompletionStartRequest,
    PreSubmissionReadinessState,
)
from app.recruitment.applications.completion.service import application_completion_service
from app.recruitment.applications.form_intelligence.contracts import (
    FormInspectRequest,
    InspectionMode,
)
from app.recruitment.applications.form_intelligence.service import form_intelligence_service
from app.recruitment.applications.preparation.contracts import IntentCreateRequest
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.applications.preparation.intents.registry import intent_registry


async def _grant_ordinary_fill(session, intent_id: str, url: str = "https://fixture.local/*") -> str:
    gid = f"grant_ord_{uuid4().hex[:8]}"
    grant = AuthorizationGrantRecord(
        id=gid,
        name="Stage 33 Ordinary Fill Grant",
        grant_type="workflow_scoped",
        subject_type="user",
        subject_id="*",
        workflow_id=intent_id,
        allowed_capabilities_json=[
            "application.form.fill.*",
            "application.form.select.*",
            "application.form.navigate.intermediate",
        ],
        resource_scope_json={"intent_id": intent_id},
        risk_limit="high",
        is_revoked=False,
        created_by="test_user",
    )
    session.add(grant)
    await session.flush()
    return gid


@pytest.mark.asyncio
async def test_basic_form_completion_readback_and_no_submit():
    """Required Test 133: Basic form fill, city minimization, DOM readback verification, zero submit."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="basic-apply">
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
        <label for="github">GitHub URL</label>
        <input id="github" name="github" type="url" />
        <button id="submit_btn" type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_basic_33",
        "version": "v2",
        "first_name": "Alex",
        "last_name": "Mercer",
        "full_name": "Alex Mercer",
        "emails": ["alex.mercer@example.com"],
        "phone": "+1-415-555-0199",
        "location": {"city": "San Francisco", "state": "CA", "country": "USA", "street": "742 Secret Blvd"},
        "github_url": "https://github.com/alexmercer",
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_c33_b_{uuid4().hex[:8]}", display_title="Systems Engineer", normalized_title="systems engineer", status="active"
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_basic_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = await _grant_ordinary_fill(session, intent.id)
        await session.commit()

        insp = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/basic",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        csess = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=intent.id,
                form_snapshot_id=insp.active_snapshot_id,
                is_fixture_mode=True,
                html_fixture_content=html,
                target_url="https://fixture.local/basic",
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        completed = await application_completion_service.start_completion(
            session, csess.id, actor_id="default_user", req=CompletionStartRequest()
        )
        await session.commit()

        assert completed.submitted_in_stage33 is False
        assert completed.submission_confirmed is False
        assert completed.submission_boundary_locked is True
        assert completed.fields_verified_count >= 6
        assert completed.state == CompletionSessionState.READY_FOR_SUBMISSION_HANDOFF

        # Verify actual Playwright DOM input values & city data minimization
        page = application_completion_service.browser_service.session_manager.get_live_session(
            completed.browser_session_id
        ).get_active_page()
        assert await page.locator("#first_name").input_value() == "Alex"
        assert await page.locator("#last_name").input_value() == "Mercer"
        assert await page.locator("#email").input_value() == "alex.mercer@example.com"
        assert await page.locator("#city").input_value() == "San Francisco"
        assert "742 Secret" not in await page.locator("#city").input_value()
        assert await page.locator("#github").input_value() == "https://github.com/alexmercer"

        await application_completion_service.cancel_session(session, csess.id, "Cleanup", actor_id="default_user")
        await session.commit()


@pytest.mark.asyncio
async def test_dropdowns_education_and_experience_integrity():
    """Required Tests 134, 135, 136: Dropdown equivalence, enrolled education preservation, no academic experience inflation."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="edu-exp">
        <label for="degree">Highest Degree</label>
        <select id="degree" name="degree">
          <option value="">Select</option>
          <option value="bachelors">Bachelor's Degree</option>
          <option value="masters">Master's Degree</option>
        </select>

        <label for="enrollment">Enrollment Status</label>
        <select id="enrollment" name="enrollment">
          <option value="">Select</option>
          <option value="enrolled">Currently Enrolled</option>
          <option value="graduated">Graduated</option>
        </select>

        <label for="grad_date">Expected Graduation Date</label>
        <input id="grad_date" name="grad_date" type="text" />

        <label for="py_years">How many years of full-time professional Python experience do you have? *</label>
        <input id="py_years" name="py_years" type="number" required />

        <button type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_student_33",
        "educations": [
            {
                "id": "edu_1",
                "degree": "Bachelor of Technology",
                "academic_status": "currently_enrolled",
                "expected_completion": "2027-05",
            }
        ],
        "employments": [
            {
                "id": "emp_intern",
                "company": "SummerStartup",
                "title": "Python Intern",
                "employment_type": "internship",
                "start_date": "2025-06",
                "end_date": "2025-11",
            }
        ],
        "academic_projects": [
            {"id": "proj_1", "title": "Python Distributed Compiler", "skills": ["Python"]},
        ],
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_c33_edu_{uuid4().hex[:8]}", display_title="Python Dev", normalized_title="python dev", status="active"
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_student_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = await _grant_ordinary_fill(session, intent.id)
        await session.commit()

        insp = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/edu",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        csess = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=intent.id,
                form_snapshot_id=insp.active_snapshot_id,
                is_fixture_mode=True,
                html_fixture_content=html,
                target_url="https://fixture.local/edu",
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        res = await application_completion_service.start_completion(session, csess.id, actor_id="default_user")
        await session.commit()

        page = application_completion_service.browser_service.session_manager.get_live_session(
            res.browser_session_id
        ).get_active_page()

        assert await page.locator("#degree").input_value() == "bachelors"
        assert await page.locator("#enrollment").input_value() == "enrolled"
        assert await page.locator("#grad_date").input_value() == "2027-05"
        # Full-time professional Python experience MUST NOT be filled with fake number!
        assert await page.locator("#py_years").input_value() == ""
        assert res.state == CompletionSessionState.WAITING_FOR_INFORMATION

        rep = await application_completion_service.generate_pre_submission_report(session, csess.id)
        assert rep.readiness_state == PreSubmissionReadinessState.MISSING_INFORMATION

        await application_completion_service.cancel_session(session, csess.id, "Cleanup", actor_id="default_user")
        await session.commit()


@pytest.mark.asyncio
async def test_screening_answers_char_limits_and_missing_facts():
    """Required Tests 137 & 138: Approved short variant for char limit + missing required field escalation."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="screen-form">
        <label for="why_company">Why do you want to work at ExampleCorp?</label>
        <textarea id="why_company" name="why_company" maxlength="60"></textarea>

        <label for="clearance">Security Clearance Sponsor Code *</label>
        <input id="clearance" name="clearance" type="text" required />

        <label for="email">Email *</label>
        <input id="email" name="email" type="email" required />

        <button type="submit">Apply</button>
      </form>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_screen_33",
        "emails": ["candidate@example.com"],
        "approved_answers": [
            {
                "id": "ans_why_1",
                "question_text": "Why do you want to work at ExampleCorp?",
                "answer_text": "I want to contribute to ExampleCorp's distributed platform reliability and scalable systems.",
                "short_variant": "Passionate about ExampleCorp distributed systems.",
                "state": "approved",
            }
        ],
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_c33_scr_{uuid4().hex[:8]}", display_title="Distributed Eng", normalized_title="distributed eng", status="active"
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_screen_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = await _grant_ordinary_fill(session, intent.id)
        await session.commit()

        insp = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/screen",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        csess = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=intent.id,
                form_snapshot_id=insp.active_snapshot_id,
                is_fixture_mode=True,
                html_fixture_content=html,
                target_url="https://fixture.local/screen",
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        res = await application_completion_service.start_completion(session, csess.id, actor_id="default_user")
        await session.commit()

        page = application_completion_service.browser_service.session_manager.get_live_session(
            res.browser_session_id
        ).get_active_page()

        # Shorter approved variant chosen without blind truncation!
        entered_why = await page.locator("#why_company").input_value()
        assert len(entered_why) <= 60
        assert "ExampleCorp" in entered_why
        # Independent safe field still completed cleanly!
        assert await page.locator("#email").input_value() == "candidate@example.com"
        # Missing clearance code never fabricated!
        assert await page.locator("#clearance").input_value() == ""
        assert res.state == CompletionSessionState.WAITING_FOR_INFORMATION

        await application_completion_service.cancel_session(session, csess.id, "Cleanup", actor_id="default_user")
        await session.commit()
