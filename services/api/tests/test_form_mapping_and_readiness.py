"""Stage 32 Tests: Applicant Mapping, Experience Distinction, Missing Facts, Conflicts, Sensitivity, AI Guard & Stage 33 Readiness."""

from uuid import uuid4
import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.recruitment.applications.form_intelligence.contracts import (
    FormInspectRequest,
    InspectionMode,
    MappingConfidence,
    MappingReviewRequest,
    MappingType,
    SensitiveQuestionCategory,
    Stage33ReadinessState,
)
from app.recruitment.applications.form_intelligence.errors import AIOutputValidationError
from app.recruitment.applications.form_intelligence.mapping.ai_classifier import ai_form_validator
from app.recruitment.applications.form_intelligence.service import form_intelligence_service
from app.recruitment.applications.preparation.contracts import IntentCreateRequest
from app.recruitment.applications.preparation.intents.registry import intent_registry
from app.recruitment.applications.preparation.service import application_preparation_service
from app.recruitment.resume.contracts import ResumeCreateRequest
from app.recruitment.resume.service import resume_intelligence_service


@pytest.mark.asyncio
async def test_verified_mapping_stage31_dossier_integration_and_city_minimization():
    """Required Tests 142 & 151: Provenance-backed Stage 21 + Stage 31 dossier integration + address scope."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="full-app">
        <label for="fname">First Name</label>
        <input id="fname" name="first_name" type="text" required />
        <label for="email">Email Address</label>
        <input id="email" name="email" type="email" required />
        <label for="city">City</label>
        <input id="city" name="city" type="text" />
        <label for="degree">Highest Degree</label>
        <select id="degree" name="degree">
          <option value="bs">Bachelor's Degree</option>
          <option value="ms">Master's Degree</option>
        </select>
        <label for="resume">Resume PDF</label>
        <input id="resume" name="resume" type="file" accept=".pdf" required />
        <button type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    # Create a verified Stage 23 resume artifact so Stage 31 Dossier links a valid PDF resume
    created_res = await resume_intelligence_service.create_resume(
        ResumeCreateRequest(profile_id="prof_primary_applicant", title="Verified Systems Resume")
    )
    created_res.status = "approved"  # type: ignore[assignment]

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_map_{uuid4().hex[:8]}", display_title="Distributed Systems Eng", normalized_title="distributed", status="active"
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "user_test", IntentCreateRequest(applicant_profile_id="prof_primary_applicant", canonical_job_id=job.id)
        )
        # Prepare Stage 31 dossier first
        dossier = await application_preparation_service.prepare_dossier(session, intent.id, actor="user_test")
        assert dossier.id is not None
        await session.commit()

        summary = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="user_test",
            req=FormInspectRequest(
                target_url="https://fixture.local/apply",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile={
                "profile_id": "prof_primary_applicant",
                "first_name": "Alex",
                "last_name": "Mercer",
                "full_name": "Alex Mercer",
                "emails": ["alex.mercer@example.com"],
                "location": {"city": "San Francisco", "state": "CA", "country": "USA", "street": "123 Secret St"},
                "educations": [{"id": "edu1", "degree": "Bachelor of Technology", "academic_status": "completed", "end_date": "2023-05"}],
            },
        )
        snap = await form_intelligence_service.get_form_snapshot(session, summary.active_snapshot_id)
        mappings = await form_intelligence_service.get_form_mappings(session, snap.id)
        by_key = {f.field_key: next(m for m in mappings if m.field_id == f.id) for f in snap.fields}

        # Verify city ONLY gets city, never leaking street address!
        assert by_key["city"].redacted_preview == "San Francisco"
        assert "123 Secret" not in (by_key["city"].redacted_preview or "")

        # Verify degree option equivalence (Bachelor of Technology -> Bachelor's Degree)
        assert by_key["degree"].mapping_confidence == MappingConfidence.VALIDATED_EQUIVALENT.value
        assert by_key["degree"].selected_option_label == "Bachelor's Degree"

        # Verify resume artifact reference mapped locally without upload
        assert by_key["resume"].mapping_type == MappingType.APPROVED_DOCUMENT_REFERENCE.value
        assert by_key["resume"].never_filled_verified is True
        assert by_key["resume"].value_ref.get("future_upload_prohibited_in_stage32") is True

        # Verify Stage 33 handoff contract
        readiness = await form_intelligence_service.get_readiness_report(session, snap.id)
        assert readiness is not None
        assert readiness.submission_confirmed is False
        assert readiness.completion_executed is False
        assert readiness.stage33_handoff_contract.requires_live_revalidation_in_stage33 is True
        assert readiness.stage33_handoff_contract.dossier_id == dossier.id


@pytest.mark.asyncio
async def test_wrong_experience_mapping_academic_vs_paid_professional():
    """Required Test 143: Never substitute academic Python projects for paid professional Python experience."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="exp-form">
        <label for="py_exp">How many years of paid professional Python experience do you have?</label>
        <input id="py_exp" name="py_exp" type="number" required />
        <button type="submit">Apply</button>
      </form>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_exp_{uuid4().hex[:8]}", display_title="Python Dev", normalized_title="python dev", status="active"
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "user_test", IntentCreateRequest(applicant_profile_id="prof_student", canonical_job_id=job.id)
        )
        await session.commit()
        summary = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="user_test",
            req=FormInspectRequest(
                target_url="https://fixture.local/exp",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile={
                "profile_id": "prof_student",
                "employments": [],
                "academic_projects": [{"id": "p1", "title": "Python Distributed Compiler", "skills": ["Python"]}],
            },
        )
        mappings = await form_intelligence_service.get_form_mappings(session, summary.active_snapshot_id)
        py_map = next(m for m in mappings if m.mapping_type != MappingType.NOT_APPLICABLE.value)
        assert py_map.mapping_type == MappingType.UNSUPPORTED.value
        assert py_map.mapping_confidence == MappingConfidence.MISSING.value
        assert py_map.requires_human_review is True
        assert "paid professional employment" in py_map.explanation.lower()


@pytest.mark.asyncio
async def test_missing_facts_conflicting_graduation_and_sensitive_guards():
    """Required Tests 141, 144, 145: Sensitive auth/demographic/consent + Missing field + Conflicting dates."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="edge-form">
        <label for="grad_date">University Graduation Date *</label>
        <input id="grad_date" name="grad_date" type="text" required />
        <label for="clearance_code">Security Clearance Sponsor Code *</label>
        <input id="clearance_code" name="clearance_code" type="text" required />
        <fieldset>
          <legend>Are you legally authorized to work in the United States?</legend>
          <label><input type="radio" name="work_auth" value="Yes" required /> Yes</label>
          <label><input type="radio" name="work_auth" value="No" /> No</label>
        </fieldset>
        <fieldset>
          <legend>Voluntary Self-Identification: Disability Status</legend>
          <label><input type="radio" name="disability" value="Yes" /> Yes</label>
          <label><input type="radio" name="disability" value="No" /> No</label>
          <label><input type="radio" name="disability" value="Decline" /> Prefer not to say</label>
        </fieldset>
        <label><input id="attest" type="checkbox" required /> I certify this information is accurate and true</label>
        <button type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_sens_{uuid4().hex[:8]}", display_title="Gov Systems", normalized_title="gov systems", status="active"
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "user_test", IntentCreateRequest(applicant_profile_id="prof_conf", canonical_job_id=job.id)
        )
        await session.commit()
        summary = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="user_test",
            req=FormInspectRequest(
                target_url="https://fixture.local/edge",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile={
                "profile_id": "prof_conf",
                "educations": [
                    {"id": "e1", "degree": "B.S.", "academic_status": "completed", "end_date": "2022-05"},
                    {"id": "e2", "degree": "B.S.", "academic_status": "completed", "end_date": "2023-05"},
                ],
                "work_authorization": {"authorized_countries": ["United States"], "confirmed_by_user": True},
            },
        )
        snap_id = summary.active_snapshot_id
        conflicts = await form_intelligence_service.get_mapping_conflicts(session, snap_id)
        assert any(c.conflict_type == "conflicting_graduation_dates" for c in conflicts)

        missing = await form_intelligence_service.get_missing_information(session, snap_id)
        assert any("Security Clearance" in m.question_text for m in missing)

        sens = await form_intelligence_service.get_sensitive_questions(session, snap_id)
        sens_cats = {s.sensitivity_category for s in sens}
        assert SensitiveQuestionCategory.WORK_AUTHORIZATION in sens_cats
        assert SensitiveQuestionCategory.DISABILITY_DISCLOSURE in sens_cats
        assert SensitiveQuestionCategory.LEGAL_ATTESTATION in sens_cats
        assert all(s.auto_fill_blocked is True for s in sens)

        # Human Review interaction test
        mappings = await form_intelligence_service.get_form_mappings(session, snap_id)
        work_map = next(m for m in mappings if m.mapping_type == MappingType.SENSITIVE_ANSWER_REQUIRED.value)
        reviewed = await form_intelligence_service.review_mapping(
            session, work_map.id, MappingReviewRequest(decision="approve", notes="Confirmed by applicant")
        )
        assert reviewed.review_status == "approved"
        assert reviewed.version == 2


def test_ai_output_contract_validation_rejects_fabricated_keys_or_injection():
    with pytest.raises(AIOutputValidationError):
        ai_form_validator.validate_ai_output(
            raw_json={
                "field_id": "wrong_id",
                "proposed_semantic_category": "email",
                "source_evidence": "label says email",
                "suggested_mapping_key": "email",
                "uncertainty": "low",
                "review_required": False,
            },
            expected_field_id="fld_1",
            valid_applicant_keys={"email"},
        )

    with pytest.raises(AIOutputValidationError):
        ai_form_validator.validate_ai_output(
            raw_json={
                "field_id": "fld_1",
                "proposed_semantic_category": "screening_question",
                "source_evidence": "label text",
                "suggested_mapping_key": "invented_secret_clearance",
                "uncertainty": "high",
                "review_required": True,
            },
            expected_field_id="fld_1",
            valid_applicant_keys={"email", "first_name"},
        )
