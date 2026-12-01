"""Prioritized Needs-Attention triage queue for unresolved tracking anomalies and deadlines."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    RecruitmentApplicationTrackingRecordModel,
    TrackingAttentionItemModel,
    TrackingSettingsModel,
)
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import (
    AttentionCategory,
    EmployerRecruitmentStage,
    OperationalState,
)
from app.recruitment.applications.tracking.errors import TrackingNotFoundError
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.states.transitions import TERMINAL_OUTCOMES


class AttentionQueueManager:
    """Identifies, prioritizes, and resolves actionable tracking items without spamming notifications."""

    async def scan_and_refresh_queue(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        settings = await session.get(TrackingSettingsModel, "default")
        stale_days = settings.stale_application_days if settings else 14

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
            if rec.operational_state in {
                OperationalState.SUBMISSION_OUTCOME_UNKNOWN.value,
                OperationalState.REQUIRES_MANUAL_RECONCILIATION.value,
            }:
                await self._ensure_item(
                    session,
                    tracking_record_id=rec.id,
                    category=AttentionCategory.SUBMISSION_OUTCOME_UNKNOWN.value,
                    priority="urgent",
                    title=f"Reconcile uncertain submission: {rec.employer_name}",
                    reason="Submission outcome is uncertain; duplicate retry blocked pending verification.",
                    recommended_action="Run Stage 34 outcome reconciliation or confirm in employer portal.",
                    dedup_key=f"unknown_submission:{rec.id}",
                )

            if (
                rec.operational_state == OperationalState.SUBMITTED_CONFIRMED.value
                and rec.application_outcome not in TERMINAL_OUTCOMES
                and rec.employer_stage
                in {
                    EmployerRecruitmentStage.NOT_YET_KNOWN.value,
                    EmployerRecruitmentStage.APPLICATION_RECEIVED.value,
                }
                and rec.submitted_at
            ):
                sub_ts = rec.submitted_at if rec.submitted_at.tzinfo else rec.submitted_at.replace(tzinfo=UTC)
                if now - sub_ts >= timedelta(days=stale_days):
                    await self._ensure_item(
                        session,
                        tracking_record_id=rec.id,
                        category=AttentionCategory.STALE_APPLICATION.value,
                        priority="normal",
                        title=f"No employer update in {stale_days}+ days: {rec.employer_name}",
                        reason="Application remains Undecided with no observed response (not assumed rejected).",
                        recommended_action="Check portal status manually or review follow-up draft.",
                        dedup_key=f"stale:{rec.id}",
                    )

        return await self.list_attention_items(session, status="open", applicant_profile_id=applicant_profile_id)

    async def _ensure_item(
        self,
        session: AsyncSession,
        *,
        tracking_record_id: str,
        category: str,
        priority: str,
        title: str,
        reason: str,
        recommended_action: str,
        dedup_key: str,
    ) -> None:
        existing = (
            await session.execute(
                select(TrackingAttentionItemModel).where(TrackingAttentionItemModel.dedup_key == dedup_key)
            )
        ).scalar_one_or_none()
        if existing:
            return
        item = TrackingAttentionItemModel(
            tracking_record_id=tracking_record_id,
            category=category,
            priority=priority,
            title=title,
            reason=reason,
            recommended_action=recommended_action,
            status="open",
            dedup_key=dedup_key,
        )
        session.add(item)
        await session.flush()
        await tracking_event_ledger.publish_bus_event(
            EventType.RECRUITMENT_TRACKING_ATTENTION_RAISED,
            {"attention_id": item.id, "tracking_record_id": tracking_record_id, "category": category},
        )

    async def list_attention_items(
        self,
        session: AsyncSession,
        *,
        status: Optional[str] = "open",
        applicant_profile_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        stmt = select(TrackingAttentionItemModel)
        if status:
            stmt = stmt.where(TrackingAttentionItemModel.status == status)
        rows = list(
            (await session.execute(stmt.order_by(desc(TrackingAttentionItemModel.created_at)))).scalars().all()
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
        return [self._to_dict(r) for r in rows]

    async def resolve_item(self, session: AsyncSession, item_id: str, actor: str = "user") -> dict[str, Any]:
        row = await session.get(TrackingAttentionItemModel, item_id)
        if not row:
            raise TrackingNotFoundError(f"Attention item '{item_id}' not found.")
        row.status = "resolved"
        row.resolved_at = datetime.now(UTC)
        row.resolved_by = actor
        await session.flush()
        return self._to_dict(row)

    def _to_dict(self, r: TrackingAttentionItemModel) -> dict[str, Any]:
        return {
            "id": r.id,
            "tracking_record_id": r.tracking_record_id,
            "category": r.category,
            "priority": r.priority,
            "title": r.title,
            "reason": r.reason,
            "recommended_action": r.recommended_action,
            "status": r.status,
            "due_at": r.due_at.isoformat() if r.due_at else None,
            "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }


attention_queue_manager = AttentionQueueManager()
