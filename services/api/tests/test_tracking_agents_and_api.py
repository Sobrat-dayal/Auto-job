"""End-to-End API, Multi-Agent Supervisor Workflow & Crash Recovery Tests for Stage 35."""

from __future__ import annotations

from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.db.engine import async_session_factory
from app.db.models import TrackingWorkerCheckpointModel
from app.main import create_app
from app.orchestration.contracts import PriorityLevel, WorkflowCreateRequest
from app.orchestration.supervisor import SupervisorAgent
from app.recruitment.applications.submission.contracts import (
    SubmissionAuthorizationMode,
    SubmissionExecutionMethod,
)
from app.recruitment.applications.tracking.contracts import (
    AssessmentCreateRequest,
    InterviewRoundCreateRequest,
    OfferCreateRequest,
    OfferDecisionRequest,
)
from app.recruitment.applications.tracking.errors import TrackingOwnershipError
from app.recruitment.applications.tracking.service import application_tracking_service
from tests._submission_fixtures import ControlledPortalServer, seed_ready_submission_pipeline


@pytest.mark.asyncio
async def test_api_application_tracking_lifecycle_and_ownership_guard():
    uid = uuid4().hex[:8]
    profile_id = "autonom-desktop-local"
    app = create_app()
    headers = {"Authorization": f"Bearer {settings.api_key}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Create manual record via REST API
        create_res = await client.post(
            "/api/v1/application-tracking/records",
            headers=headers,
            json={
                "applicant_profile_id": profile_id,
                "employer_name": f"API Test Robotics {uid}",
                "job_title": "Principal Autonomy Engineer",
                "source_platform": "company_careers",
            },
        )
        assert create_res.status_code == 200
        rec = create_res.json()
        rec_id = rec["id"]

        # 2. List & get detail
        list_res = await client.get(
            f"/api/v1/application-tracking/records?search={uid}", headers=headers
        )
        assert list_res.status_code == 200
        assert any(it["id"] == rec_id for it in list_res.json()["items"])

        # 3. Record response, interview, note, and tag
        r_resp = await client.post(
            f"/api/v1/application-tracking/records/{rec_id}/responses",
            headers=headers,
            json={"response_type": "recruiter_outreach", "summary": "Recruiter wants intro call"},
        )
        assert r_resp.status_code == 200

        r_iv = await client.post(
            f"/api/v1/application-tracking/records/{rec_id}/interviews",
            headers=headers,
            json={"round_number": 1, "round_type": "technical", "title": "System Architecture"},
        )
        assert r_iv.status_code == 200

        r_note = await client.post(
            f"/api/v1/application-tracking/records/{rec_id}/notes",
            headers=headers,
            json={"content": "Review latency tradeoffs before architecture panel"},
        )
        assert r_note.status_code == 200

        # 4. Analytics & Export & Settings
        ov_res = await client.get(
            f"/api/v1/application-tracking/overview?applicant_profile_id={profile_id}", headers=headers
        )
        assert ov_res.status_code == 200
        assert ov_res.json()["interviews_count"] >= 1

        exp_res = await client.get(
            "/api/v1/application-tracking/analytics/export?format=json", headers=headers
        )
        assert exp_res.status_code == 200
        assert exp_res.json()["format"] == "json"

        diag_res = await client.get("/api/v1/application-tracking/diagnostics", headers=headers)
        assert diag_res.status_code == 200
        assert diag_res.json()["status"] == "operational"

        # 5. Cross-profile ownership denial check
        other_res = await client.get(
            f"/api/v1/application-tracking/records/{rec_id}?applicant_profile_id=other_user_{uid}",
            headers=headers,
        )
        assert other_res.status_code == 403

    with pytest.raises(TrackingOwnershipError):
        await application_tracking_service.get_record_detail(
            rec_id, applicant_profile_id=f"other_user_{uid}"
        )


@pytest.mark.asyncio
async def test_multi_agent_supervisor_tracking_workflow_and_phase7_end_to_end():
    uid = uuid4().hex[:8]
    async with async_session_factory() as session:
        session.add(
            TrackingWorkerCheckpointModel(
                id=f"cp_stuck_{uid}",
                worker_name=f"stuck_worker_{uid}",
                status="running",
                processed_count=4,
            )
        )
        await session.commit()

    # 1. Crash Recovery converts stuck 'running' checkpoint safely to 'recovered_idle'
    rec_res = await application_tracking_service.recover_startup()
    assert rec_res["checkpoints_recovered"] >= 1

    # 2. Seed Stage 31->33->34 end-to-end submission with real localhost HTTP portal
    with ControlledPortalServer(mode="confirmed") as portal:
        async with async_session_factory() as session:
            seeded = await seed_ready_submission_pipeline(
                session,
                destination_url=portal.apply_url,
                is_fixture_mode=True,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
                create_submission_intent=False,
            )

        supervisor = SupervisorAgent()
        sub_wf = await supervisor.create_workflow(
            WorkflowCreateRequest(
                title="Phase 7 Submission",
                goal="Submit job application with final preflight and receipt verification",
                priority=PriorityLevel.HIGH,
                constraints={
                    "application_intent_id": seeded["app_intent"].id,
                    "completion_session_id": seeded["comp_session"].id,
                    "authorization_mode": SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS.value,
                    "target_url": portal.apply_url,
                    "is_fixture_mode": True,
                    "grant_refs": [seeded["grant"].id],
                    "preferred_method": SubmissionExecutionMethod.OFFICIAL_PROVIDER_API.value,
                    "provider_api_endpoint": portal.api_submit_url,
                    "revalidate_live_dom": False,
                    "check_job_status": True,
                },
            )
        )
        from app.db.models import AuthorizationGrantRecord

        async with async_session_factory() as session:
            session.add(
                AuthorizationGrantRecord(
                    id=f"grant_p7_{uid}",
                    name="Phase 7 Workflow Grant",
                    grant_type="workflow_scoped",
                    subject_type="agent",
                    subject_id="*",
                    workflow_id=sub_wf.id,
                    allowed_capabilities_json=[
                        "application.submission.create_intent",
                        "application.submission.run_final_preflight",
                        "application.submission.execute_authorized",
                        "application.submission.generate_receipt",
                    ],
                    resource_scope_json={"workflow_id": sub_wf.id},
                    risk_limit="high",
                    is_revoked=False,
                    created_by="default_user",
                )
            )
            await session.commit()

        sub_done = await supervisor.start_workflow(sub_wf.id, background=False)
        assert sub_done.status.value == "completed"
        sub_intent_id = sub_done.context["step_outputs"]["step_create_submission_intent"]["id"]

    # 3. Execute Stage 35 Multi-Agent Tracking & Analytics Workflow via SupervisorAgent
    track_wf = await supervisor.create_workflow(
        WorkflowCreateRequest(
            title="Stage 35 Tracking & Analytics",
            goal="Track applications and compute pipeline analytics",
            priority=PriorityLevel.NORMAL,
            constraints={
                "applicant_profile_id": seeded["app_intent"].applicant_profile_id,
                "dry_run": True,
            },
        )
    )
    track_done = await supervisor.start_workflow(track_wf.id, background=False)
    assert track_done.status.value == "completed"
    assert len(track_done.steps) == 4

    # Verify Stage 34 confirmed submission landed in Stage 35 cleanly
    tr = await application_tracking_service.ingest_stage34_submission(sub_intent_id)
    assert tr.submission_intent_id == sub_intent_id
    assert tr.operational_state == "submitted_confirmed"

    # Complete lifecycle on that real Stage 34->35 tracked record (assessment -> interview -> offer -> accept)
    await application_tracking_service.record_assessment(
        tr.id, AssessmentCreateRequest(title="Phase 7 Architecture Exercise")
    )
    await application_tracking_service.record_interview(
        tr.id, InterviewRoundCreateRequest(round_number=1, round_type="technical", title="Staff Panel")
    )
    off = await application_tracking_service.record_offer(
        tr.id, OfferCreateRequest(base_salary=210000, currency="USD")
    )
    await application_tracking_service.apply_offer_decision(
        tr.id, off["id"], OfferDecisionRequest(decision="accepted")
    )
    detail = await application_tracking_service.get_record_detail(tr.id)
    assert detail.record.application_outcome == "offer_accepted"
    assert len(detail.submission_links) >= 1
