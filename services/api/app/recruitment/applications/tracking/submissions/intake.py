"""Ingests Stage 34 Stage35HandoffContract, attempts, receipts, and reconciliation outcomes cleanly."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationSubmissionAttemptModel,
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionReceiptModel,
    ApplicationSubmissionReconciliationCaseModel,
    CanonicalJobModel,
    RecruitmentApplicationTrackingRecordModel,
    TrackingAttentionItemModel,
    TrackingSubmissionLinkModel,
)
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import (
    AttentionCategory,
    OperationalState,
    TrackingOrigin,
    TrackingRecordSchema,
)
from app.recruitment.applications.tracking.errors import TrackingNotFoundError
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.events.projections import tracking_projection_engine
from app.recruitment.applications.tracking.records.registry import tracking_record_registry
from app.recruitment.applications.tracking.states.normalization import normalize_stage34_outcome


class Stage34SubmissionIntake:
    """Consumes Stage 34 intents/attempts/receipts idempotently into logical tracking records."""

    async def ingest_submission_intent(
        self,
        session: AsyncSession,
        submission_intent_id: str,
        *,
        actor: str = "stage34_handoff",
    ) -> TrackingRecordSchema:
        intent = await session.get(ApplicationSubmissionIntentModel, submission_intent_id)
        if not intent:
            raise TrackingNotFoundError(f"Submission intent '{submission_intent_id}' not found.")

        receipt = (
            await session.execute(
                select(ApplicationSubmissionReceiptModel).where(
                    ApplicationSubmissionReceiptModel.submission_intent_id == submission_intent_id
                )
            )
        ).scalar_one_or_none()

        att_res = await session.execute(
            select(ApplicationSubmissionAttemptModel)
            .where(ApplicationSubmissionAttemptModel.submission_intent_id == submission_intent_id)
            .order_by(ApplicationSubmissionAttemptModel.attempt_number.asc())
        )
        attempts = list(att_res.scalars().all())
        latest_attempt = attempts[-1] if attempts else None

        recon_case = (
            await session.execute(
                select(ApplicationSubmissionReconciliationCaseModel).where(
                    ApplicationSubmissionReconciliationCaseModel.submission_intent_id == submission_intent_id
                )
            )
        ).scalar_one_or_none()

        handoff: dict[str, Any] = dict(receipt.stage35_handoff_json or {}) if receipt else {}
        submission_outcome = handoff.get("submission_outcome") or (
            latest_attempt.outcome_classification if latest_attempt else intent.submission_state
        )
        verification_state = (
            receipt.verification_state
            if receipt
            else ("source_backed" if latest_attempt else "unknown")
        )
        is_user_reported = bool(receipt.is_user_reported) if receipt else False

        op_state, emp_stage, app_outcome, prov, qual = normalize_stage34_outcome(
            str(submission_outcome),
            verification_state=verification_state,
            is_user_reported=is_user_reported,
        )

        # Find existing logical tracking record by duplicate_protection_key, submission_intent_id, or canonical_job_id + profile
        record: Optional[RecruitmentApplicationTrackingRecordModel] = None
        if intent.duplicate_protection_key:
            record = (
                await session.execute(
                    select(RecruitmentApplicationTrackingRecordModel).where(
                        RecruitmentApplicationTrackingRecordModel.duplicate_protection_key
                        == intent.duplicate_protection_key
                    )
                )
            ).scalar_one_or_none()

        if not record:
            link = (
                await session.execute(
                    select(TrackingSubmissionLinkModel).where(
                        TrackingSubmissionLinkModel.submission_intent_id == submission_intent_id
                    )
                )
            ).scalar_one_or_none()
            if link:
                record = await session.get(RecruitmentApplicationTrackingRecordModel, link.tracking_record_id)

        if not record:
            record = (
                await session.execute(
                    select(RecruitmentApplicationTrackingRecordModel).where(
                        RecruitmentApplicationTrackingRecordModel.applicant_profile_id == intent.applicant_profile_id,
                        RecruitmentApplicationTrackingRecordModel.canonical_job_id == intent.canonical_job_id,
                        RecruitmentApplicationTrackingRecordModel.is_duplicate_superseded.is_(False),
                    )
                )
            ).scalar_one_or_none()

        job_title = intent.job_title
        role_family = None
        if intent.canonical_job_id:
            canon_job = await session.get(CanonicalJobModel, intent.canonical_job_id)
            if canon_job:
                job_title = canon_job.display_title or job_title

        actual_ts_raw = handoff.get("actual_submission_timestamp")
        submitted_ts: Optional[datetime] = None
        if isinstance(actual_ts_raw, str):
            try:
                submitted_ts = datetime.fromisoformat(actual_ts_raw)
            except ValueError:
                submitted_ts = None
        if not submitted_ts and receipt:
            submitted_ts = receipt.submitted_at
        if not submitted_ts and latest_attempt and latest_attempt.completed_at:
            submitted_ts = latest_attempt.completed_at

        resume_ver = handoff.get("resume_version")
        cover_ver = handoff.get("cover_letter_version")
        employer_app_id = handoff.get("employer_application_id") or (receipt.confirmation_id if receipt else None)
        origin = (
            TrackingOrigin.RECONCILED_UNKNOWN.value
            if op_state == OperationalState.SUBMISSION_OUTCOME_UNKNOWN
            else TrackingOrigin.AUTONOMOUS_SUBMISSION.value
        )

        now = datetime.now(UTC)
        created_new = False
        if not record:
            created_new = True
            record = RecruitmentApplicationTrackingRecordModel(
                applicant_profile_id=intent.applicant_profile_id,
                career_strategy_id=handoff.get("career_strategy_ref") or intent.career_strategy_id,
                canonical_job_id=intent.canonical_job_id,
                original_canonical_job_id=intent.canonical_job_id,
                canonical_job_version=str(handoff.get("canonical_job_version") or "1"),
                employer_id=handoff.get("employer_id") or intent.employer_id,
                employer_name=handoff.get("employer_name") or intent.employer_name,
                job_title=job_title,
                role_family=role_family,
                portal_id=handoff.get("portal_id") or intent.portal_id,
                portal_origin=intent.portal_origin,
                job_listing_url=intent.approved_destination_url,
                source_platform=intent.portal_id or "stage34_portal",
                application_intent_id=intent.application_intent_id,
                submission_intent_id=intent.id,
                latest_submission_attempt_id=latest_attempt.id if latest_attempt else None,
                latest_submission_receipt_id=receipt.id if receipt else None,
                employer_application_id=employer_app_id,
                duplicate_protection_key=intent.duplicate_protection_key,
                dossier_version=handoff.get("dossier_version") or intent.dossier_version,
                resume_version=resume_ver,
                cover_letter_version=cover_ver,
                authorization_mode=intent.authorization_mode,
                authorization_ref=handoff.get("authorization_ref") or (latest_attempt.grant_ref if latest_attempt else None),
                tracking_origin=origin,
                operational_state=op_state.value,
                employer_stage=emp_stage.value,
                application_outcome=app_outcome.value,
                provenance_status=prov.value,
                evidence_quality=qual.value,
                job_posting_status="active",
                submitted_at=submitted_ts if op_state == OperationalState.SUBMITTED_CONFIRMED else None,
                first_observed_at=intent.created_at,
                latest_activity_at=submitted_ts or now,
                metadata_json={"stage34_handoff": handoff},
                created_at=now,
                updated_at=now,
            )
            session.add(record)
            await session.flush()
            await tracking_record_registry.record_version(
                session, record, change_type="created_from_stage34", actor=actor
            )
        else:
            record.submission_intent_id = intent.id
            if latest_attempt:
                record.latest_submission_attempt_id = latest_attempt.id
            if receipt:
                record.latest_submission_receipt_id = receipt.id
            if employer_app_id:
                record.employer_application_id = employer_app_id
            if resume_ver:
                record.resume_version = resume_ver
            if cover_ver:
                record.cover_letter_version = cover_ver
            if submitted_ts and op_state == OperationalState.SUBMITTED_CONFIRMED:
                record.submitted_at = submitted_ts

        # Link submission intent & every attempt idempotently without duplicating logical application count!
        existing_intent_link = (
            await session.execute(
                select(TrackingSubmissionLinkModel).where(
                    TrackingSubmissionLinkModel.submission_intent_id == intent.id
                )
            )
        ).scalar_one_or_none()
        if not existing_intent_link and not attempts:
            session.add(
                TrackingSubmissionLinkModel(
                    tracking_record_id=record.id,
                    submission_intent_id=intent.id,
                    attempt_id=None,
                    receipt_id=receipt.id if receipt else None,
                    application_intent_id=intent.application_intent_id,
                    attempt_outcome=str(submission_outcome),
                    verification_state=verification_state,
                    is_primary_receipt=bool(receipt),
                    handoff_payload_json=handoff,
                )
            )

        for idx, att in enumerate(attempts):
            att_link = (
                await session.execute(
                    select(TrackingSubmissionLinkModel).where(
                        TrackingSubmissionLinkModel.attempt_id == att.id
                    )
                )
            ).scalar_one_or_none()
            if not att_link:
                session.add(
                    TrackingSubmissionLinkModel(
                        tracking_record_id=record.id,
                        submission_intent_id=intent.id if idx == 0 else None,
                        attempt_id=att.id,
                        receipt_id=receipt.id if receipt and att.id == receipt.attempt_id else None,
                        application_intent_id=intent.application_intent_id,
                        attempt_outcome=att.outcome_classification,
                        verification_state=verification_state,
                        is_primary_receipt=bool(receipt and att.id == receipt.attempt_id),
                        handoff_payload_json=handoff if receipt and att.id == receipt.attempt_id else {},
                    )
                )
        await session.flush()

        # Append idempotent Stage 34 ingestion event
        idemp_key = (
            f"stage34:{intent.id}:{op_state.value}:{receipt.id if receipt else (latest_attempt.id if latest_attempt else 'none')}"
        )
        await tracking_event_ledger.append_event(
            session,
            tracking_record_id=record.id,
            event_type=(
                EventType.RECRUITMENT_TRACKING_RECORD_CREATED
                if created_new
                else EventType.RECRUITMENT_TRACKING_SUBMISSION_INGESTED
            ),
            source_kind="stage34_submission",
            provenance=prov.value,
            evidence_quality=qual.value,
            actor=actor,
            source_ref=f"submission_intent:{intent.id}",
            idempotency_key=idemp_key,
            event_timestamp=submitted_ts or (latest_attempt.started_at if latest_attempt else now),
            operational_state_after=op_state.value,
            employer_stage_after=emp_stage.value,
            outcome_after=app_outcome.value,
            payload={
                "submission_intent_id": intent.id,
                "attempt_count": len(attempts),
                "receipt_id": receipt.id if receipt else None,
                "employer_application_id": employer_app_id,
                "actual_submission_timestamp": submitted_ts.isoformat() if submitted_ts else None,
                "reconciliation_state": recon_case.result_state if recon_case else "none",
            },
            evidence={
                "verification_state": verification_state,
                "is_user_reported": is_user_reported,
                "confirmation_evidence_ref": handoff.get("confirmation_evidence_ref"),
            },
        )

        await tracking_projection_engine.rebuild_projection(session, record.id)

        # If Stage 34 outcome is unknown or reconciliation pending, surface attention item explicitly!
        if op_state in {
            OperationalState.SUBMISSION_OUTCOME_UNKNOWN,
            OperationalState.REQUIRES_MANUAL_RECONCILIATION,
        } or (recon_case and recon_case.result_state in {"still_unknown", "manual_review_required"}):
            dedup = f"unknown_submission:{record.id}"
            existing_att = (
                await session.execute(
                    select(TrackingAttentionItemModel).where(TrackingAttentionItemModel.dedup_key == dedup)
                )
            ).scalar_one_or_none()
            if not existing_att:
                session.add(
                    TrackingAttentionItemModel(
                        tracking_record_id=record.id,
                        category=AttentionCategory.SUBMISSION_OUTCOME_UNKNOWN.value,
                        priority="urgent",
                        title=f"Submission outcome uncertain: {record.employer_name} — {record.job_title}",
                        reason=(
                            "Stage 34 submission finished without confirmed receipt. Do not resubmit blindly until reconciled."
                        ),
                        recommended_action="Run Stage 34 reconciliation or confirm status in employer portal.",
                        status="open",
                        dedup_key=dedup,
                    )
                )
        else:
            # Close prior unknown_submission attention item if resolved to confirmed/failed
            dedup = f"unknown_submission:{record.id}"
            existing_att = (
                await session.execute(
                    select(TrackingAttentionItemModel).where(TrackingAttentionItemModel.dedup_key == dedup)
                )
            ).scalar_one_or_none()
            if existing_att and existing_att.status == "open":
                existing_att.status = "resolved"
                existing_att.resolved_at = now
                existing_att.resolved_by = actor

        await session.flush()
        return tracking_record_registry.to_schema(record)

    async def sync_all_stage34_submissions(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Scans Stage 34 submission intents in terminal/uncertain states and ingests idempotently."""
        stmt = select(ApplicationSubmissionIntentModel).where(
            ApplicationSubmissionIntentModel.submission_state.in_(
                [
                    "confirmed_submitted",
                    "outcome_unknown",
                    "requires_reconciliation",
                    "definitively_not_submitted",
                ]
            )
        )
        if applicant_profile_id:
            stmt = stmt.where(ApplicationSubmissionIntentModel.applicant_profile_id == applicant_profile_id)
        intents = list((await session.execute(stmt)).scalars().all())
        synced_ids: list[str] = []
        for intent in intents:
            rec = await self.ingest_submission_intent(session, intent.id, actor="stage34_batch_sync")
            synced_ids.append(rec.id)
        return {
            "scanned_intents": len(intents),
            "synced_tracking_records": len(set(synced_ids)),
            "tracking_record_ids": list(dict.fromkeys(synced_ids)),
        }


stage34_submission_intake = Stage34SubmissionIntake()
