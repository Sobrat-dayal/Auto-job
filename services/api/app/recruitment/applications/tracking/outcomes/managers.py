"""Lifecycle outcome managers: employer responses, assessments, interviews, offers, withdrawals, notes & tags."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    TrackingAssessmentModel,
    TrackingAttentionItemModel,
    TrackingEmployerResponseModel,
    TrackingInterviewRoundModel,
    TrackingNoteModel,
    TrackingOfferModel,
    TrackingTagLinkModel,
    TrackingTagModel,
    TrackingWithdrawalModel,
)
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import (
    ApplicationOutcome,
    AssessmentCreateRequest,
    AssessmentUpdateRequest,
    AttentionCategory,
    EmployerRecruitmentStage,
    EmployerResponseCreateRequest,
    EvidenceQuality,
    InterviewRoundCreateRequest,
    InterviewRoundUpdateRequest,
    NoteCreateRequest,
    OfferCreateRequest,
    OfferDecisionRequest,
    Stage36EmailIntakeContract,
    StatusProvenance,
    TagAssignRequest,
    WithdrawalRequest,
)
from app.recruitment.applications.tracking.errors import InvalidStateTransitionError, TrackingNotFoundError
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.events.projections import tracking_projection_engine
from app.recruitment.applications.tracking.records.registry import tracking_record_registry


class OutcomesLifecycleManager:
    """Manages detailed post-submission recruitment interactions without inferring unsupported outcomes."""

    # ------------------------------------------------------------------
    # Employer Responses & Future Stage 36 Email Intake Contract
    # ------------------------------------------------------------------
    async def record_employer_response(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        req: EmployerResponseCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        now = datetime.now(UTC)
        resp_at = req.responded_at or now
        row = TrackingEmployerResponseModel(
            tracking_record_id=record.id,
            response_type=req.response_type,
            channel=req.channel,
            sender_name=req.sender_name,
            sender_role=req.sender_role,
            summary=req.summary,
            raw_reference=req.raw_reference,
            provenance=req.provenance.value,
            evidence_quality=(
                EvidenceQuality.HIGH.value
                if req.provenance == StatusProvenance.EXTERNALLY_VERIFIED
                else EvidenceQuality.MEDIUM.value
            ),
            responded_at=resp_at,
            requires_action=req.requires_action,
            action_deadline=req.action_deadline,
            created_at=now,
        )
        session.add(row)
        await session.flush()

        stage_after = req.suggested_stage.value if req.suggested_stage else None
        if not stage_after:
            if req.response_type == "acknowledgment" and record.employer_stage in {"not_yet_known", "application_received"}:
                stage_after = EmployerRecruitmentStage.APPLICATION_RECEIVED.value
            elif req.response_type == "recruiter_outreach" and record.employer_stage in {"not_yet_known", "application_received"}:
                stage_after = EmployerRecruitmentStage.UNDER_REVIEW.value
            elif req.response_type == "rejection_notice":
                stage_after = EmployerRecruitmentStage.CLOSED_REJECTED.value

        out_after = req.suggested_outcome.value if req.suggested_outcome else None
        if not out_after and req.response_type == "rejection_notice":
            out_after = ApplicationOutcome.REJECTED.value

        source_kind = (
            "stage36_future_email_contract"
            if req.channel == "email_future_contract"
            else ("ats_portal" if req.channel == "ats_portal" else "user_manual")
        )
        await tracking_event_ledger.append_event(
            session,
            tracking_record_id=record.id,
            event_type=EventType.RECRUITMENT_TRACKING_EMPLOYER_RESPONSE_LOGGED,
            source_kind=source_kind,
            provenance=req.provenance.value,
            evidence_quality=row.evidence_quality,
            actor="system" if source_kind == "stage36_future_email_contract" else "user",
            source_ref=f"response:{row.id}",
            event_timestamp=resp_at,
            employer_stage_after=stage_after,
            outcome_after=out_after,
            payload={"response_type": req.response_type, "channel": req.channel, "summary": req.summary},
        )
        await tracking_projection_engine.rebuild_projection(session, record.id)
        return self._response_dict(row)

    async def ingest_stage36_email_contract(
        self,
        session: AsyncSession,
        contract: Stage36EmailIntakeContract,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Typed Stage 36 boundary hook: records an externally classified email contract cleanly (no inbox reading here)."""
        record_id = contract.matched_tracking_record_id
        if not record_id and contract.matched_employer_application_id:
            from app.db.models import RecruitmentApplicationTrackingRecordModel

            row = (
                await session.execute(
                    select(RecruitmentApplicationTrackingRecordModel).where(
                        RecruitmentApplicationTrackingRecordModel.employer_application_id
                        == contract.matched_employer_application_id
                    )
                )
            ).scalar_one_or_none()
            if row:
                record_id = row.id
        if not record_id:
            raise TrackingNotFoundError("No matching tracking record found for Stage 36 email intake contract.")

        req = EmployerResponseCreateRequest(
            response_type=contract.classification,
            channel="email_future_contract",
            sender_name=contract.sender_address,
            summary=f"[{contract.classification}] {contract.subject}",
            raw_reference=contract.email_message_id,
            responded_at=contract.received_at,
            requires_action=bool(contract.extracted_deadlines),
            action_deadline=contract.extracted_deadlines[0] if contract.extracted_deadlines else None,
            suggested_stage=contract.extracted_stage,
            suggested_outcome=contract.extracted_outcome,
            provenance=contract.provenance,
        )
        return await self.record_employer_response(
            session, record_id, req, applicant_profile_id=applicant_profile_id
        )

    # ------------------------------------------------------------------
    # Assessments
    # ------------------------------------------------------------------
    async def record_assessment(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        req: AssessmentCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        now = datetime.now(UTC)
        row = TrackingAssessmentModel(
            tracking_record_id=record.id,
            title=req.title,
            assessment_type=req.assessment_type,
            platform=req.platform,
            invitation_url=req.invitation_url,
            status=req.status,
            due_at=req.due_at,
            duration_minutes=req.duration_minutes,
            provenance=StatusProvenance.USER_REPORTED.value,
            notes=req.notes,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        await session.flush()

        stage_after = (
            EmployerRecruitmentStage.ASSESSMENT_COMPLETED.value
            if req.status in {"completed", "submitted"}
            else EmployerRecruitmentStage.ASSESSMENT_INVITED.value
        )
        await tracking_event_ledger.append_event(
            session,
            tracking_record_id=record.id,
            event_type=EventType.RECRUITMENT_TRACKING_ASSESSMENT_RECORDED,
            source_kind="user_manual",
            provenance=StatusProvenance.USER_REPORTED.value,
            actor="user",
            source_ref=f"assessment:{row.id}",
            event_timestamp=now,
            employer_stage_after=stage_after,
            payload={"title": req.title, "assessment_type": req.assessment_type, "due_at": req.due_at.isoformat() if req.due_at else None},
        )
        await tracking_projection_engine.rebuild_projection(session, record.id)

        if req.due_at and req.status in {"invited", "in_progress"}:
            due_dt = req.due_at if req.due_at.tzinfo else req.due_at.replace(tzinfo=UTC)
            if due_dt <= now + timedelta(days=3):
                dedup = f"assessment_due:{row.id}"
                if not (
                    await session.execute(
                        select(TrackingAttentionItemModel).where(TrackingAttentionItemModel.dedup_key == dedup)
                    )
                ).scalar_one_or_none():
                    session.add(
                        TrackingAttentionItemModel(
                            tracking_record_id=record.id,
                            category=AttentionCategory.ASSESSMENT_DUE.value,
                            priority="urgent",
                            title=f"Assessment deadline soon: {req.title} ({record.employer_name})",
                            reason=f"Assessment '{req.title}' is due at {due_dt.isoformat()}.",
                            recommended_action="Complete and submit the assessment before the deadline.",
                            status="open",
                            dedup_key=dedup,
                            due_at=due_dt,
                        )
                    )
        await session.flush()
        return self._assessment_dict(row)

    async def update_assessment(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        assessment_id: str,
        req: AssessmentUpdateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        row = await session.get(TrackingAssessmentModel, assessment_id)
        if not row or row.tracking_record_id != record.id:
            raise TrackingNotFoundError(f"Assessment '{assessment_id}' not found.")

        now = datetime.now(UTC)
        if req.status is not None:
            row.status = req.status
        if req.due_at is not None:
            row.due_at = req.due_at
        if req.submitted_at is not None:
            row.submitted_at = req.submitted_at
        elif req.status in {"submitted", "completed"} and not row.submitted_at:
            row.submitted_at = now
        if req.notes is not None:
            row.notes = req.notes

        if row.status in {"submitted", "completed", "cancelled"}:
            att = (
                await session.execute(
                    select(TrackingAttentionItemModel).where(
                        TrackingAttentionItemModel.dedup_key == f"assessment_due:{row.id}"
                    )
                )
            ).scalar_one_or_none()
            if att and att.status == "open":
                att.status = "resolved"
                att.resolved_at = now

        if row.status in {"submitted", "completed"}:
            await tracking_event_ledger.append_event(
                session,
                tracking_record_id=record.id,
                event_type=EventType.RECRUITMENT_TRACKING_ASSESSMENT_RECORDED,
                source_kind="user_manual",
                provenance=StatusProvenance.USER_REPORTED.value,
                actor="user",
                source_ref=f"assessment_update:{row.id}:{row.status}",
                event_timestamp=row.submitted_at or now,
                employer_stage_after=EmployerRecruitmentStage.ASSESSMENT_COMPLETED.value,
                payload={"assessment_id": row.id, "status": row.status},
            )
            await tracking_projection_engine.rebuild_projection(session, record.id)
        await session.flush()
        return self._assessment_dict(row)

    # ------------------------------------------------------------------
    # Interview Rounds
    # ------------------------------------------------------------------
    async def record_interview(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        req: InterviewRoundCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        now = datetime.now(UTC)
        row = TrackingInterviewRoundModel(
            tracking_record_id=record.id,
            round_number=req.round_number,
            round_type=req.round_type,
            title=req.title,
            status=req.status,
            scheduled_at=req.scheduled_at,
            timezone=req.timezone,
            duration_minutes=req.duration_minutes,
            location_or_link=req.location_or_link,
            interviewer_names_json=req.interviewer_names,
            preparation_package_ref=req.preparation_package_ref,
            provenance=StatusProvenance.USER_REPORTED.value,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        await session.flush()

        if req.round_type in {"final_round", "onsite"}:
            stage_after = EmployerRecruitmentStage.FINAL_ROUND.value
        elif req.status == "completed":
            stage_after = EmployerRecruitmentStage.INTERVIEW_COMPLETED.value
        elif req.status == "scheduled" or req.scheduled_at:
            stage_after = EmployerRecruitmentStage.INTERVIEW_IN_PROGRESS.value
        else:
            stage_after = EmployerRecruitmentStage.INTERVIEW_INVITED.value

        await tracking_event_ledger.append_event(
            session,
            tracking_record_id=record.id,
            event_type=EventType.RECRUITMENT_TRACKING_INTERVIEW_RECORDED,
            source_kind="user_manual",
            provenance=StatusProvenance.USER_REPORTED.value,
            actor="user",
            source_ref=f"interview:{row.id}",
            event_timestamp=req.scheduled_at or now,
            employer_stage_after=stage_after,
            payload={
                "round_number": req.round_number,
                "round_type": req.round_type,
                "title": req.title,
                "scheduled_at": req.scheduled_at.isoformat() if req.scheduled_at else None,
            },
        )
        await tracking_projection_engine.rebuild_projection(session, record.id)
        return self._interview_dict(row)

    async def update_interview(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        interview_id: str,
        req: InterviewRoundUpdateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        row = await session.get(TrackingInterviewRoundModel, interview_id)
        if not row or row.tracking_record_id != record.id:
            raise TrackingNotFoundError(f"Interview '{interview_id}' not found.")

        now = datetime.now(UTC)
        if req.status is not None:
            row.status = req.status
        if req.scheduled_at is not None:
            row.scheduled_at = req.scheduled_at
        if req.location_or_link is not None:
            row.location_or_link = req.location_or_link
        if req.outcome_feedback is not None:
            row.outcome_feedback = req.outcome_feedback

        if req.status == "completed":
            await tracking_event_ledger.append_event(
                session,
                tracking_record_id=record.id,
                event_type=EventType.RECRUITMENT_TRACKING_INTERVIEW_RECORDED,
                source_kind="user_manual",
                provenance=StatusProvenance.USER_REPORTED.value,
                actor="user",
                source_ref=f"interview_complete:{row.id}",
                event_timestamp=now,
                employer_stage_after=EmployerRecruitmentStage.INTERVIEW_COMPLETED.value,
                payload={"interview_id": row.id, "feedback": req.outcome_feedback},
            )
            await tracking_projection_engine.rebuild_projection(session, record.id)
        await session.flush()
        return self._interview_dict(row)

    # ------------------------------------------------------------------
    # Offers & Strict Distinction Between OfferAccepted and HiredConfirmed
    # ------------------------------------------------------------------
    async def record_offer(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        req: OfferCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        now = datetime.now(UTC)
        received_at = req.received_at or now
        row = TrackingOfferModel(
            tracking_record_id=record.id,
            offer_status=req.offer_status,
            base_salary=req.base_salary,
            currency=req.currency,
            pay_period=req.pay_period,
            bonus_summary=req.bonus_summary,
            equity_summary=req.equity_summary,
            benefits_summary=req.benefits_summary,
            work_arrangement=req.work_arrangement,
            location=req.location,
            start_date=req.start_date,
            response_deadline=req.response_deadline,
            received_at=received_at,
            provenance=StatusProvenance.USER_REPORTED.value,
            notes=req.notes,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        await session.flush()

        await tracking_event_ledger.append_event(
            session,
            tracking_record_id=record.id,
            event_type=EventType.RECRUITMENT_TRACKING_OFFER_RECORDED,
            source_kind="user_manual",
            provenance=StatusProvenance.USER_REPORTED.value,
            evidence_quality=EvidenceQuality.HIGH.value,
            actor="user",
            source_ref=f"offer:{row.id}",
            event_timestamp=received_at,
            employer_stage_after=EmployerRecruitmentStage.OFFER_EXTENDED.value,
            outcome_after=ApplicationOutcome.OFFER_RECEIVED.value,
            payload={
                "base_salary": req.base_salary,
                "currency": req.currency,
                "response_deadline": req.response_deadline.isoformat() if req.response_deadline else None,
            },
        )
        await tracking_projection_engine.rebuild_projection(session, record.id)

        if req.response_deadline:
            dl = req.response_deadline if req.response_deadline.tzinfo else req.response_deadline.replace(tzinfo=UTC)
            if dl <= now + timedelta(days=5):
                dedup = f"offer_deadline:{row.id}"
                if not (
                    await session.execute(
                        select(TrackingAttentionItemModel).where(TrackingAttentionItemModel.dedup_key == dedup)
                    )
                ).scalar_one_or_none():
                    session.add(
                        TrackingAttentionItemModel(
                            tracking_record_id=record.id,
                            category=AttentionCategory.OFFER_EXPIRING.value,
                            priority="urgent",
                            title=f"Offer decision deadline approaching: {record.employer_name}",
                            reason=f"Offer response deadline is {dl.isoformat()}.",
                            recommended_action="Review offer terms and explicitly accept or decline.",
                            status="open",
                            dedup_key=dedup,
                            due_at=dl,
                        )
                    )
        await session.flush()
        return self._offer_dict(row)

    async def apply_offer_decision(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        offer_id: str,
        req: OfferDecisionRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        offer = await session.get(TrackingOfferModel, offer_id)
        if not offer or offer.tracking_record_id != record.id:
            raise TrackingNotFoundError(f"Offer '{offer_id}' not found.")

        dec = req.decision.strip().lower()
        now = req.decided_at or datetime.now(UTC)

        outcome_after: Optional[str] = None
        if dec == "accepted":
            # Strictly OfferAccepted — NEVER auto-mark HiredConfirmed!
            offer.offer_status = "accepted"
            offer.decided_at = now
            outcome_after = ApplicationOutcome.OFFER_ACCEPTED.value
        elif dec == "confirm_hired":
            if offer.offer_status not in {"accepted", "pending_decision"}:
                raise InvalidStateTransitionError("Cannot confirm hire for declined/expired offer.")
            offer.offer_status = "accepted"
            offer.hired_confirmed_at = now
            if not offer.decided_at:
                offer.decided_at = now
            outcome_after = ApplicationOutcome.HIRED_CONFIRMED.value
        elif dec == "declined":
            offer.offer_status = "declined"
            offer.decided_at = now
            outcome_after = ApplicationOutcome.OFFER_DECLINED.value
        elif dec in {"negotiating", "expired", "rescinded"}:
            offer.offer_status = dec
            if dec in {"expired", "rescinded"}:
                outcome_after = ApplicationOutcome.EXPIRED_NO_OUTCOME.value
        else:
            raise InvalidStateTransitionError(f"Unsupported offer decision '{req.decision}'.")

        if req.notes:
            offer.notes = (offer.notes + "\n" + req.notes).strip() if offer.notes else req.notes

        if outcome_after:
            await tracking_event_ledger.append_event(
                session,
                tracking_record_id=record.id,
                event_type=EventType.RECRUITMENT_TRACKING_OUTCOME_UPDATED,
                source_kind="user_manual",
                provenance=StatusProvenance.USER_CONFIRMED.value,
                evidence_quality=EvidenceQuality.HIGH.value,
                actor=req.actor,
                source_ref=f"offer_decision:{offer.id}:{dec}",
                event_timestamp=now,
                outcome_after=outcome_after,
                payload={"decision": dec, "notes": req.notes},
            )
            await tracking_projection_engine.rebuild_projection(session, record.id)

        att = (
            await session.execute(
                select(TrackingAttentionItemModel).where(
                    TrackingAttentionItemModel.dedup_key == f"offer_deadline:{offer.id}"
                )
            )
        ).scalar_one_or_none()
        if att and att.status == "open" and dec in {"accepted", "confirm_hired", "declined", "expired", "rescinded"}:
            att.status = "resolved"
            att.resolved_at = now

        await session.flush()
        return self._offer_dict(offer)

    # ------------------------------------------------------------------
    # Withdrawals
    # ------------------------------------------------------------------
    async def record_withdrawal(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        req: WithdrawalRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        now = req.withdrawn_at or datetime.now(UTC)
        w = TrackingWithdrawalModel(
            tracking_record_id=record.id,
            reason_code=req.reason_code,
            reason_detail=req.reason_detail,
            confirmation_observed=req.confirmation_observed,
            provenance=StatusProvenance.USER_CONFIRMED.value,
            actor=req.actor,
            withdrawn_at=now,
        )
        session.add(w)
        await session.flush()

        await tracking_event_ledger.append_event(
            session,
            tracking_record_id=record.id,
            event_type=EventType.RECRUITMENT_TRACKING_WITHDRAWAL_RECORDED,
            source_kind="user_manual",
            provenance=StatusProvenance.USER_CONFIRMED.value,
            evidence_quality=EvidenceQuality.HIGH.value,
            actor=req.actor,
            source_ref=f"withdrawal:{w.id}",
            event_timestamp=now,
            employer_stage_after=EmployerRecruitmentStage.CLOSED_WITHDRAWN.value,
            outcome_after=ApplicationOutcome.WITHDRAWN_BY_APPLICANT.value,
            payload={"reason_code": req.reason_code, "reason_detail": req.reason_detail},
        )
        await tracking_projection_engine.rebuild_projection(session, record.id)
        return self._withdrawal_dict(w)

    # ------------------------------------------------------------------
    # Notes & Tags
    # ------------------------------------------------------------------
    async def add_note(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        req: NoteCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        note = TrackingNoteModel(
            tracking_record_id=record.id,
            note_type=req.note_type,
            content=req.content,
            author=req.author,
            is_pinned=req.is_pinned,
        )
        session.add(note)
        await session.flush()
        return self._note_dict(note)

    async def assign_tag(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        req: TagAssignRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        tag_name = req.tag_name.strip().lower()
        tag = (
            await session.execute(select(TrackingTagModel).where(TrackingTagModel.name == tag_name))
        ).scalar_one_or_none()
        if not tag:
            tag = TrackingTagModel(name=tag_name, color=req.color)
            session.add(tag)
            await session.flush()

        existing = (
            await session.execute(
                select(TrackingTagLinkModel).where(
                    TrackingTagLinkModel.tracking_record_id == record.id,
                    TrackingTagLinkModel.tag_id == tag.id,
                )
            )
        ).scalar_one_or_none()
        if not existing:
            session.add(TrackingTagLinkModel(tracking_record_id=record.id, tag_id=tag.id))
            await session.flush()
        return {"id": tag.id, "name": tag.name, "color": tag.color}

    # ------------------------------------------------------------------
    # Serializers
    # ------------------------------------------------------------------
    def _response_dict(self, r: TrackingEmployerResponseModel) -> dict[str, Any]:
        return {
            "id": r.id,
            "tracking_record_id": r.tracking_record_id,
            "response_type": r.response_type,
            "channel": r.channel,
            "sender_name": r.sender_name,
            "sender_role": r.sender_role,
            "summary": r.summary,
            "raw_reference": r.raw_reference,
            "provenance": r.provenance,
            "evidence_quality": r.evidence_quality,
            "responded_at": r.responded_at.isoformat() if r.responded_at else None,
            "requires_action": r.requires_action,
            "action_deadline": r.action_deadline.isoformat() if r.action_deadline else None,
        }

    def _assessment_dict(self, a: TrackingAssessmentModel) -> dict[str, Any]:
        return {
            "id": a.id,
            "tracking_record_id": a.tracking_record_id,
            "title": a.title,
            "assessment_type": a.assessment_type,
            "platform": a.platform,
            "invitation_url": a.invitation_url,
            "status": a.status,
            "due_at": a.due_at.isoformat() if a.due_at else None,
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            "duration_minutes": a.duration_minutes,
            "provenance": a.provenance,
            "notes": a.notes,
        }

    def _interview_dict(self, iv: TrackingInterviewRoundModel) -> dict[str, Any]:
        return {
            "id": iv.id,
            "tracking_record_id": iv.tracking_record_id,
            "round_number": iv.round_number,
            "round_type": iv.round_type,
            "title": iv.title,
            "status": iv.status,
            "scheduled_at": iv.scheduled_at.isoformat() if iv.scheduled_at else None,
            "timezone": iv.timezone,
            "duration_minutes": iv.duration_minutes,
            "location_or_link": iv.location_or_link,
            "interviewer_names": iv.interviewer_names_json or [],
            "preparation_package_ref": iv.preparation_package_ref,
            "outcome_feedback": iv.outcome_feedback,
            "provenance": iv.provenance,
        }

    def _offer_dict(self, o: TrackingOfferModel) -> dict[str, Any]:
        return {
            "id": o.id,
            "tracking_record_id": o.tracking_record_id,
            "offer_status": o.offer_status,
            "base_salary": o.base_salary,
            "currency": o.currency,
            "pay_period": o.pay_period,
            "bonus_summary": o.bonus_summary,
            "equity_summary": o.equity_summary,
            "benefits_summary": o.benefits_summary,
            "work_arrangement": o.work_arrangement,
            "location": o.location,
            "start_date": o.start_date.isoformat() if o.start_date else None,
            "response_deadline": o.response_deadline.isoformat() if o.response_deadline else None,
            "received_at": o.received_at.isoformat() if o.received_at else None,
            "decided_at": o.decided_at.isoformat() if o.decided_at else None,
            "hired_confirmed_at": o.hired_confirmed_at.isoformat() if o.hired_confirmed_at else None,
            "provenance": o.provenance,
            "notes": o.notes,
        }

    def _withdrawal_dict(self, w: TrackingWithdrawalModel) -> dict[str, Any]:
        return {
            "id": w.id,
            "tracking_record_id": w.tracking_record_id,
            "reason_code": w.reason_code,
            "reason_detail": w.reason_detail,
            "confirmation_observed": w.confirmation_observed,
            "provenance": w.provenance,
            "actor": w.actor,
            "withdrawn_at": w.withdrawn_at.isoformat() if w.withdrawn_at else None,
        }

    def _note_dict(self, n: TrackingNoteModel) -> dict[str, Any]:
        return {
            "id": n.id,
            "tracking_record_id": n.tracking_record_id,
            "note_type": n.note_type,
            "content": n.content,
            "author": n.author,
            "is_pinned": n.is_pinned,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }


outcomes_lifecycle_manager = OutcomesLifecycleManager()
