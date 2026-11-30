"""Stage 33 Tests: Crash Recovery, Live Policy Re-Check, Emergency Stop, Duplicate Leases & Multi-Agent Execution."""

import hashlib
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.db.engine import async_session_factory
from app.db.models import (
    ApplicationCompletionRecoveryEventModel,
    ApplicationCompletionSideEffectModel,
    AuthorizationGrantRecord,
    CanonicalEmployerModel,
    CanonicalJobModel,
)
from app.orchestration.contracts import PriorityLevel, WorkflowCreateRequest
from app.orchestration.supervisor import SupervisorAgent
from app.recruitment.applications.completion.contracts import (
    CompletionSessionCreateRequest,
    PreSubmissionReadinessState,
)
from app.recruitment.applications.completion.errors import (
    AuthorizationBlockedError,
    DuplicateActiveSessionError,
    EmergencyStopBlockedError,
)
from app.recruitment.applications.completion.service import application_completion_service
from app.recruitment.applications.completion.sessions.ownership import completion_ownership_manager
from app.recruitment.applications.form_intelligence.contracts import (
    FormInspectRequest,
    InspectionMode,
)
from app.recruitment.applications.form_intelligence.service import form_intelligence_service
from app.recruitment.applications.preparation.contracts import IntentCreateRequest
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.applications.preparation.intents.registry import intent_registry
from app.recruitment.policy.contracts import BlockedEmployerItem
from app.recruitment.policy.service import recruitment_policy_service
from app.security.authorization.emergency import get_emergency_stop_controller


@pytest.mark.asyncio
async def test_playwright_crash_recovery_without_duplicate_upload(tmp_path):
    """Required Test 152: Close crashed browser -> resume_session recovers from checkpoint without duplicate upload."""
    pdf_path = tmp_path / "crash_resume.pdf"
    pdf_bytes = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\n%%EOF\n"
    pdf_path.write_bytes(pdf_bytes)
    pdf_hash = hashlib.sha256(pdf_bytes).hexdigest()

    html = """
    <html><body>
      <form>
        <label for="email">Email *</label>
        <input id="email" name="email" type="email" required />
        <label for="resume_file">Resume *</label>
        <input id="resume_file" name="resume_file" type="file" accept=".pdf" required
               onchange="document.getElementById('up_ok').textContent = 'Uploaded ' + (this.files[0]?.name || '')" />
        <div id="up_ok"></div>
      </form>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_crash_33",
        "emails": ["crash@example.com"],
        "resumes": [
            {
                "artifact_id": "res_crash_01",
                "artifact_path": str(pdf_path),
                "filename": "crash_resume.pdf",
                "format": "pdf",
                "content_hash": pdf_hash,
                "approval_state": "approved",
            }
        ],
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_cr_{uuid4().hex[:8]}", display_title="Staff Eng", normalized_title="staff eng", status="active"
        )
        session.add(job)
        await session.flush()
        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_crash_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = f"grant_cr_{uuid4().hex[:8]}"
        session.add(
            AuthorizationGrantRecord(
                id=gid,
                name="Crash Recovery Grant",
                grant_type="workflow_scoped",
                subject_type="user",
                subject_id="*",
                workflow_id=intent.id,
                allowed_capabilities_json=["application.form.fill.*", "application.form.attach.*"],
                resource_scope_json={"intent_id": intent.id},
                risk_limit="high",
                is_revoked=False,
                created_by="test_user",
            )
        )
        await session.commit()

        insp = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/crash",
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
                target_url="https://fixture.local/crash",
                is_fixture_mode=True,
                html_fixture_content=html,
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        first = await application_completion_service.start_completion(session, comp.id, actor_id="default_user")
        await session.commit()
        old_browser_id = first.browser_session_id
        assert old_browser_id

        # Simulate browser crash by abruptly closing the Playwright browser session
        await application_completion_service.browser_service.close_session(session, old_browser_id)
        await application_completion_service.pause_session(session, comp.id, "Browser process crashed", actor_id="default_user")
        await session.commit()

        # Recover cleanly
        resumed = await application_completion_service.resume_session(session, comp.id, actor_id="default_user")
        await session.commit()

        assert resumed.browser_session_id is not None
        assert resumed.browser_session_id != old_browser_id
        assert resumed.submitted_in_stage33 is False

        # Verify external document upload side effect did NOT duplicate on recovery!
        upload_fx_cnt = (
            await session.execute(
                select(func.count(ApplicationCompletionSideEffectModel.id)).where(
                    ApplicationCompletionSideEffectModel.session_id == comp.id,
                    ApplicationCompletionSideEffectModel.side_effect_classification == "external_document_upload",
                )
            )
        ).scalar()
        assert upload_fx_cnt == 1

        rec_evs = (
            await session.execute(
                select(ApplicationCompletionRecoveryEventModel).where(
                    ApplicationCompletionRecoveryEventModel.session_id == comp.id
                )
            )
        ).scalars().all()
        assert len(rec_evs) == 1
        assert len(await application_completion_service.list_checkpoints(session, comp.id)) >= 3


@pytest.mark.asyncio
async def test_live_stage25_policy_change_and_emergency_stop_halt_immediately():
    """Required Tests 153 & 154: Mid-session employer blocklist & Stage 14 Emergency Stop fail-closed."""
    html = """
    <html><body><form>
      <label for="email">Email *</label>
      <input id="email" name="email" type="email" required />
    </form></body></html>
    """
    profile_override = {"profile_id": "prof_pol_33", "emails": ["pol@example.com"]}
    strat = recruitment_policy_service.get_active_strategy()
    assert strat is not None
    original_employers = strat.employers
    ctrl = get_emergency_stop_controller()

    try:
        async with async_session_factory() as session:
            # Canonical employer & job initially owned by an allowed employer "Acme Cloud"
            emp_id = f"emp_pol_{uuid4().hex[:8]}"
            session.add(
                CanonicalEmployerModel(
                    id=emp_id,
                    name="Acme Cloud",
                    legal_name="Acme Cloud Inc.",
                    primary_domain="acmecloud.example",
                )
            )
            await session.flush()
            job = CanonicalJobModel(
                id=f"job_pol_{uuid4().hex[:8]}",
                employer_id=emp_id,
                display_title="Platform Eng",
                normalized_title="platform eng",
                status="active",
            )
            session.add(job)
            await session.flush()

            intent, _ = await intent_registry.create_or_reuse_intent(
                session, "default_user", IntentCreateRequest(applicant_profile_id="prof_pol_33", canonical_job_id=job.id)
            )
            await dossier_builder.build_dossier(session, intent, actor="default_user")
            gid = f"grant_pol_{uuid4().hex[:8]}"
            session.add(
                AuthorizationGrantRecord(
                    id=gid,
                    name="Policy Test Grant",
                    grant_type="workflow_scoped",
                    subject_type="user",
                    subject_id="*",
                    workflow_id=intent.id,
                    allowed_capabilities_json=["application.form.fill.*"],
                    resource_scope_json={"intent_id": intent.id},
                    risk_limit="high",
                    is_revoked=False,
                    created_by="test_user",
                )
            )
            await session.commit()

            insp = await form_intelligence_service.inspect_application_form(
                session=session,
                intent_id=intent.id,
                actor_id="default_user",
                req=FormInspectRequest(
                    target_url="https://fixture.local/pol",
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
                    target_url="https://fixture.local/pol",
                    is_fixture_mode=True,
                    html_fixture_content=html,
                    grant_refs=[gid],
                    override_applicant_profile=profile_override,
                ),
                actor_id="default_user",
            )
            await session.commit()

            # Test 153: Add "Acme Cloud" to Stage 25 blocked employers dynamically mid-session
            updated_emp = original_employers.model_copy(deep=True)
            updated_emp.blocked_employers.append(
                BlockedEmployerItem(
                    id="blk_acme_test",
                    employer_name="Acme Cloud",
                    domain="acmecloud.example",
                    reason="Mid-session user policy block test",
                )
            )
            strat.employers = updated_emp

            with pytest.raises(AuthorizationBlockedError) as pol_exc:
                await application_completion_service.start_completion(session, comp.id, actor_id="default_user")
            await session.commit()
            assert "policy" in str(pol_exc.value).lower()

            # Test 154: Activate Stage 14 Emergency Stop -> create_session and start_completion both fail-closed!
            await ctrl.activate_emergency_stop(activated_by="test_user", reason="Unit test emergency halt")
            with pytest.raises(EmergencyStopBlockedError):
                await application_completion_service.start_completion(session, comp.id, actor_id="default_user")
            with pytest.raises(EmergencyStopBlockedError):
                await application_completion_service.create_session(
                    session,
                    CompletionSessionCreateRequest(
                        intent_id=intent.id,
                        form_snapshot_id=insp.active_snapshot_id,
                        target_url="https://fixture.local/pol",
                        is_fixture_mode=True,
                    ),
                    actor_id="default_user",
                )
    finally:
        # Always restore clean Stage 25 strategy and clear Emergency Stop!
        strat.employers = original_employers
        await ctrl.clear_emergency_stop(cleared_by="test_user")


@pytest.mark.asyncio
async def test_duplicate_lease_lock_and_supervisor_multi_agent_completion():
    """Required Test 155: Duplicate worker lease lock blocks conflict; SupervisorAgent runs Stage 33 workflow without submit."""
    html = """
    <html><body>
      <form id="ag-complete">
        <label for="email">Email *</label>
        <input id="email" name="email" type="email" required />
        <label for="city">City</label>
        <input id="city" name="city" type="text" />
        <button id="submit_btn" type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_sup_33",
        "emails": ["sup@example.com"],
        "location": {"city": "Austin"},
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_sup_{uuid4().hex[:8]}", display_title="Principal Eng", normalized_title="principal eng", status="active"
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_sup_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid_intent = f"grant_sup_i_{uuid4().hex[:8]}"
        session.add(
            AuthorizationGrantRecord(
                id=gid_intent,
                name="Intent Fill Grant",
                grant_type="workflow_scoped",
                subject_type="user",
                subject_id="*",
                workflow_id=intent.id,
                allowed_capabilities_json=["application.form.fill.*"],
                resource_scope_json={"intent_id": intent.id},
                risk_limit="high",
                is_revoked=False,
                created_by="test_user",
            )
        )
        await session.commit()

        await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/sup33",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        # Verify duplicate active worker lease lock on the same intent
        await completion_ownership_manager.acquire_lease(
            session, intent_id=intent.id, session_id="sess_lock_a", owner_agent_id="agent_a"
        )
        with pytest.raises(DuplicateActiveSessionError):
            await completion_ownership_manager.acquire_lease(
                session, intent_id=intent.id, session_id="sess_lock_b", owner_agent_id="agent_b"
            )
        await completion_ownership_manager.release_lease(session, intent.id, "sess_lock_a")
        await session.commit()
        intent_id = intent.id

    supervisor = SupervisorAgent()
    wf = await supervisor.create_workflow(
        WorkflowCreateRequest(
            title="Complete Application Form Without Submitting",
            goal="Complete application form and generate pre-submission handoff report without submitting",
            priority=PriorityLevel.HIGH,
            constraints={
                "intent_id": intent_id,
                "target_url": "https://fixture.local/sup33",
                "is_fixture_mode": True,
                "html_fixture_content": html,
                "grant_refs": [gid_intent],
                "override_applicant_profile": profile_override,
            },
        )
    )

    # Grant Supervisor workflow execution permission for Stage 33 high-risk start capability
    async with async_session_factory() as session:
        session.add(
            AuthorizationGrantRecord(
                id=f"grant_wf_{uuid4().hex[:8]}",
                name="Supervisor Workflow Stage 33 Grant",
                grant_type="workflow_scoped",
                subject_type="agent",
                subject_id="*",
                workflow_id=wf.id,
                allowed_capabilities_json=["application.completion.*"],
                resource_scope_json={"workflow_id": wf.id},
                risk_limit="high",
                is_revoked=False,
                created_by="test_user",
            )
        )
        await session.commit()

    completed = await supervisor.start_workflow(wf.id, background=False)
    assert completed.status.value == "completed"
    step_outputs = completed.context.get("step_outputs", {})
    assert step_outputs["step_validate_completion_inputs"]["valid"] is True
    assert step_outputs["step_execute_completion"]["submitted_in_stage33"] is False
    rep = step_outputs["step_pre_submission_report"]
    assert rep["stage34_handoff_contract"]["submitted_in_stage33"] is False
    assert rep["stage34_handoff_contract"]["submission_confirmed"] is False
    assert rep["readiness_state"] == PreSubmissionReadinessState.READY_FOR_STAGE34_REVIEW.value
