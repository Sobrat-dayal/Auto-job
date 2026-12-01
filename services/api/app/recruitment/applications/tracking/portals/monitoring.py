"""Portal monitoring execution, checkpointing, Stage 30 notifications, and boundary escalation."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    RecruitmentAlertEventModel,
    RecruitmentApplicationTrackingRecordModel,
    RecruitmentNotificationOutboxModel,
    TrackingAttentionItemModel,
    TrackingNotificationDedupModel,
    TrackingSettingsModel,
    TrackingSourceHealthModel,
    TrackingStatusObservationModel,
    TrackingWorkerCheckpointModel,
)
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import (
    AttentionCategory,
    PortalObservationStatus,
    PortalStatusCheckRequest,
)
from app.recruitment.applications.tracking.errors import EmergencyStopActiveError
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.events.projections import tracking_projection_engine
from app.recruitment.applications.tracking.portals.adapters import portal_status_adapter
from app.recruitment.applications.tracking.states.transitions import TERMINAL_OUTCOMES
from app.security.authorization.emergency import get_emergency_stop_controller


class PortalMonitoringCoordinator:
    """Safely executes read-only portal checks with Emergency Stop, rate-limit, and outbox dedup controls."""

    async def _dispatch_dedup_notification(
        self,
        session: AsyncSession,
        *,
        dedup_key: str,
        tracking_record_id: str,
        title: str,
        body: str,
        privacy_sanitize: bool = True,
    ) -> Optional[str]:
        existing = (
            await session.execute(
                select(TrackingNotificationDedupModel).where(
                    TrackingNotificationDedupModel.dedup_key == dedup_key
                )
            )
        ).scalar_one_or_none()
        if existing:
            return None

        safe_body = (
            "An application tracking update requires your attention inside AUTONOM."
            if privacy_sanitize
            else body
        )
        rec_obj = await session.get(RecruitmentApplicationTrackingRecordModel, tracking_record_id)
        alert_row = RecruitmentAlertEventModel(
            owner_id=rec_obj.applicant_profile_id if rec_obj else "default_user",
            canonical_job_id=rec_obj.canonical_job_id if rec_obj else None,
            title=title,
            message=safe_body,
            alert_type="application_tracking_update",
            severity="info",
            deep_link="/recruitment/application-tracking",
            event_fingerprint=dedup_key,
        )
        session.add(alert_row)
        await session.flush()

        outbox_row = RecruitmentNotificationOutboxModel(
            alert_event_id=alert_row.id,
            delivery_channel="in_app",
            title=title,
            body=safe_body,
            status="ready",
            attempts=0,
        )
        session.add(outbox_row)
        await session.flush()

        session.add(
            TrackingNotificationDedupModel(
                dedup_key=dedup_key,
                tracking_record_id=tracking_record_id,
                notification_id=outbox_row.id,
                channel="in_app",
                dispatched_at=datetime.now(UTC),
            )
        )
        await session.flush()
        return outbox_row.id

    async def check_portal_statuses(
        self,
        session: AsyncSession,
        req: PortalStatusCheckRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        actor: str = "portal_monitor",
    ) -> dict[str, Any]:
        em_ctrl = get_emergency_stop_controller()
        if em_ctrl.is_emergency_stop_active or em_ctrl.is_automation_paused:
            raise EmergencyStopActiveError(
                "Portal status monitoring blocked: Emergency Stop or Automation Pause is active."
            )

        settings = await session.get(TrackingSettingsModel, "default")
        respect_rl = settings.respect_rate_limits if settings else True
        privacy_sanitize = settings.privacy_sanitize_notifications if settings else True
        notify_enabled = (settings.notify_in_app if settings else True)

        stmt = select(RecruitmentApplicationTrackingRecordModel).where(
            RecruitmentApplicationTrackingRecordModel.is_duplicate_superseded.is_(False),
            RecruitmentApplicationTrackingRecordModel.is_archived.is_(False),
        )
        if applicant_profile_id:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.applicant_profile_id == applicant_profile_id
            )
        if req.tracking_record_ids:
            stmt = stmt.where(RecruitmentApplicationTrackingRecordModel.id.in_(req.tracking_record_ids))
        else:
            stmt = stmt.where(
                ~RecruitmentApplicationTrackingRecordModel.application_outcome.in_(list(TERMINAL_OUTCOMES))
            )

        records = list((await session.execute(stmt)).scalars().all())
        now = datetime.now(UTC)

        checkpoint = (
            await session.execute(
                select(TrackingWorkerCheckpointModel).where(
                    TrackingWorkerCheckpointModel.worker_name == "portal_status_monitor"
                )
            )
        ).scalar_one_or_none()
        if not checkpoint:
            checkpoint = TrackingWorkerCheckpointModel(
                worker_name="portal_status_monitor",
                status="running",
                processed_count=0,
            )
            session.add(checkpoint)
        else:
            checkpoint.status = "running"
        await session.flush()

        observations_out: list[dict[str, Any]] = []
        updated_records: list[str] = []
        blocked_records: list[str] = []
        rate_limited_records: list[str] = []

        payload_map = req.raw_portal_payloads or {}

        for rec in records:
            if req.dry_run:
                observations_out.append(
                    {
                        "tracking_record_id": rec.id,
                        "observation_status": "dry_run_skipped",
                    }
                )
                continue

            await tracking_event_ledger.publish_bus_event(
                EventType.RECRUITMENT_TRACKING_PORTAL_CHECK_STARTED,
                {"tracking_record_id": rec.id, "portal_id": rec.portal_id},
            )

            supplied = payload_map.get(rec.id)
            res = await portal_status_adapter.observe_record_status(
                session,
                rec,
                supplied_payload=supplied,
                respect_rate_limits=respect_rl,
            )

            obs_model = TrackingStatusObservationModel(
                tracking_record_id=rec.id,
                adapter_name=res.adapter_name,
                portal_id=rec.portal_id,
                portal_url=(rec.metadata_json or {}).get("status_check_url") or rec.portal_origin,
                observation_status=res.observation_status.value,
                observed_raw_label=res.observed_raw_label,
                mapped_employer_stage=res.mapped_employer_stage,
                mapped_outcome=res.mapped_outcome,
                provenance=res.provenance,
                evidence_quality=res.evidence_quality,
                http_status_code=res.http_status_code,
                retry_after_seconds=res.retry_after_seconds,
                evidence_json=res.evidence,
                observed_at=now,
            )
            session.add(obs_model)
            await session.flush()

            observations_out.append(
                {
                    "id": obs_model.id,
                    "tracking_record_id": rec.id,
                    "observation_status": res.observation_status.value,
                    "observed_raw_label": res.observed_raw_label,
                    "mapped_employer_stage": res.mapped_employer_stage,
                    "mapped_outcome": res.mapped_outcome,
                    "http_status_code": res.http_status_code,
                    "retry_after_seconds": res.retry_after_seconds,
                }
            )

            if res.observation_status in {
                PortalObservationStatus.AUTH_REQUIRED,
                PortalObservationStatus.MFA_REQUIRED,
                PortalObservationStatus.CAPTCHA_REQUIRED,
            }:
                blocked_records.append(rec.id)
                dedup = f"portal_blocked:{rec.id}:{res.observation_status.value}"
                if not (
                    await session.execute(
                        select(TrackingAttentionItemModel).where(TrackingAttentionItemModel.dedup_key == dedup)
                    )
                ).scalar_one_or_none():
                    session.add(
                        TrackingAttentionItemModel(
                            tracking_record_id=rec.id,
                            category=AttentionCategory.PORTAL_BLOCKED.value,
                            priority="medium",
                            title=f"Portal verification needed ({res.observation_status.value}): {rec.employer_name}",
                            reason=f"Read-only status check encountered {res.observation_status.value}.",
                            recommended_action="Sign in interactively or record status manually.",
                            status="open",
                            dedup_key=dedup,
                        )
                    )
                await tracking_event_ledger.publish_bus_event(
                    EventType.RECRUITMENT_TRACKING_PORTAL_CHECK_BLOCKED,
                    {"tracking_record_id": rec.id, "reason": res.observation_status.value},
                )
            elif res.observation_status == PortalObservationStatus.RATE_LIMITED_429:
                rate_limited_records.append(rec.id)
            elif res.observation_status == PortalObservationStatus.OBSERVED_UPDATED and (
                res.mapped_employer_stage or res.mapped_outcome
            ):
                updated_records.append(rec.id)
                idemp = f"portal_obs:{rec.id}:{res.mapped_employer_stage or ''}:{res.mapped_outcome or ''}"
                await tracking_event_ledger.append_event(
                    session,
                    tracking_record_id=rec.id,
                    event_type=EventType.RECRUITMENT_TRACKING_PORTAL_STATUS_OBSERVED,
                    source_kind="ats_portal",
                    provenance=res.provenance,
                    evidence_quality=res.evidence_quality,
                    actor=actor,
                    source_ref=f"observation:{obs_model.id}",
                    idempotency_key=idemp,
                    event_timestamp=now,
                    employer_stage_after=res.mapped_employer_stage,
                    outcome_after=res.mapped_outcome,
                    payload={
                        "raw_label": res.observed_raw_label,
                        "adapter": res.adapter_name,
                        "http_status": res.http_status_code,
                    },
                    evidence=res.evidence,
                )
                await tracking_projection_engine.rebuild_projection(session, rec.id)
                if notify_enabled:
                    await self._dispatch_dedup_notification(
                        session,
                        dedup_key=f"notify_stage:{rec.id}:{res.mapped_employer_stage}:{res.mapped_outcome}",
                        tracking_record_id=rec.id,
                        title="Application Status Updated",
                        body=f"{rec.employer_name} — {rec.job_title}: {res.mapped_employer_stage or res.mapped_outcome}",
                        privacy_sanitize=privacy_sanitize,
                    )

            checkpoint.last_processed_cursor = rec.id
            checkpoint.last_processed_event_at = now
            checkpoint.processed_count += 1

        checkpoint.status = "idle"
        await session.flush()

        return {
            "checked_count": len(records),
            "updated_count": len(updated_records),
            "blocked_count": len(blocked_records),
            "rate_limited_count": len(rate_limited_records),
            "observations": observations_out,
        }

    async def get_source_health(self, session: AsyncSession) -> list[dict[str, Any]]:
        rows = list((await session.execute(select(TrackingSourceHealthModel))).scalars().all())
        return [
            {
                "id": r.id,
                "adapter_name": r.adapter_name,
                "portal_id": r.portal_id,
                "health_status": r.health_status,
                "checks_total": r.checks_total,
                "consecutive_failures": r.consecutive_failures,
                "last_success_at": r.last_success_at.isoformat() if r.last_success_at else None,
                "last_failure_at": r.last_failure_at.isoformat() if r.last_failure_at else None,
                "rate_limit_until": r.rate_limit_until.isoformat() if r.rate_limit_until else None,
                "last_error": r.last_error,
            }
            for r in rows
        ]


portal_monitoring_coordinator = PortalMonitoringCoordinator()
