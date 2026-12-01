"""Stage 34 Tests: Duplicate Prevention, Concurrent Atomic Locking, Clustered Jobs & Budgets."""

import asyncio
from uuid import uuid4

import pytest

from app.db.engine import async_session_factory
from app.db.models import CanonicalJobRelationshipModel
from app.recruitment.applications.submission.budgets.controller import (
    submission_budget_controller,
)
from app.recruitment.applications.submission.contracts import (
    ExecuteSubmissionRequest,
    PreflightOutcome,
    SubmissionAuthorizationMode,
    SubmissionPreflightRequest,
)
from app.recruitment.applications.submission.errors import (
    BudgetExhaustedError,
    DuplicateSubmissionError,
    ReservationConflictError,
)
from app.recruitment.applications.submission.service import application_submission_service
from tests._submission_fixtures import ControlledPortalServer, seed_ready_submission_pipeline


@pytest.mark.asyncio
async def test_duplicate_prevention_same_job_across_strategies_and_clustered_duplicates():
    """Required Tests 129 & 131: Same canonical job under another strategy AND clustered duplicate jobs block submission."""
    with ControlledPortalServer(mode="confirmed") as portal:
        prof = f"prof_dup_{uuid4().hex[:8]}"
        shared_job_id = f"job_dup_master_{uuid4().hex[:8]}"
        clustered_job_id = f"job_dup_mirror_{uuid4().hex[:8]}"

        async with async_session_factory() as session:
            # First confirmed submission on shared_job_id
            s1 = await seed_ready_submission_pipeline(
                session,
                applicant_profile_id=prof,
                canonical_job_id=shared_job_id,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
                strategy_id=f"strat_a_{uuid4().hex[:6]}",
            )
            att1 = await application_submission_service.execute_submission(
                session, s1["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[s1["grant"].id])
            )
            assert att1.outcome_classification == "confirmed_submitted"
            assert len(portal.post_requests) == 1

            # Same profile + same job under DIFFERENT career strategy -> BLOCKED_AS_DUPLICATE!
            s2 = await seed_ready_submission_pipeline(
                session,
                applicant_profile_id=prof,
                canonical_job_id=shared_job_id,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
                strategy_id=f"strat_b_{uuid4().hex[:6]}",
            )
            rep2 = await application_submission_service.run_preflight(
                session,
                s2["sub_intent"].id,
                SubmissionPreflightRequest(grant_refs=[s2["grant"].id], revalidate_live_dom=False),
            )
            assert rep2.outcome == PreflightOutcome.BLOCKED_AS_DUPLICATE
            with pytest.raises(DuplicateSubmissionError):
                await application_submission_service.execute_submission(
                    session, s2["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[s2["grant"].id])
                )
            assert len(portal.post_requests) == 1  # ZERO extra submits!

            # Clustered duplicate posting (CanonicalJobRelationshipModel equivalent_to) -> BLOCKED!
            s3 = await seed_ready_submission_pipeline(
                session,
                applicant_profile_id=prof,
                canonical_job_id=clustered_job_id,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            session.add(
                CanonicalJobRelationshipModel(
                    canonical_job_id=clustered_job_id,
                    related_job_id=shared_job_id,
                    relationship_type="duplicate_of",
                    confidence=0.96,
                )
            )
            await session.commit()

            rep3 = await application_submission_service.run_preflight(
                session,
                s3["sub_intent"].id,
                SubmissionPreflightRequest(grant_refs=[s3["grant"].id], revalidate_live_dom=False),
            )
            assert rep3.outcome == PreflightOutcome.BLOCKED_AS_DUPLICATE
            with pytest.raises(DuplicateSubmissionError):
                await application_submission_service.execute_submission(
                    session, s3["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[s3["grant"].id])
                )
            assert len(portal.post_requests) == 1


@pytest.mark.asyncio
async def test_concurrent_multi_agent_atomic_reservation_prevents_double_submission():
    """Required Test 130: Two concurrent workers racing on the exact same submission send at most ONE HTTP submit."""
    with ControlledPortalServer(mode="confirmed") as portal:
        async with async_session_factory() as seed_sess:
            seeded = await seed_ready_submission_pipeline(
                seed_sess,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            # Pre-run preflight so both workers race straight for the reservation/dispatch lock
            await application_submission_service.run_preflight(
                seed_sess,
                seeded["sub_intent"].id,
                SubmissionPreflightRequest(grant_refs=[seeded["grant"].id], revalidate_live_dom=False),
            )

        async def _worker(worker_name: str):
            async with async_session_factory() as wsess:
                return await application_submission_service.execute_submission(
                    wsess,
                    seeded["sub_intent"].id,
                    ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id]),
                    worker_id=worker_name,
                )

        results = await asyncio.gather(_worker("agent_worker_1"), _worker("agent_worker_2"), return_exceptions=True)
        successes = [r for r in results if not isinstance(r, BaseException)]
        failures = [r for r in results if isinstance(r, BaseException)]

        assert len(successes) == 1
        assert len(failures) == 1
        assert isinstance(failures[0], (ReservationConflictError, DuplicateSubmissionError))
        assert len(portal.post_requests) == 1


@pytest.mark.asyncio
async def test_budget_limits_and_outcome_unknown_holding_capacity():
    """Required Test 134: Per-employer & daily budget enforcement + OutcomeUnknown holds slot against retries/extras."""
    with ControlledPortalServer(mode="confirmed") as portal:
        prof = f"prof_bud_{uuid4().hex[:8]}"
        employer = f"BudgetEmployer_{uuid4().hex[:6]}"
        async with async_session_factory() as session:
            # Restrict daily=2, employer=1 temporarily, always restore!
            orig_cfg = await submission_budget_controller.get_settings(session)
            orig_daily = orig_cfg.max_daily_submissions
            orig_emp = orig_cfg.max_per_employer_period
            await submission_budget_controller.update_settings(
                session, {"max_daily_submissions": 2, "max_per_employer_period": 1}
            )
            await session.commit()

            try:
                # Job 1 -> Timeout AFTER dispatch => OutcomeUnknown (must retain its budget slot!)
                s1 = await seed_ready_submission_pipeline(
                    session,
                    applicant_profile_id=prof,
                    company_name=employer,
                    destination_url=portal.apply_url,
                    is_fixture_mode=False,
                    auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                    with_standing_grant=True,
                )
                att1 = await application_submission_service.execute_submission(
                    session,
                    s1["sub_intent"].id,
                    ExecuteSubmissionRequest(
                        grant_refs=[s1["grant"].id],
                        simulate_timeout_after_dispatch=True,
                    ),
                )
                assert att1.outcome_classification == "outcome_unknown"

                snap = await submission_budget_controller.get_snapshot(session, prof)
                assert snap.unknown_outcomes_holding_budget == 1
                assert snap.daily_remaining == 1  # OutcomeUnknown DID NOT release capacity!

                # Job 2 at SAME employer (limit=1) -> Blocked by per-employer budget cap!
                s2 = await seed_ready_submission_pipeline(
                    session,
                    applicant_profile_id=prof,
                    company_name=employer,
                    destination_url=portal.apply_url,
                    is_fixture_mode=False,
                    auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                    with_standing_grant=True,
                )
                with pytest.raises((BudgetExhaustedError, Exception)) as exc_info:
                    await application_submission_service.execute_submission(
                        session, s2["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[s2["grant"].id])
                    )
                assert "budget" in str(exc_info.value).lower() or "employer" in str(exc_info.value).lower() or "policy" in str(exc_info.value).lower()
            finally:
                await submission_budget_controller.update_settings(
                    session, {"max_daily_submissions": orig_daily, "max_per_employer_period": orig_emp}
                )
                await session.commit()
