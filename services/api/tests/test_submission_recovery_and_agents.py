"""Stage 34 Tests: Timeout Reconciliation, Crash/Lease Recovery, Safe Retry, Manual Submission & Supervisor Workflow."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.db.engine import async_session_factory
from app.db.models import (
    ApplicationSubmissionWorkerLeaseModel,
    AuthorizationGrantRecord,
)
from app.orchestration.contracts import PriorityLevel, WorkflowCreateRequest
from app.orchestration.supervisor import SupervisorAgent
from app.recruitment.applications.submission.contracts import (
    DispatchState,
    EvidenceVerificationState,
    ExecuteSubmissionRequest,
    ManualSubmissionRecordRequest,
    ReconciliationCheckRequest,
    ReconciliationResultState,
    SubmissionAuthorizationMode,
    SubmissionExecutionMethod,
    SubmissionIntentState,
    SubmissionOutcomeClassification,
)
from app.recruitment.applications.submission.errors import UnsafeRetrySubmissionError
from app.recruitment.applications.submission.service import application_submission_service
from tests._submission_fixtures import ControlledPortalServer, seed_ready_submission_pipeline


@pytest.mark.asyncio
async def test_timeout_after_dispatch_blocks_retry_then_reconciles_without_duplicate_submit():
    """Required Test 136: Timeout after dispatch -> OutcomeUnknown -> blind retry blocked -> dashboard reconciliation confirms."""
    with ControlledPortalServer(mode="confirmed") as portal:
        async with async_session_factory() as session:
            seeded = await seed_ready_submission_pipeline(
                session,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            si = seeded["sub_intent"]

            att = await application_submission_service.execute_submission(
                session,
                si.id,
                ExecuteSubmissionRequest(
                    grant_refs=[seeded["grant"].id],
                    simulate_timeout_after_dispatch=True,
                ),
            )
            assert att.outcome_classification == SubmissionOutcomeClassification.OUTCOME_UNKNOWN
            assert att.dispatch_state == DispatchState.DISPATCHED_AWAITING_OUTCOME
            assert len(portal.post_requests) == 1

            # Blind retry MUST raise UnsafeRetrySubmissionError without hitting portal!
            with pytest.raises(UnsafeRetrySubmissionError):
                await application_submission_service.execute_submission(
                    session, si.id, ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id])
                )
            assert len(portal.post_requests) == 1

            # Run authorized portal dashboard reconciliation -> Confirms prior receipt without re-submitting!
            cases = await application_submission_service.list_reconciliation_cases(session, only_unresolved=True)
            case = next(c for c in cases if c.submission_intent_id == si.id)
            reconciled = await application_submission_service.run_reconciliation(
                session,
                case.id,
                ReconciliationCheckRequest(
                    portal_dashboard_html="<html><body><p>Application Submitted — Under Review (Confirmation #RECON-5511)</p></body></html>"
                ),
            )
            assert reconciled.result_state == ReconciliationResultState.CONFIRMED_PREVIOUSLY_SUBMITTED
            assert len(portal.post_requests) == 1  # Still ZERO duplicate requests!

            receipt = await application_submission_service.get_receipt_by_intent(session, si.id)
            assert receipt is not None
            assert receipt.confirmation_id == "RECON-5511"
            assert receipt.verification_state == EvidenceVerificationState.EXTERNALLY_VERIFIED


@pytest.mark.asyncio
async def test_timeout_before_dispatch_permits_clean_safe_retry():
    """Required Test 137: Timeout before external dispatch -> DefinitivelyNotSubmitted -> retry creates child attempt cleanly."""
    with ControlledPortalServer(mode="confirmed") as portal:
        async with async_session_factory() as session:
            seeded = await seed_ready_submission_pipeline(
                session,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            si = seeded["sub_intent"]

            att1 = await application_submission_service.execute_submission(
                session,
                si.id,
                ExecuteSubmissionRequest(
                    grant_refs=[seeded["grant"].id],
                    simulate_timeout_before_dispatch=True,
                ),
            )
            assert att1.outcome_classification == SubmissionOutcomeClassification.DEFINITIVELY_NOT_SUBMITTED
            assert att1.dispatch_state == DispatchState.NOT_DISPATCHED
            assert len(portal.post_requests) == 0

            # Safe retry permitted because nothing ever left the client!
            att2 = await application_submission_service.execute_submission(
                session, si.id, ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id])
            )
            assert att2.outcome_classification == SubmissionOutcomeClassification.CONFIRMED_SUBMITTED
            assert att2.retry_parent_attempt_id == att1.id
            assert att2.attempt_number == 2
            assert len(portal.post_requests) == 1


@pytest.mark.asyncio
async def test_crash_after_click_and_expired_lease_recovery():
    """Required Test 138: Crash after Submit click -> write-ahead durability, lease recovery, OutcomeUnknown, no silent retry."""
    with ControlledPortalServer(mode="confirmed") as portal:
        async with async_session_factory() as session:
            seeded = await seed_ready_submission_pipeline(
                session,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            si = seeded["sub_intent"]

            att_crash = await application_submission_service.execute_submission(
                session,
                si.id,
                ExecuteSubmissionRequest(
                    grant_refs=[seeded["grant"].id],
                    simulate_crash_after_click=True,
                ),
            )
            assert att_crash.outcome_classification == SubmissionOutcomeClassification.OUTCOME_UNKNOWN

            with pytest.raises(UnsafeRetrySubmissionError):
                await application_submission_service.execute_submission(
                    session, si.id, ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id])
                )

            # Simulate explicit API-payload reconciliation discovering app was NOT submitted -> then retry is safe!
            cases = await application_submission_service.list_reconciliation_cases(session)
            case = next(c for c in cases if c.attempt_id == att_crash.id)
            rec_not_sub = await application_submission_service.run_reconciliation(
                session,
                case.id,
                ReconciliationCheckRequest(provider_status_payload={"status": "not_submitted"}),
            )
            assert rec_not_sub.result_state == ReconciliationResultState.CONFIRMED_NOT_SUBMITTED

            # Also verify dangling expired lease recovery utility
            s_lease = await seed_ready_submission_pipeline(
                session,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            session.add(
                ApplicationSubmissionWorkerLeaseModel(
                    submission_intent_id=s_lease["sub_intent"].id,
                    owner_agent_id="dead_worker",
                    is_active=True,
                    expires_at=datetime.now(UTC) - timedelta(minutes=5),
                )
            )
            await session.commit()
            await application_submission_service.recover_stale_attempts(session)


@pytest.mark.asyncio
async def test_manual_user_submission_and_cancel_before_dispatch():
    """Required Test 141 + Safe Cancel: Manual completion labeled UserReported; pause/cancel work strictly pre-dispatch."""
    async with async_session_factory() as session:
        seeded = await seed_ready_submission_pipeline(
            session, auth_mode=SubmissionAuthorizationMode.MANUAL_APPROVAL
        )
        si = seeded["sub_intent"]

        paused = await application_submission_service.pause_before_submission(session, si.id)
        assert paused.submission_state == SubmissionIntentState.SUSPENDED.value

        # Manual user completion during takeover -> UserReported, NOT ExternallyVerified!
        att = await application_submission_service.record_manual_submission(
            session,
            si.id,
            ManualSubmissionRecordRequest(
                confirmation_text="Submitted manually on employer career site",
                confirmation_id="USER-REF-2026",
            ),
        )
        assert att.outcome_classification == SubmissionOutcomeClassification.CONFIRMED_SUBMITTED

        receipt = await application_submission_service.get_receipt_by_intent(session, si.id)
        assert receipt is not None
        assert receipt.verification_state == EvidenceVerificationState.USER_REPORTED
        assert receipt.is_user_reported is True
        assert receipt.confirmation_id == "USER-REF-2026"

        # Cancel before external submission
        s_cancel = await seed_ready_submission_pipeline(
            session, auth_mode=SubmissionAuthorizationMode.MANUAL_APPROVAL
        )
        cancelled = await application_submission_service.cancel_before_submission(
            session, s_cancel["sub_intent"].id
        )
        assert cancelled.submission_state == SubmissionIntentState.CANCELLED_BEFORE_SUBMISSION.value


@pytest.mark.asyncio
async def test_supervisor_multi_agent_stage34_submission_workflow():
    """Required Test 142: SupervisorAgent orchestrates Stage 34 multi-agent workflow end-to-end with confirmed receipt."""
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
        wf = await supervisor.create_workflow(
            WorkflowCreateRequest(
                title="Controlled Final Job Application Submission",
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

        async with async_session_factory() as session:
            session.add(
                AuthorizationGrantRecord(
                    id=f"grant_wf34_{uuid4().hex[:8]}",
                    name="Supervisor Stage 34 Workflow Grant",
                    grant_type="workflow_scoped",
                    subject_type="agent",
                    subject_id="*",
                    workflow_id=wf.id,
                    allowed_capabilities_json=[
                        "application.submission.create_intent",
                        "application.submission.run_final_preflight",
                        "application.submission.execute_authorized",
                        "application.submission.generate_receipt",
                    ],
                    resource_scope_json={"workflow_id": wf.id},
                    risk_limit="high",
                    is_revoked=False,
                    created_by="default_user",
                )
            )
            await session.commit()

        completed = await supervisor.start_workflow(wf.id, background=False)
        assert completed.status.value == "completed"
        outputs = completed.context.get("step_outputs", {})
        assert outputs["step_final_preflight"]["outcome"] in ("passed", "passed_with_warnings")
        assert outputs["step_execute_submission"]["outcome_classification"] == "confirmed_submitted"
        assert outputs["step_verify_receipt"]["confirmation_id"] == "API-CONF-99201"
        assert len(portal.post_requests) == 1
