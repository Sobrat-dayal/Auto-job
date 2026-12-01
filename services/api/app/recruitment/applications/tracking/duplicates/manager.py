"""Duplicate tracking detection & non-destructive reconciliation preserving Stage 34 receipts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    RecruitmentApplicationTrackingRecordModel,
    TrackingAliasModel,
    TrackingAttentionItemModel,
    TrackingDuplicateRelationshipModel,
    TrackingSubmissionLinkModel,
)
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import (
    ApplicationOutcome,
    AttentionCategory,
    DuplicateResolutionRequest,
)
from app.recruitment.applications.tracking.errors import TrackingNotFoundError, TrackingValidationError
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.events.projections import tracking_projection_engine
from app.recruitment.applications.tracking.records.registry import tracking_record_registry


class TrackingDuplicateManager:
    """Detects and resolves duplicate application records without deleting historical attempts or receipts."""

    async def scan_for_duplicates(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        stmt = select(RecruitmentApplicationTrackingRecordModel).where(
            RecruitmentApplicationTrackingRecordModel.is_duplicate_superseded.is_(False),
            RecruitmentApplicationTrackingRecordModel.is_archived.is_(False),
        )
        if applicant_profile_id:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.applicant_profile_id == applicant_profile_id
            )
        records = list((await session.execute(stmt)).scalars().all())
        detected: list[dict[str, Any]] = []

        for i in range(len(records)):
            for j in range(i + 1, len(records)):
                a = records[i]
                b = records[j]
                if a.applicant_profile_id != b.applicant_profile_id:
                    continue

                reason = None
                rel_type = "possible_duplicate"
                score = 0.0

                if a.canonical_job_id and b.canonical_job_id and a.canonical_job_id == b.canonical_job_id:
                    reason = f"Same canonical_job_id ({a.canonical_job_id}) across active tracking records."
                    rel_type = "exact_canonical_job_duplicate"
                    score = 1.0
                elif (
                    a.employer_application_id
                    and b.employer_application_id
                    and a.employer_application_id.strip().lower() == b.employer_application_id.strip().lower()
                ):
                    reason = f"Matching employer_application_id ({a.employer_application_id})."
                    rel_type = "exact_confirmation_duplicate"
                    score = 1.0
                elif (
                    a.employer_name.strip().lower() == b.employer_name.strip().lower()
                    and a.job_title.strip().lower() == b.job_title.strip().lower()
                ):
                    reason = f"Identical employer ('{a.employer_name}') and role title ('{a.job_title}')."
                    rel_type = "employer_title_duplicate"
                    score = 0.88

                if not reason:
                    continue

                # Prefer autonomous verified submission as primary
                primary, dup = (a, b)
                if b.tracking_origin == "autonomous_submission" and a.tracking_origin != "autonomous_submission":
                    primary, dup = b, a

                existing = (
                    await session.execute(
                        select(TrackingDuplicateRelationshipModel).where(
                            TrackingDuplicateRelationshipModel.primary_record_id.in_([a.id, b.id]),
                            TrackingDuplicateRelationshipModel.duplicate_record_id.in_([a.id, b.id]),
                        )
                    )
                ).scalar_one_or_none()
                if existing:
                    detected.append(self._to_dict(existing))
                    continue

                rel = TrackingDuplicateRelationshipModel(
                    primary_record_id=primary.id,
                    duplicate_record_id=dup.id,
                    relationship_type=rel_type,
                    similarity_score=score,
                    detection_reason=reason,
                    resolution_state="pending_review",
                )
                session.add(rel)
                await session.flush()

                dedup = f"duplicate_review:{rel.id}"
                session.add(
                    TrackingAttentionItemModel(
                        tracking_record_id=dup.id,
                        category=AttentionCategory.DUPLICATE_REVIEW.value,
                        priority="medium",
                        title=f"Possible duplicate application: {dup.employer_name} — {dup.job_title}",
                        reason=reason,
                        recommended_action="Consolidate duplicate record while keeping all historical receipts.",
                        status="open",
                        dedup_key=dedup,
                    )
                )
                await tracking_event_ledger.publish_bus_event(
                    EventType.RECRUITMENT_TRACKING_DUPLICATE_DETECTED,
                    {"relationship_id": rel.id, "primary_id": primary.id, "duplicate_id": dup.id},
                )
                detected.append(self._to_dict(rel))

        await session.flush()
        return detected

    async def list_duplicates(self, session: AsyncSession) -> list[dict[str, Any]]:
        rows = list((await session.execute(select(TrackingDuplicateRelationshipModel))).scalars().all())
        return [self._to_dict(r) for r in rows]

    async def resolve_duplicate(
        self,
        session: AsyncSession,
        relationship_id: str,
        req: DuplicateResolutionRequest,
    ) -> dict[str, Any]:
        rel = await session.get(TrackingDuplicateRelationshipModel, relationship_id)
        if not rel:
            raise TrackingNotFoundError(f"Duplicate relationship '{relationship_id}' not found.")

        now = datetime.now(UTC)
        action = req.action.strip().lower()

        if action == "supersede":
            winner_id = req.winning_record_id or rel.primary_record_id
            loser_id = rel.duplicate_record_id if winner_id == rel.primary_record_id else rel.primary_record_id
            if winner_id == loser_id:
                raise TrackingValidationError("Winning and superseded record IDs cannot match.")

            winner = await tracking_record_registry.get_record(session, winner_id)
            loser = await tracking_record_registry.get_record(session, loser_id)

            # NEVER delete historical submission attempts/receipts/events! Mark loser superseded + attach alias + reference cluster
            cluster_id = winner.logical_cluster_id or winner.id
            winner.logical_cluster_id = cluster_id
            loser.logical_cluster_id = cluster_id
            loser.is_duplicate_superseded = True
            loser.superseded_by_record_id = winner.id

            # Preserve alias mapping
            existing_alias = (
                await session.execute(
                    select(TrackingAliasModel).where(TrackingAliasModel.superseded_record_id == loser.id)
                )
            ).scalar_one_or_none()
            if not existing_alias:
                session.add(
                    TrackingAliasModel(
                        superseded_record_id=loser.id,
                        surviving_record_id=winner.id,
                        reason=req.reason,
                    )
                )

            # Carry over any non-primary receipt references to metadata while keeping loser links intact
            loser_links = list(
                (
                    await session.execute(
                        select(TrackingSubmissionLinkModel).where(
                            TrackingSubmissionLinkModel.tracking_record_id == loser.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            if loser_links:
                meta = dict(winner.metadata_json or {})
                merged_links = list(meta.get("consolidated_duplicate_attempts", []))
                for lk in loser_links:
                    merged_links.append(
                        {
                            "original_tracking_record_id": loser.id,
                            "submission_intent_id": lk.submission_intent_id,
                            "attempt_id": lk.attempt_id,
                            "receipt_id": lk.receipt_id,
                        }
                    )
                meta["consolidated_duplicate_attempts"] = merged_links
                winner.metadata_json = meta

            await tracking_event_ledger.append_event(
                session,
                tracking_record_id=loser.id,
                event_type=EventType.RECRUITMENT_TRACKING_DUPLICATE_RESOLVED,
                source_kind="user_manual",
                provenance="user_confirmed",
                actor=req.actor,
                outcome_after=ApplicationOutcome.DUPLICATE_SUPERSEDED.value,
                payload={"surviving_record_id": winner.id, "reason": req.reason},
            )
            await tracking_projection_engine.rebuild_projection(session, loser.id)
            rel.resolution_state = "superseded"
            rel.primary_record_id = winner.id
            rel.duplicate_record_id = loser.id

        elif action in {"keep_separate", "link_related"}:
            rel.resolution_state = action
        else:
            raise TrackingValidationError(f"Unsupported duplicate resolution action '{req.action}'.")

        rel.resolved_by = req.actor
        rel.resolution_notes = req.reason
        rel.resolved_at = now

        att = (
            await session.execute(
                select(TrackingAttentionItemModel).where(
                    TrackingAttentionItemModel.dedup_key == f"duplicate_review:{rel.id}"
                )
            )
        ).scalar_one_or_none()
        if att and att.status == "open":
            att.status = "resolved"
            att.resolved_at = now
            att.resolved_by = req.actor

        await session.flush()
        return self._to_dict(rel)

    def _to_dict(self, r: TrackingDuplicateRelationshipModel) -> dict[str, Any]:
        return {
            "id": r.id,
            "primary_record_id": r.primary_record_id,
            "duplicate_record_id": r.duplicate_record_id,
            "relationship_type": r.relationship_type,
            "similarity_score": r.similarity_score,
            "detection_reason": r.detection_reason,
            "resolution_state": r.resolution_state,
            "resolved_by": r.resolved_by,
            "resolution_notes": r.resolution_notes,
            "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }


tracking_duplicate_manager = TrackingDuplicateManager()
