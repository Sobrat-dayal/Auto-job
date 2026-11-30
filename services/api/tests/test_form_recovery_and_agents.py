"""Stage 32 Tests: Multi-Agent Workflow Coordination, Browser Crash Checkpoints & Safe Cancellation."""

from uuid import uuid4
import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.orchestration.contracts import PriorityLevel, WorkflowCreateRequest
from app.orchestration.supervisor import SupervisorAgent
from app.recruitment.applications.form_intelligence.contracts import (
    FormInspectRequest,
    InspectionMode,
    InspectionStatus,
)
from app.recruitment.applications.form_intelligence.recovery.checkpoints import (
    form_recovery_manager,
)
from app.recruitment.applications.form_intelligence.service import form_intelligence_service
from app.recruitment.applications.preparation.contracts import IntentCreateRequest
from app.recruitment.applications.preparation.intents.registry import intent_registry


@pytest.mark.asyncio
async def test_multi_agent_supervisor_form_inspection_workflow():
    """Required Test 152: Multi-Agent Supervisor -> ApplicationAgent -> Verification."""
    html = """
    <html><body>
      <form id="agent-form">
        <label for="email">Email *</label>
        <input id="email" name="email" type="email" required />
        <label for="city">City</label>
        <input id="city" name="city" type="text" />
        <button type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(id=f"job_ag_{uuid4().hex[:8]}", display_title="Agentic Eng", normalized_title="agentic eng", status="active")
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_1", canonical_job_id=job.id)
        )
        await session.commit()
        intent_id = intent.id

    supervisor = SupervisorAgent()
    wf = await supervisor.create_workflow(
        WorkflowCreateRequest(
            title="Inspect Approved Application Form",
            goal="Inspect the authorized application form for this prepared job and map approved applicant data",
            priority=PriorityLevel.HIGH,
            constraints={
                "intent_id": intent_id,
                "target_url": "https://fixture.local/agent-apply",
                "inspection_mode": "fixture_test",
                "html_fixture_content": html,
            },
        )
    )
    completed = await supervisor.start_workflow(wf.id, background=False)
    assert completed.status.value == "completed"
    # Verify final step evaluated readiness with submission_confirmed=False
    step_outputs = completed.context.get("step_outputs", {})
    assert "step_inspect_portal" in step_outputs
    assert step_outputs["step_inspect_portal"]["submission_confirmed"] is False
    assert step_outputs["step_verify_mappings"]["never_filled_verified"] is True
    assert step_outputs["step_evaluate_readiness"]["submission_confirmed"] is False


@pytest.mark.asyncio
async def test_checkpoint_crash_recovery_and_cancellation():
    """Required Test 153 & Inspection Cancellation."""
    html = """
    <html><body>
      <form><label for="email">Email</label><input id="email" type="email" required /></form>
    </body></html>
    """
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_rec_{uuid4().hex[:8]}", display_title="SRE", normalized_title="sre", status="active"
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
                target_url="https://fixture.local/rec",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
        )
        chks = await form_recovery_manager.get_checkpoints(session, summary.id)
        assert len(chks) >= 6
        assert chks[0].milestone_name == "portal_validated"
        assert chks[-1].milestone_name == "readiness_evaluated"

        # Crash recovery plan demands live browser revalidation and forbids replaying side effects
        rec_plan = await form_intelligence_service.resume_inspection(session, summary.id)
        assert rec_plan["requires_browser_revalidation"] is True
        assert rec_plan["replay_side_effects_blocked"] is True
        assert rec_plan["checkpoints_found"] >= 6

        # Cancellation preserves existing snapshot
        cancelled = await form_intelligence_service.cancel_inspection(session, summary.id, reason="Test abort")
        assert cancelled.status == InspectionStatus.CANCELLED
        assert cancelled.is_cancelled is True
        assert cancelled.active_snapshot_id == summary.active_snapshot_id
