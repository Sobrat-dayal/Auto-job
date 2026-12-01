"""Deterministic event-sourced projection & stage history rebuild engine."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    RecruitmentApplicationTrackingRecordModel,
    TrackingAttentionItemModel,
    TrackingEventCorrectionModel,
    TrackingEventModel,
    TrackingProjectionModel,
    TrackingStageHistoryModel,
)
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import AttentionCategory, OperationalState
from app.recruitment.applications.tracking.errors import TrackingNotFoundError
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.states.transitions import reduce_events_to_projection


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class TrackingProjectionEngine:
    """Rebuilds materialized tracking state and stage timeline strictly from immutable events + corrections."""

    async def rebuild_projection(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        *,
        emit_event: bool = False,
    ) -> TrackingProjectionModel:
        record = await session.get(RecruitmentApplicationTrackingRecordModel, tracking_record_id)
        if not record:
            raise TrackingNotFoundError(f"Tracking record '{tracking_record_id}' not found.")

        ev_res = await session.execute(
            select(TrackingEventModel)
            .where(TrackingEventModel.tracking_record_id == tracking_record_id)
            .order_by(TrackingEventModel.sequence_number.asc())
        )
        events = list(ev_res.scalars().all())

        corr_res = await session.execute(
            select(TrackingEventCorrectionModel)
            .where(TrackingEventCorrectionModel.tracking_record_id == tracking_record_id)
            .order_by(TrackingEventCorrectionModel.created_at.asc())
        )
        corrections = list(corr_res.scalars().all())

        invalidated_ids: set[str] = set()
        corrections_by_target: dict[str, list[TrackingEventCorrectionModel]] = {}
        for c in corrections:
            if c.correction_type == "invalidate":
                invalidated_ids.add(c.target_event_id)
            else:
                corrections_by_target.setdefault(c.target_event_id, []).append(c)

        state = reduce_events_to_projection(
            events=events,
            invalidated_event_ids=invalidated_ids,
            corrections_by_target=corrections_by_target,
            initial_operational_state=record.operational_state if not events else OperationalState.SUBMITTED_CONFIRMED.value,
            initial_employer_stage=record.employer_stage if not events else "not_yet_known",
            initial_outcome=record.application_outcome if not events else "undecided",
        )

        # Update materialized fields on main record
        if events:
            record.operational_state = state.operational_state
            record.employer_stage = state.employer_stage
            record.application_outcome = state.application_outcome
            record.job_posting_status = state.job_posting_status
            record.provenance_status = state.provenance_status
            record.evidence_quality = state.evidence_quality
            record.has_status_conflict = state.has_status_conflict
            if state.submitted_at and not record.submitted_at:
                record.submitted_at = state.submitted_at
            if state.latest_employer_update_at:
                record.latest_employer_update_at = state.latest_employer_update_at
            if state.outcome_decided_at:
                record.outcome_decided_at = state.outcome_decided_at
            if state.last_event_timestamp:
                record.latest_activity_at = max(
                    _as_utc(record.latest_activity_at), _as_utc(state.last_event_timestamp)
                )

        # Upsert projection snapshot
        proj = (
            await session.execute(
                select(TrackingProjectionModel).where(
                    TrackingProjectionModel.tracking_record_id == tracking_record_id
                )
            )
        ).scalar_one_or_none()
        now = datetime.now(UTC)

        if proj is None:
            proj = TrackingProjectionModel(
                tracking_record_id=tracking_record_id,
                projection_version=1,
                operational_state=record.operational_state,
                employer_stage=record.employer_stage,
                application_outcome=record.application_outcome,
                provenance_status=record.provenance_status,
                job_posting_status=record.job_posting_status,
                conflict_details_json=state.conflicts,
                out_of_order_events_count=state.out_of_order_events_count,
                events_applied_count=state.events_applied_count,
                corrections_applied_count=len(corrections),
                last_event_id=state.last_event_id,
                rebuilt_at=now,
            )
            session.add(proj)
        else:
            proj.projection_version += 1
            proj.operational_state = record.operational_state
            proj.employer_stage = record.employer_stage
            proj.application_outcome = record.application_outcome
            proj.provenance_status = record.provenance_status
            proj.job_posting_status = record.job_posting_status
            proj.conflict_details_json = state.conflicts
            proj.out_of_order_events_count = state.out_of_order_events_count
            proj.events_applied_count = state.events_applied_count
            proj.corrections_applied_count = len(corrections)
            proj.last_event_id = state.last_event_id
            proj.rebuilt_at = now
        record.projection_version = proj.projection_version

        # Rebuild stage history cleanly from chronological transitions
        await session.execute(
            delete(TrackingStageHistoryModel).where(
                TrackingStageHistoryModel.tracking_record_id == tracking_record_id
            )
        )
        for t in state.stage_transitions:
            session.add(
                TrackingStageHistoryModel(
                    tracking_record_id=tracking_record_id,
                    dimension=t["dimension"],
                    from_value=t["from_value"],
                    to_value=t["to_value"],
                    provenance=t["provenance"],
                    source_event_id=t["source_event_id"],
                    is_conflict_flagged=bool(t["is_conflict_flagged"]),
                    effective_at=t["effective_at"],
                    recorded_at=now,
                    notes="Rebuilt from immutable event ledger" if emit_event else None,
                )
            )

        # Auto-raise attention item if a status conflict was surfaced
        if state.has_status_conflict:
            dedup = f"conflict:{tracking_record_id}"
            existing_att = (
                await session.execute(
                    select(TrackingAttentionItemModel).where(TrackingAttentionItemModel.dedup_key == dedup)
                )
            ).scalar_one_or_none()
            if not existing_att:
                session.add(
                    TrackingAttentionItemModel(
                        tracking_record_id=tracking_record_id,
                        category=AttentionCategory.STATUS_CONFLICT.value,
                        priority="high",
                        title=f"Conflicting status signals for {record.employer_name} — {record.job_title}",
                        reason="Conflicting updates were observed across different sources without explicit resolution.",
                        recommended_action="Review event timeline and apply conflict resolution.",
                        status="open",
                        dedup_key=dedup,
                    )
                )
            elif existing_att.status == "resolved":
                existing_att.status = "open"
                existing_att.resolved_at = None
        else:
            # Close conflict attention item if resolved
            dedup = f"conflict:{tracking_record_id}"
            existing_att = (
                await session.execute(
                    select(TrackingAttentionItemModel).where(TrackingAttentionItemModel.dedup_key == dedup)
                )
            ).scalar_one_or_none()
            if existing_att and existing_att.status == "open":
                existing_att.status = "resolved"
                existing_att.resolved_at = now
                existing_att.resolved_by = "projection_resolver"

        await session.flush()

        if emit_event:
            await tracking_event_ledger.publish_bus_event(
                EventType.RECRUITMENT_TRACKING_PROJECTION_REBUILT,
                {
                    "tracking_record_id": tracking_record_id,
                    "projection_version": proj.projection_version,
                    "events_applied": proj.events_applied_count,
                },
            )
        return proj

    async def rebuild_all_projections(self, session: AsyncSession) -> int:
        res = await session.execute(select(RecruitmentApplicationTrackingRecordModel.id))
        ids = [row[0] for row in res.all()]
        for rid in ids:
            await self.rebuild_projection(session, rid, emit_event=False)
        return len(ids)

    def projection_to_dict(self, proj: TrackingProjectionModel | None) -> dict[str, Any]:
        if not proj:
            return {}
        return {
            "id": proj.id,
            "tracking_record_id": proj.tracking_record_id,
            "projection_version": proj.projection_version,
            "operational_state": proj.operational_state,
            "employer_stage": proj.employer_stage,
            "application_outcome": proj.application_outcome,
            "provenance_status": proj.provenance_status,
            "job_posting_status": proj.job_posting_status,
            "conflict_details": proj.conflict_details_json or [],
            "out_of_order_events_count": proj.out_of_order_events_count,
            "events_applied_count": proj.events_applied_count,
            "corrections_applied_count": proj.corrections_applied_count,
            "last_event_id": proj.last_event_id,
            "rebuilt_at": proj.rebuilt_at.isoformat() if proj.rebuilt_at else None,
        }


tracking_projection_engine = TrackingProjectionEngine()
