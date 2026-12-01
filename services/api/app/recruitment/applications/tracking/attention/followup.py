"""Follow-up queue & reminder manager enforcing strict eligibility and zero outbound sending in Stage 35."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    CanonicalEmployerModel,
    RecruitmentApplicationTrackingRecordModel,
    TrackingFollowUpQueueModel,
    TrackingReminderModel,
    TrackingSettingsModel,
)
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import (
    ApplicationOutcome,
    FollowUpActionRequest,
    FollowUpEligibilityState,
    OperationalState,
    ReminderCreateRequest,
)
from app.recruitment.applications.tracking.errors import FollowUpProhibitedError, TrackingNotFoundError
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.records.registry import tracking_record_registry


class FollowUpQueueManager:
    """Evaluates follow-up eligibility cleanly and strictly blocks contact for closed/DNC applications."""

    def evaluate_eligibility(
        self,
        record: RecruitmentApplicationTrackingRecordModel,
        *,
        employer_do_not_contact: bool = False,
        wait_days: int = 7,
        cooldown_days: int = 7,
        prior_followups: list[TrackingFollowUpQueueModel] | None = None,
    ) -> tuple[FollowUpEligibilityState, str]:
        if record.do_not_contact or employer_do_not_contact:
            return (
                FollowUpEligibilityState.INELIGIBLE_DO_NOT_CONTACT,
                "Employer or tracking record has Do Not Contact enabled.",
            )
        if record.application_outcome == ApplicationOutcome.REJECTED.value:
            return (
                FollowUpEligibilityState.INELIGIBLE_ALREADY_REJECTED,
                "Follow-up blocked: application is Rejected.",
            )
        if record.application_outcome == ApplicationOutcome.WITHDRAWN_BY_APPLICANT.value:
            return (
                FollowUpEligibilityState.INELIGIBLE_WITHDRAWN,
                "Follow-up blocked: application was Withdrawn by applicant.",
            )
        if record.application_outcome in {
            ApplicationOutcome.OFFER_ACCEPTED.value,
            ApplicationOutcome.HIRED_CONFIRMED.value,
        }:
            return (
                FollowUpEligibilityState.INELIGIBLE_OFFER_ACCEPTED_OR_HIRED,
                "Follow-up blocked: offer is accepted / hire confirmed.",
            )
        if record.operational_state != OperationalState.SUBMITTED_CONFIRMED.value:
            return (
                FollowUpEligibilityState.INELIGIBLE_OUTCOME_UNKNOWN,
                "Follow-up blocked: submission is not confirmed.",
            )

        now = datetime.now(UTC)
        history = prior_followups or []
        for item in history:
            if item.completed_at:
                comp = item.completed_at if item.completed_at.tzinfo else item.completed_at.replace(tzinfo=UTC)
                if now - comp < timedelta(days=cooldown_days):
                    return (
                        FollowUpEligibilityState.INELIGIBLE_COOLDOWN_ACTIVE,
                        f"Cooldown active for {cooldown_days} days after recent follow-up.",
                    )

        return (
            FollowUpEligibilityState.ELIGIBLE_USER_REVIEW_REQUIRED,
            "Eligible for manual follow-up review (outbound automated sending not active in Stage 35).",
        )

    async def refresh_follow_up_queue(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        settings = await session.get(TrackingSettingsModel, "default")
        wait_days = settings.default_follow_up_days if settings else 7

        stmt = select(RecruitmentApplicationTrackingRecordModel).where(
            RecruitmentApplicationTrackingRecordModel.is_duplicate_superseded.is_(False),
            RecruitmentApplicationTrackingRecordModel.is_archived.is_(False),
        )
        if applicant_profile_id:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.applicant_profile_id == applicant_profile_id
            )
        records = list((await session.execute(stmt)).scalars().all())
        now = datetime.now(UTC)

        for rec in records:
            employer_dnc = False
            if rec.employer_id:
                emp = await session.get(CanonicalEmployerModel, rec.employer_id)
                if emp and getattr(emp, "do_not_contact", False):
                    employer_dnc = True

            prior = list(
                (
                    await session.execute(
                        select(TrackingFollowUpQueueModel).where(
                            TrackingFollowUpQueueModel.tracking_record_id == rec.id
                        )
                    )
                )
                .scalars()
                .all()
            )

            elig, reason = self.evaluate_eligibility(
                rec,
                employer_do_not_contact=employer_dnc,
                wait_days=wait_days,
                prior_followups=prior,
            )

            # Cancel/mark ineligible any open queued follow-ups if record is no longer eligible
            if not elig.value.startswith("eligible_"):
                for item in prior:
                    if item.queue_status == "queued":
                        item.eligibility_state = elig.value
                        item.queue_status = "cancelled"
                        item.reason = reason
                continue

            # Only auto-queue when submitted_at >= wait_days ago and not already queued
            if rec.submitted_at:
                sub_ts = rec.submitted_at if rec.submitted_at.tzinfo else rec.submitted_at.replace(tzinfo=UTC)
                if now - sub_ts >= timedelta(days=wait_days) and not any(
                    i.queue_status in {"queued", "snoozed"} for i in prior
                ):
                    draft = (
                        f"Hello {rec.employer_name} Hiring Team,\n\n"
                        f"I submitted my application for the {rec.job_title} role on {sub_ts.strftime('%Y-%m-%d')} "
                        f"and wanted to politely confirm any next steps in your review timeline.\n\nBest regards"
                    )
                    q_item = TrackingFollowUpQueueModel(
                        tracking_record_id=rec.id,
                        eligibility_state=elig.value,
                        queue_status="queued",
                        reason=reason,
                        suggested_message_draft=draft,
                        due_at=now,
                        outbound_sending_supported=False,
                    )
                    session.add(q_item)
                    await session.flush()
                    await tracking_event_ledger.publish_bus_event(
                        EventType.RECRUITMENT_TRACKING_FOLLOWUP_QUEUED,
                        {"followup_id": q_item.id, "tracking_record_id": rec.id},
                    )

        await session.flush()
        return await self.list_follow_ups(session, applicant_profile_id=applicant_profile_id)

    async def request_manual_follow_up(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Explicitly queues a draft follow-up after verifying strict eligibility (never sends email)."""
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        prior = list(
            (
                await session.execute(
                    select(TrackingFollowUpQueueModel).where(
                        TrackingFollowUpQueueModel.tracking_record_id == record.id
                    )
                )
            )
            .scalars()
            .all()
        )
        elig, reason = self.evaluate_eligibility(record, prior_followups=prior)
        if not elig.value.startswith("eligible_"):
            raise FollowUpProhibitedError(reason, error_code=elig.value.upper())

        now = datetime.now(UTC)
        q_item = TrackingFollowUpQueueModel(
            tracking_record_id=record.id,
            eligibility_state=elig.value,
            queue_status="queued",
            reason=reason,
            suggested_message_draft=(
                f"Hello {record.employer_name} Hiring Team, following up on my {record.job_title} application."
            ),
            due_at=now,
            outbound_sending_supported=False,
        )
        session.add(q_item)
        await session.flush()
        return self._followup_dict(q_item)

    async def apply_follow_up_action(
        self,
        session: AsyncSession,
        follow_up_id: str,
        req: FollowUpActionRequest,
    ) -> dict[str, Any]:
        row = await session.get(TrackingFollowUpQueueModel, follow_up_id)
        if not row:
            raise TrackingNotFoundError(f"Follow-up item '{follow_up_id}' not found.")
        now = datetime.now(UTC)
        act = req.action.strip().lower()
        if act == "complete":
            row.queue_status = "completed"
            row.eligibility_state = FollowUpEligibilityState.COMPLETED.value
            row.completed_at = now
        elif act == "snooze":
            row.queue_status = "snoozed"
            row.eligibility_state = FollowUpEligibilityState.SNOOZED.value
            row.snoozed_until = now + timedelta(days=req.snooze_days)
        elif act == "cancel":
            row.queue_status = "cancelled"
        elif act == "mark_draft_reviewed":
            row.eligibility_state = FollowUpEligibilityState.ELIGIBLE_READY.value
        else:
            raise TrackingNotFoundError(f"Unsupported follow-up action '{req.action}'.")
        await session.flush()
        return self._followup_dict(row)

    async def list_follow_ups(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        rows = list(
            (await session.execute(select(TrackingFollowUpQueueModel).order_by(desc(TrackingFollowUpQueueModel.created_at))))
            .scalars()
            .all()
        )
        if applicant_profile_id:
            rec_ids = set(
                (
                    await session.execute(
                        select(RecruitmentApplicationTrackingRecordModel.id).where(
                            RecruitmentApplicationTrackingRecordModel.applicant_profile_id == applicant_profile_id
                        )
                    )
                )
                .scalars()
                .all()
            )
            rows = [r for r in rows if r.tracking_record_id in rec_ids]
        return [self._followup_dict(r) for r in rows]

    async def create_reminder(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        req: ReminderCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        rem = TrackingReminderModel(
            tracking_record_id=record.id,
            reminder_type=req.reminder_type,
            title=req.title,
            due_at=req.due_at,
            notes=req.notes,
        )
        session.add(rem)
        await session.flush()
        return {
            "id": rem.id,
            "tracking_record_id": rem.tracking_record_id,
            "reminder_type": rem.reminder_type,
            "title": rem.title,
            "due_at": rem.due_at.isoformat() if rem.due_at else None,
            "status": rem.status,
            "notes": rem.notes,
        }

    def _followup_dict(self, f: TrackingFollowUpQueueModel) -> dict[str, Any]:
        return {
            "id": f.id,
            "tracking_record_id": f.tracking_record_id,
            "eligibility_state": f.eligibility_state,
            "queue_status": f.queue_status,
            "reason": f.reason,
            "suggested_message_draft": f.suggested_message_draft,
            "due_at": f.due_at.isoformat() if f.due_at else None,
            "snoozed_until": f.snoozed_until.isoformat() if f.snoozed_until else None,
            "completed_at": f.completed_at.isoformat() if f.completed_at else None,
            "outbound_sending_supported": False,
        }


follow_up_queue_manager = FollowUpQueueManager()
