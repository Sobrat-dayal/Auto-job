"""Tracking record registry, ownership guards, and Stage 27 canonical job merge/split handlers."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Optional

from sqlalchemy import desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    CanonicalJobModel,
    RecruitmentApplicationTrackingRecordModel,
    TrackingVersionModel,
)
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import (
    TrackingRecordSchema,
)
from app.recruitment.applications.tracking.errors import (
    TrackingNotFoundError,
    TrackingOwnershipError,
)
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.events.projections import tracking_projection_engine
from app.recruitment.applications.tracking.states.normalization import normalize_job_posting_status


class TrackingRecordRegistry:
    """Manages logical application tracking records, versions, and Stage 27 identity synchronization."""

    def to_schema(self, row: RecruitmentApplicationTrackingRecordModel) -> TrackingRecordSchema:
        return TrackingRecordSchema(
            id=row.id,
            applicant_profile_id=row.applicant_profile_id,
            career_strategy_id=row.career_strategy_id,
            canonical_job_id=row.canonical_job_id,
            original_canonical_job_id=row.original_canonical_job_id,
            canonical_job_version=row.canonical_job_version,
            employer_id=row.employer_id,
            employer_name=row.employer_name,
            job_title=row.job_title,
            role_family=row.role_family,
            portal_id=row.portal_id,
            portal_origin=row.portal_origin,
            job_listing_url=row.job_listing_url,
            source_platform=row.source_platform,
            application_intent_id=row.application_intent_id,
            submission_intent_id=row.submission_intent_id,
            latest_submission_attempt_id=row.latest_submission_attempt_id,
            latest_submission_receipt_id=row.latest_submission_receipt_id,
            employer_application_id=row.employer_application_id,
            duplicate_protection_key=row.duplicate_protection_key,
            dossier_version=row.dossier_version,
            resume_version=row.resume_version,
            cover_letter_version=row.cover_letter_version,
            authorization_mode=row.authorization_mode,
            authorization_ref=row.authorization_ref,
            tracking_origin=row.tracking_origin,
            operational_state=row.operational_state,
            employer_stage=row.employer_stage,
            application_outcome=row.application_outcome,
            provenance_status=row.provenance_status,
            evidence_quality=row.evidence_quality,
            job_posting_status=row.job_posting_status,
            has_status_conflict=row.has_status_conflict,
            is_duplicate_superseded=row.is_duplicate_superseded,
            superseded_by_record_id=row.superseded_by_record_id,
            logical_cluster_id=row.logical_cluster_id,
            do_not_contact=row.do_not_contact,
            is_archived=row.is_archived,
            submitted_at=row.submitted_at,
            first_observed_at=row.first_observed_at,
            latest_activity_at=row.latest_activity_at,
            latest_employer_update_at=row.latest_employer_update_at,
            outcome_decided_at=row.outcome_decided_at,
            projection_version=row.projection_version,
            version=row.version,
            metadata=row.metadata_json or {},
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def get_record(
        self,
        session: AsyncSession,
        tracking_record_id: str,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> RecruitmentApplicationTrackingRecordModel:
        record = await session.get(RecruitmentApplicationTrackingRecordModel, tracking_record_id)
        if not record:
            raise TrackingNotFoundError(f"Tracking record '{tracking_record_id}' not found.")
        if applicant_profile_id and record.applicant_profile_id != applicant_profile_id:
            raise TrackingOwnershipError(
                f"Applicant profile '{applicant_profile_id}' does not own tracking record '{tracking_record_id}'."
            )
        return record

    async def record_version(
        self,
        session: AsyncSession,
        record: RecruitmentApplicationTrackingRecordModel,
        *,
        change_type: str,
        actor: str = "system",
        reason: Optional[str] = None,
    ) -> TrackingVersionModel:
        record.version += 1
        snap = {
            "canonical_job_id": record.canonical_job_id,
            "original_canonical_job_id": record.original_canonical_job_id,
            "employer_name": record.employer_name,
            "job_title": record.job_title,
            "operational_state": record.operational_state,
            "employer_stage": record.employer_stage,
            "application_outcome": record.application_outcome,
            "is_duplicate_superseded": record.is_duplicate_superseded,
            "superseded_by_record_id": record.superseded_by_record_id,
        }
        ver = TrackingVersionModel(
            tracking_record_id=record.id,
            version_number=record.version,
            change_type=change_type,
            actor=actor,
            reason=reason,
            snapshot_json=snap,
            created_at=datetime.now(UTC),
        )
        session.add(ver)
        await session.flush()
        return ver

    async def list_records(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
        search: Optional[str] = None,
        operational_state: Optional[str] = None,
        employer_stage: Optional[str] = None,
        application_outcome: Optional[str] = None,
        provenance_status: Optional[str] = None,
        source_platform: Optional[str] = None,
        include_superseded: bool = False,
        include_archived: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[TrackingRecordSchema], int]:
        stmt = select(RecruitmentApplicationTrackingRecordModel)
        if applicant_profile_id:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.applicant_profile_id == applicant_profile_id
            )
        if not include_superseded:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.is_duplicate_superseded.is_(False)
            )
        if not include_archived:
            stmt = stmt.where(RecruitmentApplicationTrackingRecordModel.is_archived.is_(False))
        if operational_state:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.operational_state == operational_state
            )
        if employer_stage:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.employer_stage == employer_stage
            )
        if application_outcome:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.application_outcome == application_outcome
            )
        if provenance_status:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.provenance_status == provenance_status
            )
        if source_platform:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.source_platform == source_platform
            )
        if search:
            q = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    RecruitmentApplicationTrackingRecordModel.employer_name.ilike(q),
                    RecruitmentApplicationTrackingRecordModel.job_title.ilike(q),
                    RecruitmentApplicationTrackingRecordModel.employer_application_id.ilike(q),
                )
            )

        all_res = await session.execute(
            stmt.order_by(desc(RecruitmentApplicationTrackingRecordModel.latest_activity_at))
        )
        rows = list(all_res.scalars().all())
        total = len(rows)
        paged = rows[offset : offset + limit]
        return [self.to_schema(r) for r in paged], total

    async def handle_canonical_job_merge(
        self,
        session: AsyncSession,
        *,
        surviving_job_id: str,
        superseded_job_id: str,
        actor: str = "stage27_aggregation",
        reason: str = "Canonical job duplicate merge",
    ) -> list[str]:
        """Re-links tracking records after a Stage 27 merge while preserving original canonical job references & receipts."""
        res = await session.execute(
            select(RecruitmentApplicationTrackingRecordModel).where(
                RecruitmentApplicationTrackingRecordModel.canonical_job_id == superseded_job_id
            )
        )
        records = list(res.scalars().all())
        updated_ids: list[str] = []

        surviving_job = await session.get(CanonicalJobModel, surviving_job_id)

        for rec in records:
            if not rec.original_canonical_job_id:
                rec.original_canonical_job_id = rec.canonical_job_id
            rec.canonical_job_id = surviving_job_id
            if surviving_job:
                rec.canonical_job_version = str(surviving_job.version)
            meta = dict(rec.metadata_json or {})
            history = list(meta.get("canonical_job_remap_history", []))
            history.append(
                {
                    "action": "merge_remap",
                    "from_job_id": superseded_job_id,
                    "to_job_id": surviving_job_id,
                    "reason": reason,
                    "timestamp": datetime.now(UTC).isoformat(),
                }
            )
            meta["canonical_job_remap_history"] = history
            rec.metadata_json = meta
            await self.record_version(session, rec, change_type="canonical_job_merged", actor=actor, reason=reason)
            await tracking_event_ledger.append_event(
                session,
                tracking_record_id=rec.id,
                event_type=EventType.RECRUITMENT_TRACKING_JOB_IDENTITY_REMAPPED,
                source_kind="stage27_aggregation",
                provenance="source_backed",
                evidence_quality="high",
                actor=actor,
                source_ref=f"merge:{superseded_job_id}->{surviving_job_id}",
                payload={
                    "operation": "merge",
                    "superseded_job_id": superseded_job_id,
                    "surviving_job_id": surviving_job_id,
                    "original_canonical_job_id": rec.original_canonical_job_id,
                    "reason": reason,
                },
            )
            await tracking_projection_engine.rebuild_projection(session, rec.id)
            updated_ids.append(rec.id)

        await session.flush()
        return updated_ids

    async def handle_canonical_job_split(
        self,
        session: AsyncSession,
        *,
        source_job_id: str,
        new_job_id: str,
        target_tracking_record_ids: Optional[list[str]] = None,
        actor: str = "stage27_aggregation",
        reason: str = "Canonical job split separating wrongly merged requisition",
    ) -> list[str]:
        """Handles Stage 27 split cleanly without erasing historical submission receipts or attempts."""
        stmt = select(RecruitmentApplicationTrackingRecordModel).where(
            RecruitmentApplicationTrackingRecordModel.canonical_job_id == source_job_id
        )
        if target_tracking_record_ids:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.id.in_(target_tracking_record_ids)
            )
        res = await session.execute(stmt)
        records = list(res.scalars().all())
        updated_ids: list[str] = []

        for rec in records:
            if not rec.original_canonical_job_id:
                rec.original_canonical_job_id = source_job_id
            rec.canonical_job_id = new_job_id
            meta = dict(rec.metadata_json or {})
            history = list(meta.get("canonical_job_remap_history", []))
            history.append(
                {
                    "action": "split_remap",
                    "from_job_id": source_job_id,
                    "to_job_id": new_job_id,
                    "reason": reason,
                    "timestamp": datetime.now(UTC).isoformat(),
                }
            )
            meta["canonical_job_remap_history"] = history
            rec.metadata_json = meta
            await self.record_version(session, rec, change_type="canonical_job_split", actor=actor, reason=reason)
            await tracking_event_ledger.append_event(
                session,
                tracking_record_id=rec.id,
                event_type=EventType.RECRUITMENT_TRACKING_JOB_IDENTITY_REMAPPED,
                source_kind="stage27_aggregation",
                provenance="source_backed",
                evidence_quality="high",
                actor=actor,
                source_ref=f"split:{source_job_id}->{new_job_id}",
                payload={
                    "operation": "split",
                    "source_job_id": source_job_id,
                    "new_job_id": new_job_id,
                    "reason": reason,
                },
            )
            await tracking_projection_engine.rebuild_projection(session, rec.id)
            updated_ids.append(rec.id)

        await session.flush()
        return updated_ids

    async def sync_job_posting_closure(
        self,
        session: AsyncSession,
        *,
        canonical_job_id: str,
        new_posting_status: str,
        reason: str = "Stage 30 monitoring observed job posting status update",
        actor: str = "stage30_monitoring",
    ) -> list[str]:
        """Updates job_posting_status independently while strictly preserving stage & NOT inferring rejection."""
        norm_status = normalize_job_posting_status(new_posting_status).value
        res = await session.execute(
            select(RecruitmentApplicationTrackingRecordModel).where(
                RecruitmentApplicationTrackingRecordModel.canonical_job_id == canonical_job_id
            )
        )
        records = list(res.scalars().all())
        updated: list[str] = []
        for rec in records:
            if rec.job_posting_status == norm_status:
                continue
            await tracking_event_ledger.append_event(
                session,
                tracking_record_id=rec.id,
                event_type=EventType.RECRUITMENT_TRACKING_EVENT_RECORDED,
                source_kind="stage30_monitoring",
                provenance="source_backed",
                evidence_quality="medium",
                actor=actor,
                source_ref=f"canonical_job:{canonical_job_id}",
                idempotency_key=f"job_posting:{rec.id}:{norm_status}:{datetime.now(UTC).strftime('%Y%m%d%H')}",
                # STRICT ANTI-INFERENCE: ONLY set job_posting_status_after! Leave operational_state, employer_stage & outcome_after untouched!
                job_posting_status_after=norm_status,
                payload={
                    "canonical_job_id": canonical_job_id,
                    "job_posting_status": norm_status,
                    "reason": reason,
                    "anti_inference_note": "Job closure does not imply application rejection.",
                },
            )
            await tracking_projection_engine.rebuild_projection(session, rec.id)
            updated.append(rec.id)
        return updated


tracking_record_registry = TrackingRecordRegistry()
