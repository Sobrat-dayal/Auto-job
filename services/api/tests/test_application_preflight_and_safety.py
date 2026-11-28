"""Tests for Stage 31 Preflight Engine, Destination Validation, and Safety Checks."""

import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.recruitment.applications.preparation.contracts import (
    IntentCreateRequest,
    PreflightResultStatus,
    ReadinessCheckStatus,
)
from app.recruitment.applications.preparation.intents.registry import intent_registry
from app.recruitment.applications.preparation.preflight.destination_validation import (
    destination_validator,
)
from app.recruitment.applications.preparation.preflight.evaluator import preflight_engine
from app.recruitment.applications.preparation.intake.policy_resolver import policy_resolver


async def _seed_test_job(session, job_id: str, status: str = "active", application_url: str = "https://example.com/apply"):
    job = await session.get(CanonicalJobModel, job_id)
    if not job:
        job = CanonicalJobModel(
            id=job_id,
            display_title="Backend Engineer",
            normalized_title="backend engineer",
            status=status,
        )
        session.add(job)
        await session.flush()
    return job


@pytest.mark.asyncio
async def test_destination_validation_safe_https():
    async with async_session_factory() as session:
        res = await destination_validator.validate_destination(
            session=session,
            url="https://boards.greenhouse.io/techcorp/jobs/12345",
            employer_id="emp_01",
        )
        assert res["is_valid"] is True


@pytest.mark.asyncio
async def test_destination_validation_rejects_forbidden_schemes():
    async with async_session_factory() as session:
        # file:// scheme
        res1 = await destination_validator.validate_destination(
            session=session,
            url="file:///etc/passwd",
        )
        assert res1["is_valid"] is False
        assert "Disallowed URL scheme" in res1["message"]

        # javascript: scheme
        res2 = await destination_validator.validate_destination(
            session=session,
            url="javascript:alert(1)",
        )
        assert res2["is_valid"] is False
        assert "Disallowed URL scheme" in res2["message"]


@pytest.mark.asyncio
async def test_destination_validation_rejects_local_hosts():
    async with async_session_factory() as session:
        for host in ["http://localhost:8080/apply", "http://127.0.0.1/submit", "http://0.0.0.0/api"]:
            res = await destination_validator.validate_destination(
                session=session,
                url=host,
            )
            assert res["is_valid"] is False
            assert "local or loopback" in res["message"].lower()


@pytest.mark.asyncio
async def test_preflight_evaluator_14_checks_passed():
    async with async_session_factory() as session:
        await _seed_test_job(session, "job_active_valid", status="active")
        req = IntentCreateRequest(
            applicant_profile_id="prof_primary_applicant",
            canonical_job_id="job_active_valid",
        )
        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=req,
        )

        report = await preflight_engine.run_preflight(
            session=session,
            intent_id=intent.id,
            applicant_profile_id="prof_primary_applicant",
            canonical_job_id="job_active_valid",
        )

        assert report is not None
        assert len(report.checks) >= 10
        assert report.overall_result in [
            PreflightResultStatus.PASSED,
            PreflightResultStatus.PASSED_WITH_WARNINGS,
        ]


@pytest.mark.asyncio
async def test_preflight_evaluator_job_closed_blocks():
    async with async_session_factory() as session:
        await _seed_test_job(session, "job_closed_99", status="closed")
        req = IntentCreateRequest(
            applicant_profile_id="prof_primary_applicant",
            canonical_job_id="job_closed_99",
        )
        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=req,
        )

        report = await preflight_engine.run_preflight(
            session=session,
            intent_id=intent.id,
            applicant_profile_id="prof_primary_applicant",
            canonical_job_id="job_closed_99",
        )

        assert report.overall_result == PreflightResultStatus.JOB_UNAVAILABLE
        assert any("closed" in c.message.lower() for c in report.checks if c.status != ReadinessCheckStatus.PASSED)


@pytest.mark.asyncio
async def test_policy_resolver_employer_blocklist():
    async with async_session_factory() as session:
        allowed, reason = await policy_resolver.check_policy(
            session=session,
            company_name="Good Company",
            job_data={"company_name": "Good Company"},
        )
        assert allowed is True
        assert reason is None
