"""Manual tracking record creation, audited manual updates, conflict resolution, and archive controls."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RecruitmentApplicationTrackingRecordModel
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import (
    ConflictResolutionRequest,
    EvidenceQuality,
    ManualStatusUpdateRequest,
    ManualTrackingRecordCreateRequest,
    StatusProvenance,
    TrackingOrigin,
    TrackingRecordSchema,
)
from app.recruitment.applications.tracking.errors import TrackingValidationError
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.events.projections import tracking_projection_engine
from app.recruitment.applications.tracking.records.registry import tracking_record_registry


class ManualTrackingManager:
    """Manages user-created tracking records and explicit manual status adjustments."""

    async def create_manual_record(
        self,
        session: AsyncSession,
        req: ManualTrackingRecordCreateRequest,
        *,
        origin: TrackingOrigin = TrackingOrigin.MANUAL_USER_ENTRY,
    ) -> TrackingRecordSchema:
        if not req.employer_name.strip() or not req.job_title.strip():
            raise TrackingValidationError("employer_name and job_title are required.")

        now = datetime.now(UTC)
        submitted_ts = req.submitted_at or now
        record = RecruitmentApplicationTrackingRecordModel(
            applicant_profile_id=req.applicant_profile_id,
            career_strategy_id=req.career_strategy_id,
            canonical_job_id=req.canonical_job_id,
            original_canonical_job_id=req.canonical_job_id,
            canonical_job_version="1",
            employer_id=req.employer_id,
            employer_name=req.employer_name.strip(),
            job_title=req.job_title.strip(),
            role_family=req.role_family,
            portal_id=req.portal_id,
            portal_origin=req.portal_origin,
            job_listing_url=req.job_listing_url,
            source_platform=req.source_platform or "manual",
            employer_application_id=req.employer_application_id or req.confirmation_reference,
            resume_version=req.resume_version,
            cover_letter_version=req.cover_letter_version,
            tracking_origin=origin.value,
            operational_state=req.operational_state.value,
            employer_stage=req.employer_stage.value,
            application_outcome=req.application_outcome.value,
            provenance_status=StatusProvenance.USER_REPORTED.value,
            evidence_quality=EvidenceQuality.LOW.value,
            job_posting_status="active",
            submitted_at=submitted_ts if req.operational_state.value == "submitted_confirmed" else None,
            first_observed_at=submitted_ts,
            latest_activity_at=now,
            metadata_json={"notes": req.notes} if req.notes else {},
            created_at=now,
            updated_at=now,
        )
        session.add(record)
        await session.flush()

        await tracking_record_registry.record_version(
            session, record, change_type="manual_created", actor="user"
        )
        await tracking_event_ledger.append_event(
            session,
            tracking_record_id=record.id,
            event_type=EventType.RECRUITMENT_TRACKING_RECORD_CREATED,
            source_kind="user_import" if origin == TrackingOrigin.IMPORTED_RECORD else "user_manual",
            provenance=StatusProvenance.USER_REPORTED.value,
            evidence_quality=EvidenceQuality.LOW.value,
            actor="user",
            idempotency_key=f"manual_create:{record.id}",
            event_timestamp=submitted_ts,
            operational_state_after=req.operational_state.value,
            employer_stage_after=req.employer_stage.value,
            outcome_after=req.application_outcome.value,
            payload={
                "actual_submission_timestamp": submitted_ts.isoformat(),
                "confirmation_reference": req.confirmation_reference,
                "notes": req.notes,
            },
        )
        await tracking_projection_engine.rebuild_projection(session, record.id)
        return tracking_record_registry.to_schema(record)

    async def apply_manual_status_update(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        req: ManualStatusUpdateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> TrackingRecordSchema:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        now = datetime.now(UTC)
        if req.do_not_contact is not None:
            record.do_not_contact = req.do_not_contact
        if req.is_archived is not None:
            record.is_archived = req.is_archived

        has_state_change = any(
            [
                req.operational_state,
                req.employer_stage,
                req.application_outcome,
                req.job_posting_status,
            ]
        )
        if has_state_change:
            ev_ts = req.effective_at or now
            await tracking_event_ledger.append_event(
                session,
                tracking_record_id=record.id,
                event_type=EventType.RECRUITMENT_TRACKING_MANUAL_UPDATE_APPLIED,
                source_kind="user_manual",
                provenance=req.provenance.value,
                evidence_quality=EvidenceQuality.MEDIUM.value if req.evidence_summary else EvidenceQuality.LOW.value,
                actor=req.actor,
                source_ref=f"manual:{uuid4().hex[:8]}",
                event_timestamp=ev_ts,
                operational_state_after=req.operational_state.value if req.operational_state else None,
                employer_stage_after=req.employer_stage.value if req.employer_stage else None,
                outcome_after=req.application_outcome.value if req.application_outcome else None,
                job_posting_status_after=req.job_posting_status.value if req.job_posting_status else None,
                payload={
                    "reason": req.reason,
                    "evidence_summary": req.evidence_summary,
                },
            )
            await tracking_projection_engine.rebuild_projection(session, record.id)

        await tracking_record_registry.record_version(
            session, record, change_type="manual_status_update", actor=req.actor, reason=req.reason
        )
        await tracking_event_ledger.record_audit(
            session,
            event_type=EventType.RECRUITMENT_TRACKING_MANUAL_UPDATE_APPLIED,
            tracking_record_id=record.id,
            actor=req.actor,
            message=f"Manual status update: {req.reason}",
        )
        await session.flush()
        return tracking_record_registry.to_schema(record)

    async def resolve_conflict(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        req: ConflictResolutionRequest,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> TrackingRecordSchema:
        record = await tracking_record_registry.get_record(
            session, tracking_record_id, applicant_profile_id=applicant_profile_id
        )
        if not req.reason.strip():
            raise TrackingValidationError("Conflict resolution requires an explicit reason.")

        await tracking_event_ledger.append_event(
            session,
            tracking_record_id=record.id,
            event_type=EventType.RECRUITMENT_TRACKING_CONFLICT_RESOLVED,
            source_kind="user_manual",
            provenance=StatusProvenance.USER_CONFIRMED.value,
            evidence_quality=EvidenceQuality.HIGH.value,
            actor=req.actor,
            event_timestamp=datetime.now(UTC),
            employer_stage_after=req.chosen_employer_stage.value,
            outcome_after=req.chosen_outcome.value if req.chosen_outcome else None,
            payload={"reason": req.reason, "resolved_by": req.actor},
        )
        await tracking_projection_engine.rebuild_projection(session, record.id)
        return tracking_record_registry.to_schema(record)


manual_tracking_manager = ManualTrackingManager()
