"""Tests for Stage 35 Duplicate Consolidation, Stage 27 Identity Merge/Split & Exact Analytics."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.db.engine import async_session_factory
from app.db.models import (
    ApplicationIntentModel,
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionReceiptModel,
    CanonicalEmployerModel,
    CanonicalJobModel,
    CanonicalJobSourceLinkModel,
    JobListing,
    JobSource,
)
from app.recruitment.aggregation.identity_operations.merge import merge_execution_engine
from app.recruitment.applications.tracking.contracts import (
    DuplicateResolutionRequest,
    EmployerRecruitmentStage,
    ManualStatusUpdateRequest,
    ManualTrackingRecordCreateRequest,
)
from app.recruitment.applications.tracking.service import application_tracking_service


@pytest.mark.asyncio
async def test_duplicate_resolution_and_stage27_merge_preserve_receipts():
    uid = uuid4().hex[:8]
    profile_id = f"prof_dup_{uid}"

    # 1. Stage 27 merge propagation preserves original canonical job ref & receipts
    emp_id = f"emp_m_{uid}"
    j_surv = f"job_surv_{uid}"
    j_sup = f"job_sup_{uid}"
    sub_id = f"sub_m_{uid}"

    async with async_session_factory() as session:
        session.add(CanonicalEmployerModel(id=emp_id, name="MergeTech"))
        await session.flush()
        session.add_all(
            [
                CanonicalJobModel(
                    id=j_surv,
                    employer_id=emp_id,
                    display_title="Staff SRE",
                    normalized_title="staff sre",
                    status="active",
                    source_count=1,
                ),
                CanonicalJobModel(
                    id=j_sup,
                    employer_id=emp_id,
                    display_title="Staff Site Reliability Engineer",
                    normalized_title="staff site reliability engineer",
                    status="active",
                    source_count=1,
                ),
            ]
        )
        await session.flush()
        session.add(
            JobSource(
                id=f"src_{uid}",
                platform_name="greenhouse",
                source_url=f"https://boards.greenhouse.io/mergetech_{uid}",
            )
        )
        await session.flush()
        session.add(
            JobListing(
                id=f"jl_{uid}",
                external_id=f"ext_{uid}",
                source_id=f"src_{uid}",
                company="MergeTech",
                title="Staff Site Reliability Engineer",
                application_url="https://boards.greenhouse.io/mergetech/1",
                status="active",
            )
        )
        session.add(
            ApplicationIntentModel(
                id=f"ai_m_{uid}",
                owner_id="default_user",
                applicant_profile_id=profile_id,
                canonical_job_id=j_sup,
                idempotency_key=f"idemp_m_{uid}",
            )
        )
        await session.flush()
        session.add(
            CanonicalJobSourceLinkModel(
                id=f"csl_{uid}",
                canonical_job_id=j_sup,
                listing_id=f"jl_{uid}",
                source_observation_id=f"obs_{uid}",
                source_id=f"src_{uid}",
                provider="greenhouse",
                native_posting_id=f"nat_{uid}",
                original_url="https://boards.greenhouse.io/mergetech/1",
                association_status="active",
            )
        )
        session.add(
            ApplicationSubmissionIntentModel(
                id=sub_id,
                application_intent_id=f"ai_m_{uid}",
                owner_id="default_user",
                applicant_profile_id=profile_id,
                canonical_job_id=j_sup,
                employer_id=emp_id,
                employer_name="MergeTech",
                job_title="Staff Site Reliability Engineer",
                portal_id="greenhouse",
                portal_origin="https://boards.greenhouse.io",
                approved_destination_url="https://boards.greenhouse.io/mergetech/1",
                duplicate_protection_key=f"dp_m_{uid}",
                submission_state="confirmed_submitted",
            )
        )
        session.add(
            ApplicationSubmissionReceiptModel(
                id=f"rc_m_{uid}",
                submission_intent_id=sub_id,
                application_intent_id=f"ai_m_{uid}",
                attempt_id=f"att_m_{uid}",
                applicant_profile_id=profile_id,
                canonical_job_id=j_sup,
                employer_name="MergeTech",
                portal_id="greenhouse",
                confirmation_id=f"CONF-M-{uid}",
                verification_state="externally_verified",
                report_summary="Confirmed",
                stage35_handoff_json={"submission_outcome": "confirmed_submitted"},
            )
        )
        await session.commit()

    tr = await application_tracking_service.ingest_stage34_submission(sub_id)
    assert tr.canonical_job_id == j_sup

    # Trigger Stage 27 merge: surviving <- superseded
    async with async_session_factory() as session:
        await merge_execution_engine.execute_merge(
            session=session,
            surviving_job_id=j_surv,
            superseded_job_id=j_sup,
            actor="stage27_reviewer",
            reason="Same requisition across boards",
        )
        await session.commit()

    merged_detail = await application_tracking_service.get_record_detail(tr.id)
    assert merged_detail.record.canonical_job_id == j_surv
    assert merged_detail.record.original_canonical_job_id == j_sup
    assert len(merged_detail.submission_links) == 1  # Original receipt preserved intact!

    # 2. Manual duplicate entry for exact same employer + title -> scan & supersede excludes from logical count!
    manual_dup = await application_tracking_service.create_manual_record(
        ManualTrackingRecordCreateRequest(
            applicant_profile_id=profile_id,
            employer_name="MergeTech",
            job_title="Staff Site Reliability Engineer",
        )
    )
    dups = await application_tracking_service.scan_duplicates(applicant_profile_id=profile_id)
    rel = next(
        d
        for d in dups
        if {d["primary_record_id"], d["duplicate_record_id"]} == {tr.id, manual_dup.id}
    )
    await application_tracking_service.resolve_duplicate(
        rel["id"],
        DuplicateResolutionRequest(action="supersede", winning_record_id=tr.id, reason="Keep Stage 34 verified record"),
    )

    ov = await application_tracking_service.get_analytics_overview(applicant_profile_id=profile_id)
    assert ov.logical_applications_total == 1
    assert ov.superseded_duplicates_excluded == 1


@pytest.mark.asyncio
async def test_analytics_zero_denominators_small_sample_and_cohort_honesty():
    uid = uuid4().hex[:8]
    empty_profile = f"prof_empty_{uid}"

    # Zero denominator MUST report 'Not Available' and rate_percent == None (never 0% or 100%)
    empty_ov = await application_tracking_service.get_analytics_overview(applicant_profile_id=empty_profile)
    assert empty_ov.logical_applications_total == 0
    assert empty_ov.response_rate.display_value == "Not Available"
    assert empty_ov.response_rate.rate_percent is None
    assert empty_ov.interview_rate.display_value == "Not Available"
    assert empty_ov.offer_rate.display_value == "Not Available"
    assert empty_ov.acceptance_rate.display_value == "Not Available"

    # Populate 2 user-reported applications (< small_sample_threshold=5): one responded & interviewed, one recent undecided
    p = f"prof_stats_{uid}"
    now = datetime.now(UTC)
    r1 = await application_tracking_service.create_manual_record(
        ManualTrackingRecordCreateRequest(
            applicant_profile_id=p,
            employer_name="Alpha Corp",
            job_title="Backend Architect",
            source_platform="linkedin",
            submitted_at=now - timedelta(days=20),
        )
    )
    await application_tracking_service.update_status_manual(
        r1.id,
        ManualStatusUpdateRequest(
            employer_stage=EmployerRecruitmentStage.INTERVIEW_INVITED,
            reason="Recruiter booked technical screen",
        ),
    )
    await application_tracking_service.create_manual_record(
        ManualTrackingRecordCreateRequest(
            applicant_profile_id=p,
            employer_name="Beta Corp",
            job_title="Distributed Engineer",
            source_platform="greenhouse",
            submitted_at=now - timedelta(days=2),
        )
    )

    ov = await application_tracking_service.get_analytics_overview(applicant_profile_id=p)
    assert ov.logical_applications_total == 2
    assert ov.submitted_confirmed_count == 2
    assert ov.user_reported_submitted_count == 2
    assert ov.externally_verified_submitted_count == 0
    assert ov.verified_only_response_rate.display_value == "Not Available"
    assert ov.response_rate.rate_percent == 50.0
    assert ov.response_rate.is_small_sample is True
    assert ov.right_censored_recent_count == 1

    cohorts = await application_tracking_service.get_analytics_cohorts(applicant_profile_id=p)
    assert len(cohorts) >= 1
    assert cohorts[0]["is_immature_cohort"] is True

    csv_export = await application_tracking_service.export_analytics(export_format="csv", applicant_profile_id=p)
    assert "Alpha Corp" in csv_export["content"]
    json_export = await application_tracking_service.export_analytics(export_format="json", applicant_profile_id=p)
    assert "overview" in json_export["content"]
