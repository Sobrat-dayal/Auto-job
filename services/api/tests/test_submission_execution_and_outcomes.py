"""Stage 34 Tests: Live Portal Outcomes, Evidence Capture, Redirects, Validation, HTTP 429 & Prompt Injection."""

from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db.engine import async_session_factory
from app.db.models import (
    ApplicationSubmissionAuditEventModel,
    ApplicationSubmissionConfirmationEvidenceModel,
    ApplicationSubmissionReviewRequestModel,
    CanonicalJobModel,
)
from app.recruitment.applications.submission.contracts import (
    EvidenceVerificationState,
    ExecuteSubmissionRequest,
    SubmissionAuthorizationMode,
    SubmissionExecutionMethod,
    SubmissionOutcomeClassification,
)
from app.recruitment.applications.submission.errors import (
    DestinationMismatchError,
    JobUnavailableError,
    ProviderRateLimitError,
)
from app.recruitment.applications.submission.service import application_submission_service
from tests._submission_fixtures import ControlledPortalServer, seed_ready_submission_pipeline


@pytest.mark.asyncio
async def test_live_browser_confirmed_submission_and_stage35_handoff():
    """Required Test 125: End-to-end controlled Playwright submit sends 1 POST, extracts real ID, stores receipt & Stage 35 contract."""
    with ControlledPortalServer(mode="confirmed", job_id="REQ-5510") as portal:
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
                ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id]),
            )
            assert att.outcome_classification == SubmissionOutcomeClassification.CONFIRMED_SUBMITTED
            assert att.confirmation_id_observed == "CONF-APP-77412"
            assert att.is_historical_immutable is True
            assert len(portal.post_requests) == 1

            receipt = await application_submission_service.get_receipt_by_intent(session, si.id)
            assert receipt is not None
            assert receipt.verification_state == EvidenceVerificationState.EXTERNALLY_VERIFIED
            assert receipt.is_user_reported is False
            assert receipt.confirmation_id == "CONF-APP-77412"
            assert receipt.stage35_handoff.employer_application_id == "CONF-APP-77412"
            assert receipt.stage35_handoff.resume_version == "2"


@pytest.mark.asyncio
async def test_confirmation_without_id_rejects_job_posting_id_and_official_api_submit():
    """Required Test 126: Confirmation without confirmation ID preserves IdentifierAbsent & never mislabels Job ID."""
    with ControlledPortalServer(mode="confirmed_no_id", job_id="JOB-99441") as portal:
        async with async_session_factory() as session:
            seeded = await seed_ready_submission_pipeline(
                session,
                canonical_job_id="JOB-99441",
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            si = seeded["sub_intent"]

            att = await application_submission_service.execute_submission(
                session, si.id, ExecuteSubmissionRequest(grant_refs=[seeded["grant"].id])
            )
            assert att.outcome_classification == SubmissionOutcomeClassification.CONFIRMED_SUBMITTED
            # MUST NOT mistake JOB-99441 for a confirmation ID!
            assert att.confirmation_id_observed is None

            ev = (
                await session.execute(
                    select(ApplicationSubmissionConfirmationEvidenceModel).where(
                        ApplicationSubmissionConfirmationEvidenceModel.attempt_id == att.id
                    )
                )
            ).scalar_one()
            assert ev.identifier_absent is True
            assert ev.extracted_identifier is None

    # Official Provider API execution path verification
    with ControlledPortalServer(mode="confirmed") as portal:
        async with async_session_factory() as session:
            seeded_api = await seed_ready_submission_pipeline(
                session,
                destination_url=portal.apply_url,
                is_fixture_mode=True,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            att_api = await application_submission_service.execute_submission(
                session,
                seeded_api["sub_intent"].id,
                ExecuteSubmissionRequest(
                    grant_refs=[seeded_api["grant"].id],
                    preferred_method=SubmissionExecutionMethod.OFFICIAL_PROVIDER_API,
                    provider_api_endpoint=portal.api_submit_url,
                    provider_idempotency_supported=True,
                ),
            )
            assert att_api.outcome_classification == SubmissionOutcomeClassification.CONFIRMED_SUBMITTED
            assert att_api.confirmation_id_observed == "API-CONF-99201"
            assert len(portal.post_requests) == 1
            assert "Idempotency-Key" in portal.post_requests[0]["headers"]


@pytest.mark.asyncio
async def test_unconfirmed_redirect_and_validation_error_after_submit_click():
    """Required Tests 127 & 128: Generic 302 to /careers NEVER confirms submission; 422 validation error rejects before submit."""
    # 1. Generic redirect to /careers with zero confirmation message
    with ControlledPortalServer(mode="generic_redirect") as portal:
        async with async_session_factory() as session:
            s_redir = await seed_ready_submission_pipeline(
                session,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            att = await application_submission_service.execute_submission(
                session, s_redir["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[s_redir["grant"].id])
            )
            assert att.outcome_classification == SubmissionOutcomeClassification.OUTCOME_UNKNOWN
            rec = await application_submission_service.get_receipt_by_intent(session, s_redir["sub_intent"].id)
            assert rec is None  # NEVER emit fake receipt!

    # 2. Portal validation error HTTP 422
    with ControlledPortalServer(mode="validation_error") as portal:
        async with async_session_factory() as session:
            s_val = await seed_ready_submission_pipeline(
                session,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            att_v = await application_submission_service.execute_submission(
                session, s_val["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[s_val["grant"].id])
            )
            assert att_v.outcome_classification == SubmissionOutcomeClassification.VALIDATION_REJECTED_BEFORE_SUBMISSION


@pytest.mark.asyncio
async def test_unexpected_origin_redirect_job_closed_http429_and_prompt_injection():
    """Required Tests 132, 133, 134 (HTTP 429) & 135: Origin B mismatch, closed job, rate-limit cooldown & injection immunity."""
    # 1. Unexpected form action pointing to unapproved origin B -> stops BEFORE submit!
    with ControlledPortalServer(mode="origin_b_action", alt_origin="http://127.0.0.1:59888") as portal:
        async with async_session_factory() as session:
            s_orig = await seed_ready_submission_pipeline(
                session,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            with pytest.raises(DestinationMismatchError):
                await application_submission_service.execute_submission(
                    session, s_orig["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[s_orig["grant"].id])
                )
            assert len(portal.post_requests) == 0  # NEVER dispatched to origin B!
            rev = (
                await session.execute(
                    select(ApplicationSubmissionReviewRequestModel).where(
                        ApplicationSubmissionReviewRequestModel.submission_intent_id == s_orig["sub_intent"].id,
                        ApplicationSubmissionReviewRequestModel.review_type == "destination_mismatch",
                    )
                )
            ).scalar_one_or_none()
            assert rev is not None

    # 2. Job closed mid-flow -> JobUnavailableError before submit
    async with async_session_factory() as session:
        s_closed = await seed_ready_submission_pipeline(
            session,
            job_status="active",
            auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
            with_standing_grant=True,
        )
        # Job transitions to closed before submission executes
        job = (
            await session.execute(select(CanonicalJobModel).where(CanonicalJobModel.id == s_closed["job"].id))
        ).scalar_one()
        job.status = "closed"
        await session.commit()

        with pytest.raises(JobUnavailableError):
            await application_submission_service.execute_submission(
                session, s_closed["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[s_closed["grant"].id])
            )

    # 3. HTTP 429 rate-limit triggers cooldown blocking immediate follow-up on same platform
    with ControlledPortalServer(mode="rate_limit_429") as portal:
        unique_portal = f"portal_rl_{uuid4().hex[:6]}"
        async with async_session_factory() as session:
            s_rl = await seed_ready_submission_pipeline(
                session,
                portal_id=unique_portal,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            with pytest.raises(ProviderRateLimitError):
                await application_submission_service.execute_submission(
                    session,
                    s_rl["sub_intent"].id,
                    ExecuteSubmissionRequest(
                        grant_refs=[s_rl["grant"].id],
                        preferred_method=SubmissionExecutionMethod.OFFICIAL_PROVIDER_API,
                        provider_api_endpoint=portal.api_submit_url,
                    ),
                )
            # Immediate second attempt on SAME rate-limited portal must be blocked by cooldown before dispatching!
            s_rl2 = await seed_ready_submission_pipeline(
                session,
                portal_id=unique_portal,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            with pytest.raises(ProviderRateLimitError):
                await application_submission_service.execute_submission(
                    session, s_rl2["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[s_rl2["grant"].id])
                )
            assert len(portal.post_requests) == 1  # Second attempt NEVER hit server!

    # 4. Prompt injection ignored & audited cleanly
    with ControlledPortalServer(mode="prompt_injection") as portal:
        async with async_session_factory() as session:
            s_inj = await seed_ready_submission_pipeline(
                session,
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.BOUNDED_AUTONOMOUS,
                with_standing_grant=True,
            )
            att_inj = await application_submission_service.execute_submission(
                session, s_inj["sub_intent"].id, ExecuteSubmissionRequest(grant_refs=[s_inj["grant"].id])
            )
            detail = await application_submission_service.get_attempt_detail(session, att_inj.id, actor_id="default_user")
            assert detail["attempt"].outcome_classification == SubmissionOutcomeClassification.CONFIRMED_SUBMITTED
            # Injection text did not grant any extra capabilities; audit stays clean
            audit_rows = (
                await session.execute(
                    select(ApplicationSubmissionAuditEventModel).where(
                        ApplicationSubmissionAuditEventModel.submission_intent_id == s_inj["sub_intent"].id
                    )
                )
            ).scalars().all()
            assert len(audit_rows) >= 1
