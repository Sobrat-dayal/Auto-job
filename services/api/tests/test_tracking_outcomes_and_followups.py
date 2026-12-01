"""Tests for Stage 35 Employer Responses, Assessments, Interviews, Offers, Withdrawals & Follow-Up Guardrails."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db.engine import async_session_factory
from app.db.models import RecruitmentNotificationOutboxModel, TrackingNotificationDedupModel
from app.recruitment.applications.tracking.contracts import (
    ApplicationOutcome,
    AssessmentCreateRequest,
    AssessmentUpdateRequest,
    EmployerRecruitmentStage,
    InterviewRoundCreateRequest,
    ManualStatusUpdateRequest,
    ManualTrackingRecordCreateRequest,
    OfferCreateRequest,
    OfferDecisionRequest,
    PortalStatusCheckRequest,
    Stage36EmailIntakeContract,
    WithdrawalRequest,
)
from app.recruitment.applications.tracking.errors import FollowUpProhibitedError
from app.recruitment.applications.tracking.service import application_tracking_service


@pytest.mark.asyncio
async def test_outcomes_assessments_interviews_offer_acceptance_and_hired_distinction():
    uid = uuid4().hex[:8]
    profile_id = f"prof_out_{uid}"
    now = datetime.now(UTC)

    rec = await application_tracking_service.create_manual_record(
        ManualTrackingRecordCreateRequest(
            applicant_profile_id=profile_id,
            employer_name="Vector Systems",
            job_title="Staff Compiler Engineer",
            employer_application_id=f"APP-EMP-{uid}",
            submitted_at=now - timedelta(days=10),
        )
    )

    # 1. Typed Stage 36 Future Email Intake Contract works cleanly without live email inbox
    await application_tracking_service.ingest_stage36_email_contract(
        Stage36EmailIntakeContract(
            email_message_id=f"msg_{uid}",
            received_at=now - timedelta(days=7),
            sender_address="talent@vectorsystems.example",
            subject="Next steps for Staff Compiler Engineer",
            classification="recruiter_outreach",
            confidence=0.96,
            matched_employer_application_id=f"APP-EMP-{uid}",
            extracted_stage=EmployerRecruitmentStage.SCREENING_SCHEDULED,
        ),
        applicant_profile_id=profile_id,
    )

    # 2. Assessment due soon creates urgent attention item, resolved when completed
    assess = await application_tracking_service.record_assessment(
        rec.id,
        AssessmentCreateRequest(
            title="LLVM Pass Take-Home",
            due_at=now + timedelta(hours=24),
        ),
    )
    att_open = await application_tracking_service.list_attention_items(status="open", applicant_profile_id=profile_id)
    assert any(it["category"] == "assessment_due" for it in att_open)

    await application_tracking_service.update_assessment(
        rec.id, assess["id"], AssessmentUpdateRequest(status="submitted")
    )
    att_after = await application_tracking_service.list_attention_items(status="open", applicant_profile_id=profile_id)
    assert not any(it["category"] == "assessment_due" for it in att_after)

    # 3. Interview round logged + Stage 38/40 typed downstream context generated
    await application_tracking_service.record_interview(
        rec.id,
        InterviewRoundCreateRequest(
            round_number=1,
            round_type="technical",
            title="Compiler Architecture Panel",
            status="scheduled",
            scheduled_at=now + timedelta(days=2),
            interviewer_names=["Dr. Ada", "Alex Chen"],
        ),
    )

    # 4. Offer recorded -> Accepted sets OfferAccepted ONLY (NOT HiredConfirmed!)
    offer = await application_tracking_service.record_offer(
        rec.id,
        OfferCreateRequest(base_salary=225000, currency="USD", response_deadline=now + timedelta(days=3)),
    )
    await application_tracking_service.apply_offer_decision(
        rec.id, offer["id"], OfferDecisionRequest(decision="accepted")
    )
    d_accepted = await application_tracking_service.get_record_detail(rec.id)
    assert d_accepted.record.application_outcome == ApplicationOutcome.OFFER_ACCEPTED.value

    # Explicit confirmation transitions OfferAccepted -> HiredConfirmed
    await application_tracking_service.apply_offer_decision(
        rec.id, offer["id"], OfferDecisionRequest(decision="confirm_hired")
    )
    d_hired = await application_tracking_service.get_record_detail(rec.id)
    assert d_hired.record.application_outcome == ApplicationOutcome.HIRED_CONFIRMED.value

    contracts = await application_tracking_service.build_stage37_40_contracts(rec.id)
    assert contracts["stage37_response_context"]["outbound_sending_supported_in_stage35"] is False
    assert contracts["stage38_interview_context"]["round_type"] == "technical"
    assert contracts["stage39_offer_context"]["auto_acceptance_prohibited"] is True
    assert contracts["stage40_feedback_signal"]["reached_offer"] is True


@pytest.mark.asyncio
async def test_follow_up_blocking_and_notification_dedup():
    uid = uuid4().hex[:8]
    profile_id = f"prof_fu_{uid}"
    now = datetime.now(UTC)

    # Case 1: Rejected -> Follow-up MUST be blocked
    rec_rej = await application_tracking_service.create_manual_record(
        ManualTrackingRecordCreateRequest(
            applicant_profile_id=profile_id,
            employer_name="Closed Loop Inc",
            job_title="ML Engineer",
            employer_stage=EmployerRecruitmentStage.CLOSED_REJECTED,
            application_outcome=ApplicationOutcome.REJECTED,
        )
    )
    with pytest.raises(FollowUpProhibitedError):
        await application_tracking_service.request_follow_up(rec_rej.id)

    # Case 2: Withdrawn -> Follow-up MUST be blocked
    rec_wd = await application_tracking_service.create_manual_record(
        ManualTrackingRecordCreateRequest(
            applicant_profile_id=profile_id,
            employer_name="Withdrawn Co",
            job_title="Platform Dev",
        )
    )
    await application_tracking_service.record_withdrawal(
        rec_wd.id, WithdrawalRequest(reason_code="accepted_other")
    )
    with pytest.raises(FollowUpProhibitedError):
        await application_tracking_service.request_follow_up(rec_wd.id)

    # Case 3: Do-Not-Contact -> Follow-up MUST be blocked
    rec_dnc = await application_tracking_service.create_manual_record(
        ManualTrackingRecordCreateRequest(
            applicant_profile_id=profile_id,
            employer_name="DNC Employer",
            job_title="Data Engineer",
            submitted_at=now - timedelta(days=15),
        )
    )
    await application_tracking_service.update_status_manual(
        rec_dnc.id, ManualStatusUpdateRequest(do_not_contact=True, reason="Employer requested no follow-ups")
    )
    with pytest.raises(FollowUpProhibitedError):
        await application_tracking_service.request_follow_up(rec_dnc.id)

    # Case 4: Stale eligible application generates follow-up draft with outbound_sending_supported == False
    rec_ok = await application_tracking_service.create_manual_record(
        ManualTrackingRecordCreateRequest(
            applicant_profile_id=profile_id,
            employer_name="Open Horizon Co",
            job_title="Senior Backend Architect",
            submitted_at=now - timedelta(days=12),
        )
    )
    queue = await application_tracking_service.list_follow_ups(applicant_profile_id=profile_id)
    assert any(q["tracking_record_id"] == rec_ok.id and q["outbound_sending_supported"] is False for q in queue)

    # Notification dedup + privacy check across repeated portal payload checks
    await application_tracking_service.check_portal_statuses(
        PortalStatusCheckRequest(
            tracking_record_ids=[rec_ok.id],
            raw_portal_payloads={rec_ok.id: {"http_status": 200, "status_label": "Under Review"}},
        )
    )
    await application_tracking_service.check_portal_statuses(
        PortalStatusCheckRequest(
            tracking_record_ids=[rec_ok.id],
            raw_portal_payloads={rec_ok.id: {"http_status": 200, "status_label": "Under Review"}},
        )
    )
    async with async_session_factory() as session:
        dedups = list(
            (
                await session.execute(
                    select(TrackingNotificationDedupModel).where(
                        TrackingNotificationDedupModel.tracking_record_id == rec_ok.id
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(dedups) == 1
        outbox = await session.get(RecruitmentNotificationOutboxModel, dedups[0].notification_id)
        assert outbox is not None
        assert "Open Horizon Co" not in outbox.body  # Privacy sanitization active by default!
