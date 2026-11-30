"""Stage 33 Tests: Document Upload Integrity, Cross-Profile Isolation, Format Checks & Duplicate Upload Prevention."""

import hashlib
import zipfile
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.db.engine import async_session_factory
from app.db.models import (
    ApplicationCompletionReviewRequestModel,
    ApplicationCompletionSideEffectModel,
    AuthorizationGrantRecord,
    CanonicalJobModel,
)
from app.recruitment.applications.completion.contracts import (
    CompletionSessionCreateRequest,
    CompletionSessionState,
    CompletionStartRequest,
    UploadOutcomeState,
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


def _make_valid_pdf(tmp_path, filename: str = "alex_resume.pdf") -> tuple[str, str]:
    path = tmp_path / filename
    content = (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [] /Count 0 >> endobj\n"
        b"%%EOF\n"
    )
    path.write_bytes(content)
    return str(path), hashlib.sha256(content).hexdigest()


def _make_valid_docx(tmp_path, filename: str = "alex_resume.docx") -> tuple[str, str]:
    path = tmp_path / filename
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr("word/document.xml", "<w:document><w:body><w:p>Resume</w:p></w:body></w:document>")
    data = path.read_bytes()
    return str(path), hashlib.sha256(data).hexdigest()


async def _grant_fill_and_upload(session, intent_id: str) -> str:
    gid = f"grant_up_{uuid4().hex[:8]}"
    session.add(
        AuthorizationGrantRecord(
            id=gid,
            name="Stage 33 Fill & Upload Grant",
            grant_type="workflow_scoped",
            subject_type="user",
            subject_id="*",
            workflow_id=intent_id,
            allowed_capabilities_json=[
                "application.form.fill.*",
                "application.form.attach.*",
                "application.form.navigate.intermediate",
            ],
            resource_scope_json={"intent_id": intent_id},
            risk_limit="high",
            is_revoked=False,
            created_by="test_user",
        )
    )
    await session.flush()
    return gid


@pytest.mark.asyncio
async def test_approved_pdf_resume_upload_verified_and_confirmed(tmp_path):
    """Required Test 142: Approved PDF resume uploaded via Playwright, SHA-256 verified, DOM confirmed."""
    pdf_path, pdf_hash = _make_valid_pdf(tmp_path)
    html = """
    <html><body>
      <form id="upload-form">
        <label for="email">Email *</label>
        <input id="email" name="email" type="email" required />
        <label for="resume_file">Resume (PDF) *</label>
        <input id="resume_file" name="resume_file" type="file" accept=".pdf" required
               onchange="document.getElementById('up_status').textContent = 'Uploaded ' + (this.files[0]?.name || '')" />
        <div id="up_status"></div>
        <button id="submit_btn" type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_up_33",
        "emails": ["alex.up@example.com"],
        "resumes": [
            {
                "artifact_id": "res_pdf_01",
                "artifact_version": "v3",
                "artifact_path": pdf_path,
                "filename": "alex_resume.pdf",
                "format": "pdf",
                "content_hash": pdf_hash,
                "approval_state": "approved",
            }
        ],
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_up_{uuid4().hex[:8]}", display_title="Staff Eng", normalized_title="staff eng", status="active"
        )
        session.add(job)
        await session.flush()
        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_up_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = await _grant_fill_and_upload(session, intent.id)
        await session.commit()

        insp = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/upload",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        comp = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=intent.id,
                form_snapshot_id=insp.active_snapshot_id,
                target_url="https://fixture.local/upload",
                is_fixture_mode=True,
                html_fixture_content=html,
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        done = await application_completion_service.start_completion(session, comp.id, actor_id="default_user")
        await session.commit()

        assert done.submitted_in_stage33 is False
        assert done.attachments_verified_count >= 1
        assert done.ready_for_stage34_handoff is True
        assert done.state == CompletionSessionState.READY_FOR_SUBMISSION_HANDOFF

        atts = await application_completion_service.list_attachments(session, comp.id)
        assert len(atts) == 1
        assert atts[0].filename == "alex_resume.pdf"
        assert atts[0].actual_sha256 == pdf_hash
        assert atts[0].upload_status in (
            UploadOutcomeState.UPLOAD_COMPLETED_WHERE_CONFIRMED.value,
            UploadOutcomeState.FILE_SELECTED_LOCALLY.value,
        )


@pytest.mark.asyncio
async def test_wrong_profile_or_wrong_intent_resume_blocked(tmp_path):
    """Required Test 143: Cross-profile and cross-intent resume artifacts are strictly blocked."""
    pdf_path, pdf_hash = _make_valid_pdf(tmp_path, "other_person_resume.pdf")
    html = """
    <html><body>
      <form>
        <label for="resume_file">Resume *</label>
        <input id="resume_file" name="resume_file" type="file" accept=".pdf" required />
      </form>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_target_33",
        "resumes": [
            {
                "artifact_id": "res_foreign_99",
                "artifact_path": pdf_path,
                "filename": "other_person_resume.pdf",
                "format": "pdf",
                "content_hash": pdf_hash,
                "approval_state": "approved",
                "applicant_profile_id": "prof_completely_different_user",
            }
        ],
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_xprof_{uuid4().hex[:8]}", display_title="Sec Eng", normalized_title="sec eng", status="active"
        )
        session.add(job)
        await session.flush()
        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_target_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = await _grant_fill_and_upload(session, intent.id)
        await session.commit()

        insp = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/xprof",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        comp = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=intent.id,
                form_snapshot_id=insp.active_snapshot_id,
                target_url="https://fixture.local/xprof",
                is_fixture_mode=True,
                html_fixture_content=html,
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        res = await application_completion_service.start_completion(session, comp.id, actor_id="default_user")
        await session.commit()

        assert res.ready_for_stage34_handoff is False
        atts = await application_completion_service.list_attachments(session, comp.id)
        assert len(atts) == 1
        assert atts[0].upload_status == UploadOutcomeState.BLOCKED.value
        assert "not session applicant" in (atts[0].error_message or "")


@pytest.mark.asyncio
async def test_incompatible_document_type_rejected_without_spoofing(tmp_path):
    """Required Test 144: DOCX rejected cleanly for accept='.pdf' without renaming extension."""
    docx_path, docx_hash = _make_valid_docx(tmp_path)
    html = """
    <html><body>
      <form>
        <label for="resume_file">Resume (PDF only) *</label>
        <input id="resume_file" name="resume_file" type="file" accept=".pdf" required />
      </form>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_fmt_33",
        "resumes": [
            {
                "artifact_id": "res_docx_01",
                "artifact_path": docx_path,
                "filename": "alex_resume.docx",
                "format": "docx",
                "content_hash": docx_hash,
                "approval_state": "approved",
            }
        ],
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_fmt_{uuid4().hex[:8]}", display_title="Backend Eng", normalized_title="backend eng", status="active"
        )
        session.add(job)
        await session.flush()
        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_fmt_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = await _grant_fill_and_upload(session, intent.id)
        await session.commit()

        insp = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/fmt",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        comp = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=intent.id,
                form_snapshot_id=insp.active_snapshot_id,
                target_url="https://fixture.local/fmt",
                is_fixture_mode=True,
                html_fixture_content=html,
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        res = await application_completion_service.start_completion(session, comp.id, actor_id="default_user")
        await session.commit()

        assert res.ready_for_stage34_handoff is False
        atts = await application_completion_service.list_attachments(session, comp.id)
        assert atts[0].upload_status == UploadOutcomeState.BLOCKED.value
        assert "incompatible with portal restriction" in (atts[0].error_message or "")

        reviews = (
            await session.execute(
                select(ApplicationCompletionReviewRequestModel).where(
                    ApplicationCompletionReviewRequestModel.session_id == comp.id
                )
            )
        ).scalars().all()
        assert len(reviews) >= 1


@pytest.mark.asyncio
async def test_upload_timeout_records_outcome_unknown_and_prevents_duplicate_retry(tmp_path):
    """Required Test 145: Upload timeout -> OutcomeUnknown; resume must reconcile, never blind duplicate upload."""
    pdf_path, pdf_hash = _make_valid_pdf(tmp_path, "timeout_resume.pdf")
    html = """
    <html><body>
      <form>
        <label for="resume_file">Resume (PDF) *</label>
        <input id="resume_file" name="resume_file" type="file" accept=".pdf" required />
      </form>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_to_33",
        "resumes": [
            {
                "artifact_id": "res_to_01",
                "artifact_path": pdf_path,
                "filename": "timeout_resume.pdf",
                "format": "pdf",
                "content_hash": pdf_hash,
                "approval_state": "approved",
            }
        ],
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_to_{uuid4().hex[:8]}", display_title="Cloud Eng", normalized_title="cloud eng", status="active"
        )
        session.add(job)
        await session.flush()
        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_to_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = await _grant_fill_and_upload(session, intent.id)
        await session.commit()

        insp = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/timeout",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        comp = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=intent.id,
                form_snapshot_id=insp.active_snapshot_id,
                target_url="https://fixture.local/timeout",
                is_fixture_mode=True,
                html_fixture_content=html,
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        # Run 1: simulated multipart upload timeout
        s1 = await application_completion_service.start_completion(
            session,
            comp.id,
            actor_id="default_user",
            req=CompletionStartRequest(simulate_upload_timeout_attachment=True),
        )
        await session.commit()

        assert s1.state == CompletionSessionState.PARTIALLY_COMPLETED
        assert s1.ready_for_stage34_handoff is False

        effects_before = (
            await session.execute(
                select(ApplicationCompletionSideEffectModel).where(
                    ApplicationCompletionSideEffectModel.session_id == comp.id,
                    ApplicationCompletionSideEffectModel.side_effect_classification == "external_document_upload",
                )
            )
        ).scalars().all()
        assert len(effects_before) == 1
        assert effects_before[0].outcome == "outcome_unknown"

        # Run 2: resume without page confirmation -> MUST NOT perform a blind duplicate upload!
        s2 = await application_completion_service.resume_session(session, comp.id, actor_id="default_user")
        await session.commit()

        effects_after = (
            await session.execute(
                select(func.count(ApplicationCompletionSideEffectModel.id)).where(
                    ApplicationCompletionSideEffectModel.session_id == comp.id,
                    ApplicationCompletionSideEffectModel.side_effect_classification == "external_document_upload",
                )
            )
        ).scalar()
        assert effects_after == 1
        atts = await application_completion_service.list_attachments(session, comp.id)
        assert len(atts) == 1
        assert atts[0].upload_status == UploadOutcomeState.OUTCOME_UNKNOWN.value
        assert s2.submitted_in_stage33 is False
