"""Stage 34 Tests: Authorization Modes, Standing Grants, Legal Gates, Work Auth, Emergency Stop & Cross-Profile Isolation."""

from uuid import uuid4

import pytest

from app.db.engine import async_session_factory
from app.recruitment.applications.submission.contracts import (
    ApprovalDecisionRequest,
    ExecuteSubmissionRequest,
    PreflightOutcome,
    RequestApprovalPayload,
    SubmissionAuthorizationMode,
    SubmissionPreflightRequest,
)
from app.recruitment.applications.submission.errors import (
    EmergencyStopSubmissionError,
    PreflightFailedError,
    SubmissionAuthorizationError,
    SubmissionOwnershipError,
)
from app.recruitment.applications.submission.service import application_submission_service
from app.security.authorization.emergency import get_emergency_stop_controller
from tests._submission_fixtures import ControlledPortalServer, seed_ready_submission_pipeline


@pytest.mark.asyncio
async def test_missing_authorization_and_preparation_only_block_submission():
    """Required Test 121: Preparation-only mode and unapproved Manual Approval mode block execution."""
    async with async_session_factory() as session:
        seeded = await seed_ready_submission_pipeline(
            session,
            auth_mode=SubmissionAuthorizationMode.PREPARATION_ONLY,
            with_standing_grant=False,
        )
        si = seeded["sub_intent"]

        rep = await application_submission_service.run_preflight(
            session, si.id, SubmissionPreflightRequest(revalidate_live_dom=False)
        )
        assert rep.outcome in (PreflightOutcome.BLOCKED_BY_POLICY, PreflightOutcome.NEEDS_AUTHORIZATION)

        with pytest.raises(SubmissionAuthorizationError):
            await application_submission_service.execute_submission(
                session,
                si.id,
                ExecuteSubmissionRequest(override_html_fixture="<html><form><button type='submit'>Submit</button></form></html>"),
            )


@pytest.mark.asyncio
async def test_manual_approval_requires_explicit_approval_then_succeeds():
    """Manual Approval mode blocks without explicit per-app decision, then executes after approval."""
    with ControlledPortalServer(mode="confirmed") as portal:
        async with async_session_factory() as session:
            seeded = await seed_ready_submission_pipeline(
                session,
                auth_mode=SubmissionAuthorizationMode.MANUAL_APPROVAL,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                with_standing_grant=True,  # even with standing grant, manual_approval requires per-app approval!
            )
            si = seeded["sub_intent"]

            # Without per-app approval -> blocked
            with pytest.raises(SubmissionAuthorizationError):
                await application_submission_service.execute_submission(
                    session,
                    si.id,
                    ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id]),
                )

            # Request & approve explicit per-application approval
            lnk = await application_submission_service.request_approval(
                session, si.id, RequestApprovalPayload(scope_notes="Approve Horizon Robotics")
            )
            await application_submission_service.decide_approval(
                session, lnk.id, ApprovalDecisionRequest(decision="approved", notes="Verified")
            )

            att = await application_submission_service.execute_submission(
                session,
                si.id,
                ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id]),
            )
            assert att.outcome_classification == "confirmed_submitted"
            assert len(portal.post_requests) == 1


@pytest.mark.asyncio
async def test_bounded_autonomous_standing_grant_executes_without_manual_prompt():
    """Required Test 122: Bounded Autonomous standing grant matching employer, origin & profile submits directly."""
    with ControlledPortalServer(mode="confirmed") as portal:
        async with async_session_factory() as session:
            seeded = await seed_ready_submission_pipeline(
                session,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                with_standing_grant=True,
            )
            si = seeded["sub_intent"]
            att = await application_submission_service.execute_submission(
                session,
                si.id,
                ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id]),
            )
            assert att.outcome_classification == "confirmed_submitted"
            assert att.confirmation_id_observed == "CONF-APP-77412"
            assert len(portal.post_requests) == 1


@pytest.mark.asyncio
async def test_legal_attestation_gate_not_bypassed_by_generic_submit_grant():
    """Required Test 123: Generic apply/submit grant NEVER auto-approves unapproved legal declaration."""
    async with async_session_factory() as session:
        seeded = await seed_ready_submission_pipeline(
            session,
            auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
            with_standing_grant=True,
            grant_capabilities=["application.submission.execute_authorized"],
            with_legal_attestation=True,
            legal_approved=False,
        )
        si = seeded["sub_intent"]
        rep = await application_submission_service.run_preflight(
            session,
            si.id,
            SubmissionPreflightRequest(grant_refs=[seeded["grant"].id], revalidate_live_dom=False),
        )
        assert rep.outcome == PreflightOutcome.NEEDS_SENSITIVE_APPROVAL
        legal_chk = next(c for c in rep.checks if c.check_key == "legal_declarations")
        assert legal_chk.passed is False

        with pytest.raises(SubmissionAuthorizationError):
            await application_submission_service.execute_submission(
                session,
                si.id,
                ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id]),
            )


@pytest.mark.asyncio
async def test_unknown_work_auth_and_blocklisted_employer_blocked():
    """Required Test 124 & Policy Blocklist: Unknown screening info and blocklisted employer fail preflight cleanly."""
    async with async_session_factory() as session:
        seeded_missing = await seed_ready_submission_pipeline(
            session,
            auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
            with_standing_grant=True,
            pending_review_type="missing_fact_or_review",
        )
        rep1 = await application_submission_service.run_preflight(
            session,
            seeded_missing["sub_intent"].id,
            SubmissionPreflightRequest(grant_refs=[seeded_missing["grant"].id], revalidate_live_dom=False),
        )
        assert rep1.outcome == PreflightOutcome.NEEDS_APPLICANT_REVIEW
        with pytest.raises(PreflightFailedError):
            await application_submission_service.execute_submission(
                session,
                seeded_missing["sub_intent"].id,
                ExecuteSubmissionRequest(grant_refs=[seeded_missing["grant"].id]),
            )

        seeded_blocked = await seed_ready_submission_pipeline(
            session,
            company_name=f"BlockedCorp_{uuid4().hex[:6]}",
            employer_blocklisted=True,
            auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
            with_standing_grant=True,
        )
        rep2 = await application_submission_service.run_preflight(
            session,
            seeded_blocked["sub_intent"].id,
            SubmissionPreflightRequest(grant_refs=[seeded_blocked["grant"].id], revalidate_live_dom=False),
        )
        assert rep2.outcome == PreflightOutcome.BLOCKED_BY_POLICY
        with pytest.raises(SubmissionAuthorizationError):
            await application_submission_service.execute_submission(
                session,
                seeded_blocked["sub_intent"].id,
                ExecuteSubmissionRequest(grant_refs=[seeded_blocked["grant"].id]),
            )


@pytest.mark.asyncio
async def test_revoked_grant_emergency_stop_and_cross_profile_isolation():
    """Required Tests 139 & 140: Revoked grant, Emergency Stop, and wrong profile/actor isolation block immediately."""
    es = get_emergency_stop_controller()
    async with async_session_factory() as session:
        # 1. Cross-profile grant mismatch + wrong actor ownership
        seeded = await seed_ready_submission_pipeline(
            session,
            owner_id="user_alpha",
            applicant_profile_id=f"prof_alpha_{uuid4().hex[:6]}",
            auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
            with_standing_grant=True,
            grant_scope_override={"applicant_profile_id": "prof_beta_other"},
        )
        si = seeded["sub_intent"]

        with pytest.raises(SubmissionOwnershipError):
            await application_submission_service.execute_submission(
                session, si.id, ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id]), actor_id="user_attacker"
            )

        with pytest.raises(SubmissionAuthorizationError):
            await application_submission_service.execute_submission(
                session, si.id, ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id]), actor_id="user_alpha"
            )

        # 2. Revoked grant mid-workflow
        seeded2 = await seed_ready_submission_pipeline(
            session,
            auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
            with_standing_grant=True,
        )
        seeded2["grant"].is_revoked = True
        await session.commit()
        with pytest.raises(SubmissionAuthorizationError):
            await application_submission_service.execute_submission(
                session, seeded2["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[seeded2["grant"].id])
            )

        # 3. Stage 14 Emergency Stop blocks preflight and submission immediately
        seeded3 = await seed_ready_submission_pipeline(
            session,
            auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
            with_standing_grant=True,
        )
        try:
            await es.activate_emergency_stop(activated_by="security_test", reason="Halt all autonomous submissions")
            rep_es = await application_submission_service.run_preflight(
                session,
                seeded3["sub_intent"].id,
                SubmissionPreflightRequest(grant_refs=[seeded3["grant"].id], revalidate_live_dom=False),
            )
            assert rep_es.outcome == PreflightOutcome.BLOCKED_BY_POLICY
            with pytest.raises(EmergencyStopSubmissionError):
                await application_submission_service.execute_submission(
                    session,
                    seeded3["sub_intent"].id,
                    ExecuteSubmissionRequest(grant_refs=[seeded3["grant"].id]),
                )
        finally:
            await es.clear_emergency_stop(cleared_by="security_test")
