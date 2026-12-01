"""Data quality anomaly scanner, recovery, and Stage 35 diagnostics."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationSubmissionReceiptModel,
    RecruitmentApplicationTrackingRecordModel,
    TrackingDataQualityIssueModel,
    TrackingProjectionModel,
    TrackingSubmissionLinkModel,
    TrackingWorkerCheckpointModel,
)
from app.recruitment.applications.tracking.events.projections import tracking_projection_engine
from app.recruitment.applications.tracking.portals.monitoring import portal_monitoring_coordinator
from app.recruitment.applications.tracking.submissions.intake import stage34_submission_intake


class TrackingReliabilityManager:
    """Inspects and repairs tracking invariants across events, projections, and upstream handoffs."""

    async def scan_data_quality(
        self, session: AsyncSession, *, applicant_profile_id: Optional[str] = None
    ) -> list[dict[str, Any]]:
        issues: list[dict[str, Any]] = []

        # 1. Check confirmed Stage 34 receipts without corresponding tracking links
        receipts = list((await session.execute(select(ApplicationSubmissionReceiptModel))).scalars().all())
        linked_intent_ids = set(
            x
            for x in (
                await session.execute(
                    select(TrackingSubmissionLinkModel.submission_intent_id).where(
                        TrackingSubmissionLinkModel.submission_intent_id.is_not(None)
                    )
                )
            )
            .scalars()
            .all()
        )
        for rc in receipts:
            if applicant_profile_id and rc.applicant_profile_id != applicant_profile_id:
                continue
            if rc.submission_intent_id not in linked_intent_ids:
                issue = TrackingDataQualityIssueModel(
                    issue_type="unlinked_stage34_receipt",
                    severity="warning",
                    description=f"Submission receipt {rc.id} (intent {rc.submission_intent_id}) is not yet tracked in Stage 35.",
                    details_json={"receipt_id": rc.id, "submission_intent_id": rc.submission_intent_id},
                )
                session.add(issue)
                issues.append(
                    {
                        "issue_type": issue.issue_type,
                        "severity": issue.severity,
                        "description": issue.description,
                        "details": issue.details_json,
                    }
                )

        # 2. Check missing or stale materialized projections
        stmt = select(RecruitmentApplicationTrackingRecordModel)
        if applicant_profile_id:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.applicant_profile_id == applicant_profile_id
            )
        records = list((await session.execute(stmt)).scalars().all())
        for rec in records:
            proj = (
                await session.execute(
                    select(TrackingProjectionModel).where(
                        TrackingProjectionModel.tracking_record_id == rec.id
                    )
                )
            ).scalar_one_or_none()
            if not proj:
                issues.append(
                    {
                        "issue_type": "missing_projection",
                        "tracking_record_id": rec.id,
                        "severity": "error",
                        "description": f"Tracking record {rec.id} is missing its materialized projection.",
                    }
                )
            elif proj.operational_state != rec.operational_state or proj.employer_stage != rec.employer_stage:
                issues.append(
                    {
                        "issue_type": "projection_drift",
                        "tracking_record_id": rec.id,
                        "severity": "warning",
                        "description": f"Record {rec.id} materialized columns drifted from projection.",
                    }
                )

        await session.flush()
        return issues

    async def recover_and_reconcile_startup(
        self, session: AsyncSession, *, applicant_profile_id: Optional[str] = None
    ) -> dict[str, Any]:
        """Replays missing Stage 34 handoffs, fixes interrupted checkpoints, and rebuilds projections cleanly."""
        sync_res = await stage34_submission_intake.sync_all_stage34_submissions(
            session, applicant_profile_id=applicant_profile_id
        )
        rebuilt = await tracking_projection_engine.rebuild_all_projections(session)

        # Recover interrupted worker checkpoints left in 'running' state after unclean shutdown
        interrupted = list(
            (
                await session.execute(
                    select(TrackingWorkerCheckpointModel).where(
                        TrackingWorkerCheckpointModel.status == "running"
                    )
                )
            )
            .scalars()
            .all()
        )
        for cp in interrupted:
            cp.status = "recovered_idle"
            cp.updated_at = datetime.now(UTC)
        await session.flush()

        return {
            "stage34_synced": sync_res,
            "projections_rebuilt": rebuilt,
            "checkpoints_recovered": len(interrupted),
        }

    async def get_diagnostics(self, session: AsyncSession) -> dict[str, Any]:
        issues = await self.scan_data_quality(session)
        health = await portal_monitoring_coordinator.get_source_health(session)
        cps = list((await session.execute(select(TrackingWorkerCheckpointModel))).scalars().all())
        return {
            "status": "operational",
            "open_quality_issues": len(issues),
            "quality_issues": issues,
            "source_health": health,
            "worker_checkpoints": [
                {
                    "worker_name": c.worker_name,
                    "status": c.status,
                    "processed_count": c.processed_count,
                    "last_processed_cursor": c.last_processed_cursor,
                    "updated_at": c.updated_at.isoformat() if c.updated_at else None,
                }
                for c in cps
            ],
        }


tracking_reliability_manager = TrackingReliabilityManager()
