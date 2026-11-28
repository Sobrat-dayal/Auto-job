"""Tests for Stage 31 Application Intent Registry, Lifecycle, and Concurrency."""

import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.recruitment.applications.preparation.contracts import (
    ApplicationIntentStatus,
    IntentCreateRequest,
    PreparationMode,
    ReservationResourceType,
)
from app.recruitment.applications.preparation.intents.lifecycle import (
    IntentLifecycleManager,
)
from app.recruitment.applications.preparation.intents.registry import intent_registry
from app.recruitment.applications.preparation.intents.reservations import preparation_reservation_manager
from app.recruitment.applications.preparation.errors import (
    ApplicationPreparationError,
    UnauthorizedActionError,
)


async def _seed_test_job(session, job_id: str):
    job = await session.get(CanonicalJobModel, job_id)
    if not job:
        job = CanonicalJobModel(
            id=job_id,
            display_title="Software Engineer",
            normalized_title="software engineer",
            status="active",
        )
        session.add(job)
        await session.flush()
    return job


@pytest.mark.asyncio
async def test_intent_creation_and_retrieval():
    async with async_session_factory() as session:
        await _seed_test_job(session, "job_test_01")
        req = IntentCreateRequest(
            applicant_profile_id="prof_test_01",
            canonical_job_id="job_test_01",
            career_strategy_id="strat_backend",
            preparation_mode=PreparationMode.SUPERVISED,
        )
        intent, created = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=req,
        )
        assert intent is not None
        assert created is True
        assert intent.applicant_profile_id == "prof_test_01"
        assert intent.canonical_job_id == "job_test_01"
        assert intent.status == ApplicationIntentStatus.CREATED.value

        retrieved = await intent_registry.get_by_id(session, intent.id)
        assert retrieved is not None
        assert retrieved.id == intent.id


@pytest.mark.asyncio
async def test_intent_idempotency_and_cross_strategy_dedup():
    async with async_session_factory() as session:
        await _seed_test_job(session, "job_test_shared")
        # First creation under Backend strategy
        req1 = IntentCreateRequest(
            applicant_profile_id="prof_test_02",
            canonical_job_id="job_test_shared",
            career_strategy_id="strat_backend",
        )
        intent1, created1 = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=req1,
        )
        assert created1 is True

        # Second creation for same job under Fullstack strategy
        req2 = IntentCreateRequest(
            applicant_profile_id="prof_test_02",
            canonical_job_id="job_test_shared",
            career_strategy_id="strat_fullstack",
        )
        intent2, created2 = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=req2,
        )

        # Must return the SAME active intent to prevent duplicate submissions
        assert created2 is False
        assert intent1.id == intent2.id


@pytest.mark.asyncio
async def test_intent_lifecycle_valid_transitions():
    assert IntentLifecycleManager.validate_transition(
        ApplicationIntentStatus.CREATED, ApplicationIntentStatus.VALIDATING
    )
    assert IntentLifecycleManager.validate_transition(
        ApplicationIntentStatus.VALIDATING, ApplicationIntentStatus.PREPARING_DOSSIER
    )
    assert IntentLifecycleManager.validate_transition(
        ApplicationIntentStatus.PREPARING_DOSSIER, ApplicationIntentStatus.EVALUATING_READINESS
    )
    assert IntentLifecycleManager.validate_transition(
        ApplicationIntentStatus.EVALUATING_READINESS, ApplicationIntentStatus.READY_FOR_PLANNING
    )
    assert IntentLifecycleManager.validate_transition(
        ApplicationIntentStatus.READY_FOR_PLANNING, ApplicationIntentStatus.PLANNING
    )
    assert IntentLifecycleManager.validate_transition(
        ApplicationIntentStatus.PLANNING, ApplicationIntentStatus.PLAN_READY
    )
    assert IntentLifecycleManager.validate_transition(
        ApplicationIntentStatus.PLAN_READY, ApplicationIntentStatus.PREPARATION_COMPLETED
    )


@pytest.mark.asyncio
async def test_intent_lifecycle_invalid_transitions():
    # Direct jump from CREATED to PREPARATION_COMPLETED should raise error
    with pytest.raises(ApplicationPreparationError):
        IntentLifecycleManager.validate_transition(
            ApplicationIntentStatus.CREATED, ApplicationIntentStatus.PREPARATION_COMPLETED
        )

    # Cancelled cannot transition back to Planning
    with pytest.raises(ApplicationPreparationError):
        IntentLifecycleManager.validate_transition(
            ApplicationIntentStatus.CANCELLED, ApplicationIntentStatus.PLANNING
        )


@pytest.mark.asyncio
async def test_concurrency_reservation_budget():
    async with async_session_factory() as session:
        await _seed_test_job(session, "job_test_res")
        req = IntentCreateRequest(
            applicant_profile_id="prof_test_res",
            canonical_job_id="job_test_res",
        )
        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=req,
        )

        # Reserve slot
        res = await preparation_reservation_manager.check_and_reserve(
            session=session,
            intent_id=intent.id,
            resource_type=ReservationResourceType.WORKER_SLOT,
            units=1,
        )
        assert res is not None
        assert res.status == "active"

        # Release reservation
        await preparation_reservation_manager.release_reservation(
            session=session,
            reservation_id=res.id,
        )
        assert res.status == "released"
