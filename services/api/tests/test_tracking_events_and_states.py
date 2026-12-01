"""Tests for Stage 35 Event-Sourced Ledger, Out-of-Order Replay, Conflict Preservation & State Dimensions."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete

from app.db.engine import async_session_factory
from app.db.models import (
    ApplicationIntentModel,
    ApplicationSubmissionAttemptModel,
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionReceiptModel,
    CanonicalEmployerModel,
    CanonicalJobModel,
    TrackingProjectionModel,
)
from app.recruitment.applications.tracking.contracts import (
    ApplicationOutcome,
    ConflictResolutionRequest,
    EmployerRecruitmentStage,
    ManualStatusUpdateRequest,
    ManualTrackingRecordCreateRequest,
    OperationalState,
    StatusProvenance,
    TrackingCorrectionRequest,
)
from app.recruitment.applications.tracking.service import application_tracking_service


@pytest.mark.asyncio
async def test_stage34_intake_idempotency_and_attempt_grouping():
    uid = uuid4().hex[:8]
    profile_id = f"prof_{uid}"
    job_id = f"job_{uid}"
    emp_id = f"emp_{uid}"
    sub_id = f"sub_{uid}"

    async with async_session_factory() as session:
        session.add(CanonicalEmployerModel(id=emp_id, name=f"Apex AI {uid}"))
        await session.flush()
        session.add(
            CanonicalJobModel(
                id=job_id,
                employer_id=emp_id,
                display_title="Principal ML Systems Engineer",
                normalized_title="principal ml systems engineer",
                status="active",
            )
        )
        await session.flush()
        session.add(
            ApplicationIntentModel(
                id=f"app_int_{uid}",
                owner_id="default_user",
                applicant_profile_id=profile_id,
                canonical_job_id=job_id,
                idempotency_key=f"idemp_app_{uid}",
            )
        )
        await session.flush()
        session.add(
            ApplicationSubmissionIntentModel(
                id=sub_id,
                application_intent_id=f"app_int_{uid}",
                owner_id="default_user",
                applicant_profile_id=profile_id,
                canonical_job_id=job_id,
                employer_id=emp_id,
                employer_name=f"Apex AI {uid}",
                job_title="Principal ML Systems Engineer",
                portal_id="greenhouse",
                portal_origin="https://boards.greenhouse.io",
                approved_destination_url="https://boards.greenhouse.io/apex/jobs/1",
                duplicate_protection_key=f"dp_{uid}",
                authorization_mode="bounded_autonomous",
                authorization_state="approved",
                submission_state="confirmed_submitted",
            )
        )
        att1 = ApplicationSubmissionAttemptModel(
            id=f"att1_{uid}",
            submission_intent_id=sub_id,
            attempt_number=1,
            applicant_profile_id=profile_id,
            canonical_job_id=job_id,
            employer_name=f"Apex AI {uid}",
            portal_id="greenhouse",
            destination_url="https://boards.greenhouse.io/apex/jobs/1",
            payload_fingerprint=f"fp1_{uid}",
            grant_ref="grant_1",
            execution_method="browser_ui",
            outcome_classification="definitively_not_submitted",
            outcome_summary="Transient gateway timeout before submit",
        )
        att2 = ApplicationSubmissionAttemptModel(
            id=f"att2_{uid}",
            submission_intent_id=sub_id,
            attempt_number=2,
            applicant_profile_id=profile_id,
            canonical_job_id=job_id,
            employer_name=f"Apex AI {uid}",
            portal_id="greenhouse",
            destination_url="https://boards.greenhouse.io/apex/jobs/1",
            payload_fingerprint=f"fp2_{uid}",
            grant_ref="grant_1",
            execution_method="browser_ui",
            outcome_classification="confirmed_submitted",
            confirmation_id_observed=f"CONF-{uid}",
            completed_at=datetime.now(UTC),
        )
        session.add_all([att1, att2])
        session.add(
            ApplicationSubmissionReceiptModel(
                id=f"rcpt_{uid}",
                submission_intent_id=sub_id,
                application_intent_id=f"app_int_{uid}",
                attempt_id=att2.id,
                applicant_profile_id=profile_id,
                canonical_job_id=job_id,
                employer_name=f"Apex AI {uid}",
                portal_id="greenhouse",
                confirmation_id=f"CONF-{uid}",
                verification_state="externally_verified",
                is_user_reported=False,
                report_summary="Application received with confirmation number.",
                stage35_handoff_json={
                    "contract_version": "34.1.0",
                    "submission_intent_id": sub_id,
                    "application_intent_id": f"app_int_{uid}",
                    "canonical_job_id": job_id,
                    "canonical_job_version": "1",
                    "employer_id": emp_id,
                    "employer_name": f"Apex AI {uid}",
                    "applicant_profile_ref": profile_id,
                    "submission_attempt_id": att2.id,
                    "submission_outcome": "confirmed_submitted",
                    "employer_application_id": f"CONF-{uid}",
                    "actual_submission_timestamp": datetime.now(UTC).isoformat(),
                    "portal_id": "greenhouse",
                    "resume_version": "v3",
                    "dossier_version": 2,
                    "duplicate_protection_key": f"dp_{uid}",
                },
            )
        )
        await session.commit()

    # Sync twice to verify strict idempotency & zero duplicate logical record creation
    r1 = await application_tracking_service.ingest_stage34_submission(sub_id)
    r2 = await application_tracking_service.ingest_stage34_submission(sub_id)
    assert r1.id == r2.id
    assert r1.operational_state == OperationalState.SUBMITTED_CONFIRMED.value
    # Must NEVER infer UnderReview solely from confirmation receipt
    assert r1.employer_stage == EmployerRecruitmentStage.APPLICATION_RECEIVED.value
    assert r1.application_outcome == ApplicationOutcome.UNDECIDED.value
    assert r1.provenance_status == StatusProvenance.EXTERNALLY_VERIFIED.value
    assert r1.resume_version == "v3"
    assert r1.employer_application_id == f"CONF-{uid}"

    detail = await application_tracking_service.get_record_detail(r1.id)
    assert len(detail.submission_links) == 2  # Both technical attempts preserved on ONE logical record
    ov = await application_tracking_service.get_analytics_overview(applicant_profile_id=profile_id)
    assert ov.logical_applications_total == 1
    assert ov.submitted_confirmed_count == 1


@pytest.mark.asyncio
async def test_unknown_outcome_and_job_closure_do_not_fabricate_rejection():
    uid = uuid4().hex[:8]
    profile_id = f"prof_unk_{uid}"
    sub_id = f"sub_unk_{uid}"
    job_id = f"job_unk_{uid}"

    async with async_session_factory() as session:
        session.add(
            CanonicalJobModel(
                id=job_id,
                display_title="Distributed Systems Architect",
                normalized_title="distributed systems architect",
                status="active",
            )
        )
        await session.flush()
        session.add(
            ApplicationIntentModel(
                id=f"ai_unk_{uid}",
                owner_id="default_user",
                applicant_profile_id=profile_id,
                canonical_job_id=job_id,
                idempotency_key=f"idemp_unk_{uid}",
            )
        )
        await session.flush()
        session.add(
            ApplicationSubmissionIntentModel(
                id=sub_id,
                application_intent_id=f"ai_unk_{uid}",
                owner_id="default_user",
                applicant_profile_id=profile_id,
                canonical_job_id=job_id,
                employer_name="Nimbus Labs",
                job_title="Distributed Systems Architect",
                portal_id="workday",
                portal_origin="https://wd5.myworkdayjobs.com",
                approved_destination_url="https://wd5.myworkdayjobs.com/nimbus/job/1",
                duplicate_protection_key=f"dp_unk_{uid}",
                submission_state="outcome_unknown",
            )
        )
        session.add(
            ApplicationSubmissionAttemptModel(
                id=f"att_unk_{uid}",
                submission_intent_id=sub_id,
                attempt_number=1,
                applicant_profile_id=profile_id,
                canonical_job_id=job_id,
                employer_name="Nimbus Labs",
                portal_id="workday",
                destination_url="https://wd5.myworkdayjobs.com/nimbus/job/1",
                payload_fingerprint=f"fp_unk_{uid}",
                grant_ref="grant_unk",
                execution_method="browser_ui",
                outcome_classification="outcome_unknown",
            )
        )
        await session.commit()

    rec = await application_tracking_service.ingest_stage34_submission(sub_id)
    assert rec.operational_state == OperationalState.SUBMISSION_OUTCOME_UNKNOWN.value
    assert rec.employer_stage == EmployerRecruitmentStage.NOT_YET_KNOWN.value
    assert rec.application_outcome == ApplicationOutcome.UNDECIDED.value

    att_items = await application_tracking_service.list_attention_items(
        status="open", applicant_profile_id=profile_id
    )
    assert any(it["category"] == "submission_outcome_unknown" and it["tracking_record_id"] == rec.id for it in att_items)

    # Even if job posting later closes while application is UnderReview, outcome remains Undecided!
    await application_tracking_service.update_status_manual(
        rec.id,
        ManualStatusUpdateRequest(
            operational_state=OperationalState.SUBMITTED_CONFIRMED,
            employer_stage=EmployerRecruitmentStage.UNDER_REVIEW,
            reason="Verified submission manually",
        ),
    )
    await application_tracking_service.sync_job_posting_closure(
        canonical_job_id=job_id,
        new_posting_status="closed",
        reason="Job posting closed on board",
    )
    detail = await application_tracking_service.get_record_detail(rec.id)
    assert detail.record.job_posting_status == "closed"
    assert detail.record.employer_stage == EmployerRecruitmentStage.UNDER_REVIEW.value
    assert detail.record.application_outcome == ApplicationOutcome.UNDECIDED.value


@pytest.mark.asyncio
async def test_out_of_order_replay_conflicts_and_compensating_corrections():
    uid = uuid4().hex[:8]
    profile_id = f"prof_ooo_{uid}"
    now = datetime.now(UTC)

    rec = await application_tracking_service.create_manual_record(
        ManualTrackingRecordCreateRequest(
            applicant_profile_id=profile_id,
            employer_name="Chronos Corp",
            job_title="Platform Security Engineer",
            submitted_at=now - timedelta(days=5),
        )
    )

    # Ingest newer timestamp first (T3: Interview Invited), then older timestamp (T2: Under Review)
    t3 = now - timedelta(days=1)
    t2 = now - timedelta(days=3)
    await application_tracking_service.update_status_manual(
        rec.id,
        ManualStatusUpdateRequest(
            employer_stage=EmployerRecruitmentStage.INTERVIEW_INVITED,
            effective_at=t3,
            reason="Interview invite received",
        ),
    )
    updated_after_ooo = await application_tracking_service.update_status_manual(
        rec.id,
        ManualStatusUpdateRequest(
            employer_stage=EmployerRecruitmentStage.UNDER_REVIEW,
            effective_at=t2,
            reason="Late portal screening acknowledgment from T2",
        ),
    )
    # Chronological replay preserves InterviewInvited from T3 as final stage even though T2 arrived later!
    assert updated_after_ooo.employer_stage == EmployerRecruitmentStage.INTERVIEW_INVITED.value

    detail = await application_tracking_service.get_record_detail(rec.id)
    assert int(detail.projection.get("out_of_order_events_count", 0)) >= 1
    initial_event_count = len(detail.events)

    # Simulate conflicting ATS portal ClosedRejected signal after user InterviewInvited update
    await application_tracking_service.check_portal_statuses(
        __import__(
            "app.recruitment.applications.tracking.contracts", fromlist=["PortalStatusCheckRequest"]
        ).PortalStatusCheckRequest(
            tracking_record_ids=[rec.id],
            raw_portal_payloads={rec.id: {"http_status": 200, "status_label": "Not Selected"}},
        )
    )
    conf_detail = await application_tracking_service.get_record_detail(rec.id)
    assert conf_detail.record.has_status_conflict is True
    assert conf_detail.record.provenance_status == StatusProvenance.CONFLICTED.value
    assert len(conf_detail.events) > initial_event_count  # Append-only preserved all history

    # Resolve conflict explicitly without deleting historical events
    resolved = await application_tracking_service.resolve_conflict(
        rec.id,
        ConflictResolutionRequest(
            chosen_employer_stage=EmployerRecruitmentStage.INTERVIEW_INVITED,
            chosen_outcome=ApplicationOutcome.UNDECIDED,
            reason="Recruiter confirmed portal auto-status bug; interview active.",
        ),
    )
    assert resolved.has_status_conflict is False
    assert resolved.employer_stage == EmployerRecruitmentStage.INTERVIEW_INVITED.value

    # Delete materialized projection row and verify full rebuild from immutable events succeeds identically!
    async with async_session_factory() as session:
        await session.execute(
            delete(TrackingProjectionModel).where(TrackingProjectionModel.tracking_record_id == rec.id)
        )
        await session.commit()

    rebuilt = await application_tracking_service.rebuild_projection(rec.id)
    assert rebuilt["employer_stage"] == EmployerRecruitmentStage.INTERVIEW_INVITED.value

    # Apply audited compensating correction on a bad event
    target_ev = conf_detail.events[-1]
    corr_detail = await application_tracking_service.apply_correction(
        rec.id,
        TrackingCorrectionRequest(
            target_event_id=target_ev.id,
            correction_type="invalidate",
            reason="Erroneous portal webhook retracted",
            resolve_conflict=True,
        ),
    )
    assert len(corr_detail.events) > len(conf_detail.events)
