"""Append-only event ledger and audited compensating corrections for Stage 35 Tracking."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    RecruitmentApplicationTrackingRecordModel,
    TrackingAuditEventModel,
    TrackingEventCorrectionModel,
    TrackingEventModel,
)
from app.recruitment.applications.tracking.contracts import TrackingEventSchema
from app.recruitment.applications.tracking.errors import TrackingNotFoundError, TrackingValidationError
from app.schemas.events import EventEnvelope


def _compute_checksum(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class TrackingEventLedger:
    """Append-only immutable event store for Stage 35 tracking."""

    async def publish_bus_event(self, event_type: str, payload: dict[str, Any]) -> None:
        try:
            from app.services.service_container import get_container

            container = get_container()
            if getattr(container, "event_bus", None):
                await container.event_bus.publish(
                    EventEnvelope(
                        event_type=event_type,
                        source="stage35_application_tracking",
                        payload=payload,
                    )
                )
        except Exception:
            pass

    async def record_audit(
        self,
        session: AsyncSession,
        *,
        event_type: str,
        message: str,
        tracking_record_id: Optional[str] = None,
        actor: str = "system",
        severity: str = "info",
        details: Optional[dict[str, Any]] = None,
    ) -> TrackingAuditEventModel:
        audit = TrackingAuditEventModel(
            tracking_record_id=tracking_record_id,
            event_type=event_type,
            actor=actor,
            severity=severity,
            message=message,
            details_json=details or {},
            created_at=datetime.now(UTC),
        )
        session.add(audit)
        await session.flush()
        return audit

    async def append_event(
        self,
        session: AsyncSession,
        *,
        tracking_record_id: str,
        event_type: str,
        source_kind: str,
        provenance: str,
        evidence_quality: str = "medium",
        actor: str = "system",
        source_ref: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        event_timestamp: Optional[datetime] = None,
        operational_state_after: Optional[str] = None,
        employer_stage_after: Optional[str] = None,
        outcome_after: Optional[str] = None,
        job_posting_status_after: Optional[str] = None,
        payload: Optional[dict[str, Any]] = None,
        evidence: Optional[dict[str, Any]] = None,
    ) -> tuple[TrackingEventModel, bool]:
        """Appends an immutable event. Returns `(event, created)` honoring idempotency keys."""
        if idempotency_key:
            existing = (
                await session.execute(
                    select(TrackingEventModel).where(TrackingEventModel.idempotency_key == idempotency_key)
                )
            ).scalar_one_or_none()
            if existing:
                return existing, False

        max_seq_res = await session.execute(
            select(func.max(TrackingEventModel.sequence_number)).where(
                TrackingEventModel.tracking_record_id == tracking_record_id
            )
        )
        next_seq = (max_seq_res.scalar_one_or_none() or 0) + 1
        now = datetime.now(UTC)
        ev_ts = event_timestamp or now
        payload_data = payload or {}
        evidence_data = evidence or {}
        checksum = _compute_checksum(
            {
                "tracking_record_id": tracking_record_id,
                "sequence_number": next_seq,
                "event_type": event_type,
                "source_kind": source_kind,
                "provenance": provenance,
                "event_timestamp": ev_ts.isoformat(),
                "operational_state_after": operational_state_after,
                "employer_stage_after": employer_stage_after,
                "outcome_after": outcome_after,
                "job_posting_status_after": job_posting_status_after,
                "payload": payload_data,
            }
        )

        event = TrackingEventModel(
            tracking_record_id=tracking_record_id,
            sequence_number=next_seq,
            event_type=event_type,
            idempotency_key=idempotency_key,
            event_timestamp=ev_ts,
            ingested_at=now,
            source_kind=source_kind,
            source_ref=source_ref,
            provenance=provenance,
            evidence_quality=evidence_quality,
            actor=actor,
            operational_state_after=operational_state_after,
            employer_stage_after=employer_stage_after,
            outcome_after=outcome_after,
            job_posting_status_after=job_posting_status_after,
            payload_json=payload_data,
            evidence_json=evidence_data,
            checksum=checksum,
        )
        session.add(event)
        await session.flush()

        await self.publish_bus_event(
            event_type,
            {
                "tracking_record_id": tracking_record_id,
                "event_id": event.id,
                "sequence_number": next_seq,
                "source_kind": source_kind,
                "provenance": provenance,
            },
        )
        return event, True

    async def apply_correction(
        self,
        session: AsyncSession,
        *,
        tracking_record_id: str,
        target_event_id: str,
        correction_type: str,
        reason: str,
        actor: str = "user",
        corrected_operational_state: Optional[str] = None,
        corrected_employer_stage: Optional[str] = None,
        corrected_outcome: Optional[str] = None,
        resolve_conflict: bool = False,
    ) -> TrackingEventCorrectionModel:
        if not reason.strip():
            raise TrackingValidationError("A correction reason is required.")

        record = await session.get(RecruitmentApplicationTrackingRecordModel, tracking_record_id)
        if not record:
            raise TrackingNotFoundError(f"Tracking record '{tracking_record_id}' not found.")

        target_event = await session.get(TrackingEventModel, target_event_id)
        if not target_event or target_event.tracking_record_id != tracking_record_id:
            raise TrackingNotFoundError(f"Target event '{target_event_id}' not found on record.")

        prev_vals = {
            "operational_state": target_event.operational_state_after,
            "employer_stage": target_event.employer_stage_after,
            "application_outcome": target_event.outcome_after,
        }
        new_vals: dict[str, Any] = {}
        if corrected_operational_state:
            new_vals["operational_state"] = corrected_operational_state
        if corrected_employer_stage:
            new_vals["employer_stage"] = corrected_employer_stage
        if corrected_outcome:
            new_vals["application_outcome"] = corrected_outcome
        if resolve_conflict:
            new_vals["resolve_conflict"] = True

        comp_event, _ = await self.append_event(
            session,
            tracking_record_id=tracking_record_id,
            event_type="recruitment.tracking.correction_applied",
            source_kind="system_audit",
            provenance="correction_applied",
            evidence_quality="high",
            actor=actor,
            source_ref=f"correction_for:{target_event_id}",
            payload={
                "target_event_id": target_event_id,
                "correction_type": correction_type,
                "reason": reason,
                "corrected_values": new_vals,
            },
        )

        corr = TrackingEventCorrectionModel(
            tracking_record_id=tracking_record_id,
            target_event_id=target_event_id,
            compensating_event_id=comp_event.id,
            correction_type=correction_type,
            reason=reason,
            actor=actor,
            previous_values_json=prev_vals,
            corrected_values_json=new_vals,
            created_at=datetime.now(UTC),
        )
        session.add(corr)
        await session.flush()

        await self.record_audit(
            session,
            event_type="recruitment.tracking.correction_applied",
            tracking_record_id=tracking_record_id,
            actor=actor,
            message=f"Applied {correction_type} correction on event {target_event_id}: {reason}",
            details={"correction_id": corr.id, "target_event_id": target_event_id},
        )
        return corr

    async def list_events(self, session: AsyncSession, tracking_record_id: str) -> list[TrackingEventSchema]:
        res = await session.execute(
            select(TrackingEventModel)
            .where(TrackingEventModel.tracking_record_id == tracking_record_id)
            .order_by(TrackingEventModel.event_timestamp.asc(), TrackingEventModel.sequence_number.asc())
        )
        events = list(res.scalars().all())
        return [self.to_schema(ev) for ev in events]

    def to_schema(self, ev: TrackingEventModel) -> TrackingEventSchema:
        return TrackingEventSchema(
            id=ev.id,
            tracking_record_id=ev.tracking_record_id,
            sequence_number=ev.sequence_number,
            event_type=ev.event_type,
            idempotency_key=ev.idempotency_key,
            event_timestamp=ev.event_timestamp,
            ingested_at=ev.ingested_at,
            source_kind=ev.source_kind,
            source_ref=ev.source_ref,
            provenance=ev.provenance,
            evidence_quality=ev.evidence_quality,
            actor=ev.actor,
            operational_state_after=ev.operational_state_after,
            employer_stage_after=ev.employer_stage_after,
            outcome_after=ev.outcome_after,
            job_posting_status_after=ev.job_posting_status_after,
            payload=ev.payload_json or {},
            evidence=ev.evidence_json or {},
            checksum=ev.checksum,
        )


tracking_event_ledger = TrackingEventLedger()
