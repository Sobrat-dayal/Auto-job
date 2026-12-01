"""Singleton Facade Service for Stage 35 Autonomous Job Application Tracking & Analytics."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.engine import get_db_session
from app.db.models import (
    TrackingAssessmentModel,
    TrackingDuplicateRelationshipModel,
    TrackingEmployerResponseModel,
    TrackingInterviewRoundModel,
    TrackingNoteModel,
    TrackingOfferModel,
    TrackingProjectionModel,
    TrackingSettingsModel,
    TrackingStageHistoryModel,
    TrackingStatusObservationModel,
    TrackingSubmissionLinkModel,
    TrackingTagLinkModel,
    TrackingTagModel,
    TrackingWithdrawalModel,
)
from app.recruitment.applications.tracking.analytics.engine import tracking_analytics_engine
from app.recruitment.applications.tracking.attention.followup import follow_up_queue_manager
from app.recruitment.applications.tracking.attention.queue import attention_queue_manager
from app.recruitment.applications.tracking.contracts import (
    AssessmentCreateRequest,
    AssessmentUpdateRequest,
    ConflictResolutionRequest,
    DuplicateResolutionRequest,
    EmployerResponseCreateRequest,
    FollowUpActionRequest,
    ImportConfirmRequest,
    ImportPreviewRequest,
    InterviewRoundCreateRequest,
    InterviewRoundUpdateRequest,
    ManualStatusUpdateRequest,
    ManualTrackingRecordCreateRequest,
    NoteCreateRequest,
    OfferCreateRequest,
    OfferDecisionRequest,
    PortalStatusCheckRequest,
    ReminderCreateRequest,
    Stage36EmailIntakeContract,
    Stage37ResponseDraftingContextContract,
    Stage38InterviewPreparationContextContract,
    Stage39OfferEvaluationContextContract,
    Stage40OutcomeFeedbackSignalContract,
    TagAssignRequest,
    TrackingAnalyticsOverviewSchema,
    TrackingCorrectionRequest,
    TrackingDetailResponse,
    TrackingListResponse,
    TrackingRecordSchema,
    TrackingSettingsUpdateRequest,
    TrackingStageHistorySchema,
    TrackingSubmissionLinkSchema,
    WithdrawalRequest,
)
from app.recruitment.applications.tracking.duplicates.manager import tracking_duplicate_manager
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.events.projections import tracking_projection_engine
from app.recruitment.applications.tracking.manual.imports import tracking_import_manager
from app.recruitment.applications.tracking.manual.updates import manual_tracking_manager
from app.recruitment.applications.tracking.outcomes.managers import outcomes_lifecycle_manager
from app.recruitment.applications.tracking.portals.monitoring import portal_monitoring_coordinator
from app.recruitment.applications.tracking.records.registry import tracking_record_registry
from app.recruitment.applications.tracking.reliability.recovery import tracking_reliability_manager
from app.recruitment.applications.tracking.submissions.intake import stage34_submission_intake


class ApplicationTrackingService:
    """High-level Stage 35 orchestration facade unifying pipeline, events, portals, outcomes, follow-ups & analytics."""

    async def list_records(
        self,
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
        db_session: Optional[AsyncSession] = None,
    ) -> TrackingListResponse:
        async def _op(s: AsyncSession) -> TrackingListResponse:
            items, total = await tracking_record_registry.list_records(
                s,
                applicant_profile_id=applicant_profile_id,
                search=search,
                operational_state=operational_state,
                employer_stage=employer_stage,
                application_outcome=application_outcome,
                provenance_status=provenance_status,
                source_platform=source_platform,
                include_superseded=include_superseded,
                include_archived=include_archived,
                limit=limit,
                offset=offset,
            )
            return TrackingListResponse(items=items, total=total, limit=limit, offset=offset)

        if db_session:
            return await _op(db_session)
        async with get_db_session() as session:
            return await _op(session)

    async def get_record_detail(
        self,
        tracking_record_id: str,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> TrackingDetailResponse:
        async def _op(s: AsyncSession) -> TrackingDetailResponse:
            record = await tracking_record_registry.get_record(
                s, tracking_record_id, applicant_profile_id=applicant_profile_id
            )
            proj = (
                await s.execute(
                    select(TrackingProjectionModel).where(
                        TrackingProjectionModel.tracking_record_id == record.id
                    )
                )
            ).scalar_one_or_none()
            links = list(
                (
                    await s.execute(
                        select(TrackingSubmissionLinkModel).where(
                            TrackingSubmissionLinkModel.tracking_record_id == record.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            events = await tracking_event_ledger.list_events(s, record.id)
            history_rows = list(
                (
                    await s.execute(
                        select(TrackingStageHistoryModel)
                        .where(TrackingStageHistoryModel.tracking_record_id == record.id)
                        .order_by(TrackingStageHistoryModel.effective_at.asc())
                    )
                )
                .scalars()
                .all()
            )
            obs = list(
                (
                    await s.execute(
                        select(TrackingStatusObservationModel)
                        .where(TrackingStatusObservationModel.tracking_record_id == record.id)
                        .order_by(desc(TrackingStatusObservationModel.observed_at))
                    )
                )
                .scalars()
                .all()
            )
            resps = list(
                (
                    await s.execute(
                        select(TrackingEmployerResponseModel)
                        .where(TrackingEmployerResponseModel.tracking_record_id == record.id)
                        .order_by(desc(TrackingEmployerResponseModel.responded_at))
                    )
                )
                .scalars()
                .all()
            )
            assesses = list(
                (
                    await s.execute(
                        select(TrackingAssessmentModel).where(
                            TrackingAssessmentModel.tracking_record_id == record.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            ivs = list(
                (
                    await s.execute(
                        select(TrackingInterviewRoundModel)
                        .where(TrackingInterviewRoundModel.tracking_record_id == record.id)
                        .order_by(TrackingInterviewRoundModel.round_number.asc())
                    )
                )
                .scalars()
                .all()
            )
            offers = list(
                (
                    await s.execute(
                        select(TrackingOfferModel).where(TrackingOfferModel.tracking_record_id == record.id)
                    )
                )
                .scalars()
                .all()
            )
            withdrawals = list(
                (
                    await s.execute(
                        select(TrackingWithdrawalModel).where(
                            TrackingWithdrawalModel.tracking_record_id == record.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            notes = list(
                (
                    await s.execute(
                        select(TrackingNoteModel)
                        .where(TrackingNoteModel.tracking_record_id == record.id)
                        .order_by(desc(TrackingNoteModel.created_at))
                    )
                )
                .scalars()
                .all()
            )
            tag_links = list(
                (
                    await s.execute(
                        select(TrackingTagLinkModel).where(
                            TrackingTagLinkModel.tracking_record_id == record.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            tags = []
            for tl in tag_links:
                t = await s.get(TrackingTagModel, tl.tag_id)
                if t:
                    tags.append({"id": t.id, "name": t.name, "color": t.color})

            att_items = [
                it
                for it in await attention_queue_manager.list_attention_items(s, status=None)
                if it["tracking_record_id"] == record.id
            ]
            follow_ups = [
                fu
                for fu in await follow_up_queue_manager.list_follow_ups(s)
                if fu["tracking_record_id"] == record.id
            ]
            dups = list(
                (
                    await s.execute(
                        select(TrackingDuplicateRelationshipModel).where(
                            (TrackingDuplicateRelationshipModel.primary_record_id == record.id)
                            | (TrackingDuplicateRelationshipModel.duplicate_record_id == record.id)
                        )
                    )
                )
                .scalars()
                .all()
            )

            return TrackingDetailResponse(
                record=tracking_record_registry.to_schema(record),
                projection=tracking_projection_engine.projection_to_dict(proj),
                submission_links=[
                    TrackingSubmissionLinkSchema(
                        id=lk.id,
                        tracking_record_id=lk.tracking_record_id,
                        submission_intent_id=lk.submission_intent_id,
                        attempt_id=lk.attempt_id,
                        receipt_id=lk.receipt_id,
                        application_intent_id=lk.application_intent_id,
                        attempt_outcome=lk.attempt_outcome,
                        verification_state=lk.verification_state,
                        is_primary_receipt=lk.is_primary_receipt,
                        handoff_payload=lk.handoff_payload_json or {},
                        created_at=lk.created_at,
                    )
                    for lk in links
                ],
                events=events,
                stage_history=[
                    TrackingStageHistorySchema(
                        id=h.id,
                        tracking_record_id=h.tracking_record_id,
                        dimension=h.dimension,
                        from_value=h.from_value,
                        to_value=h.to_value,
                        provenance=h.provenance,
                        source_event_id=h.source_event_id,
                        is_conflict_flagged=h.is_conflict_flagged,
                        effective_at=h.effective_at,
                        recorded_at=h.recorded_at,
                        notes=h.notes,
                    )
                    for h in history_rows
                ],
                status_observations=[
                    {
                        "id": o.id,
                        "adapter_name": o.adapter_name,
                        "observation_status": o.observation_status,
                        "observed_raw_label": o.observed_raw_label,
                        "mapped_employer_stage": o.mapped_employer_stage,
                        "mapped_outcome": o.mapped_outcome,
                        "provenance": o.provenance,
                        "http_status_code": o.http_status_code,
                        "observed_at": o.observed_at.isoformat() if o.observed_at else None,
                    }
                    for o in obs
                ],
                responses=[outcomes_lifecycle_manager._response_dict(r) for r in resps],
                assessments=[outcomes_lifecycle_manager._assessment_dict(a) for a in assesses],
                interviews=[outcomes_lifecycle_manager._interview_dict(iv) for iv in ivs],
                offers=[outcomes_lifecycle_manager._offer_dict(o) for o in offers],
                withdrawals=[outcomes_lifecycle_manager._withdrawal_dict(w) for w in withdrawals],
                notes=[outcomes_lifecycle_manager._note_dict(n) for n in notes],
                tags=tags,
                attention_items=att_items,
                follow_ups=follow_ups,
                duplicates=[tracking_duplicate_manager._to_dict(d) for d in dups],
            )

        if db_session:
            return await _op(db_session)
        async with get_db_session() as session:
            return await _op(session)

    async def ingest_stage34_submission(
        self, submission_intent_id: str, *, db_session: Optional[AsyncSession] = None
    ) -> TrackingRecordSchema:
        if db_session:
            return await stage34_submission_intake.ingest_submission_intent(db_session, submission_intent_id)
        async with get_db_session() as session:
            return await stage34_submission_intake.ingest_submission_intent(session, submission_intent_id)

    async def sync_stage34_submissions(
        self, *, applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        if db_session:
            return await stage34_submission_intake.sync_all_stage34_submissions(
                db_session, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await stage34_submission_intake.sync_all_stage34_submissions(
                session, applicant_profile_id=applicant_profile_id
            )

    async def create_manual_record(
        self, req: ManualTrackingRecordCreateRequest, *, db_session: Optional[AsyncSession] = None
    ) -> TrackingRecordSchema:
        if db_session:
            return await manual_tracking_manager.create_manual_record(db_session, req)
        async with get_db_session() as session:
            return await manual_tracking_manager.create_manual_record(session, req)

    async def update_status_manual(
        self,
        tracking_record_id: str,
        req: ManualStatusUpdateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> TrackingRecordSchema:
        if db_session:
            return await manual_tracking_manager.apply_manual_status_update(
                db_session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await manual_tracking_manager.apply_manual_status_update(
                session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )

    async def apply_correction(
        self,
        tracking_record_id: str,
        req: TrackingCorrectionRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> TrackingDetailResponse:
        async def _op(s: AsyncSession) -> TrackingDetailResponse:
            await tracking_record_registry.get_record(
                s, tracking_record_id, applicant_profile_id=applicant_profile_id
            )
            await tracking_event_ledger.apply_correction(
                s,
                tracking_record_id=tracking_record_id,
                target_event_id=req.target_event_id,
                correction_type=req.correction_type,
                reason=req.reason,
                actor=req.actor,
                corrected_operational_state=(
                    req.corrected_operational_state.value if req.corrected_operational_state else None
                ),
                corrected_employer_stage=(
                    req.corrected_employer_stage.value if req.corrected_employer_stage else None
                ),
                corrected_outcome=req.corrected_outcome.value if req.corrected_outcome else None,
                resolve_conflict=req.resolve_conflict,
            )
            await tracking_projection_engine.rebuild_projection(s, tracking_record_id, emit_event=True)
            return await self.get_record_detail(tracking_record_id, db_session=s)

        if db_session:
            return await _op(db_session)
        async with get_db_session() as session:
            return await _op(session)

    async def resolve_conflict(
        self,
        tracking_record_id: str,
        req: ConflictResolutionRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> TrackingRecordSchema:
        if db_session:
            return await manual_tracking_manager.resolve_conflict(
                db_session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await manual_tracking_manager.resolve_conflict(
                session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )

    async def rebuild_projection(
        self, tracking_record_id: str, *, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        async def _op(s: AsyncSession) -> dict[str, Any]:
            proj = await tracking_projection_engine.rebuild_projection(s, tracking_record_id, emit_event=True)
            return tracking_projection_engine.projection_to_dict(proj)

        if db_session:
            return await _op(db_session)
        async with get_db_session() as session:
            return await _op(session)

    async def check_portal_statuses(
        self,
        req: PortalStatusCheckRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await portal_monitoring_coordinator.check_portal_statuses(
                db_session, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await portal_monitoring_coordinator.check_portal_statuses(
                session, req, applicant_profile_id=applicant_profile_id
            )

    async def record_employer_response(
        self,
        tracking_record_id: str,
        req: EmployerResponseCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.record_employer_response(
                db_session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.record_employer_response(
                session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )

    async def ingest_stage36_email_contract(
        self,
        contract: Stage36EmailIntakeContract,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.ingest_stage36_email_contract(
                db_session, contract, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.ingest_stage36_email_contract(
                session, contract, applicant_profile_id=applicant_profile_id
            )

    async def record_assessment(
        self,
        tracking_record_id: str,
        req: AssessmentCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.record_assessment(
                db_session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.record_assessment(
                session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )

    async def update_assessment(
        self,
        tracking_record_id: str,
        assessment_id: str,
        req: AssessmentUpdateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.update_assessment(
                db_session, tracking_record_id, assessment_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.update_assessment(
                session, tracking_record_id, assessment_id, req, applicant_profile_id=applicant_profile_id
            )

    async def record_interview(
        self,
        tracking_record_id: str,
        req: InterviewRoundCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.record_interview(
                db_session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.record_interview(
                session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )

    async def update_interview(
        self,
        tracking_record_id: str,
        interview_id: str,
        req: InterviewRoundUpdateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.update_interview(
                db_session, tracking_record_id, interview_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.update_interview(
                session, tracking_record_id, interview_id, req, applicant_profile_id=applicant_profile_id
            )

    async def record_offer(
        self,
        tracking_record_id: str,
        req: OfferCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.record_offer(
                db_session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.record_offer(
                session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )

    async def apply_offer_decision(
        self,
        tracking_record_id: str,
        offer_id: str,
        req: OfferDecisionRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.apply_offer_decision(
                db_session, tracking_record_id, offer_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.apply_offer_decision(
                session, tracking_record_id, offer_id, req, applicant_profile_id=applicant_profile_id
            )

    async def record_withdrawal(
        self,
        tracking_record_id: str,
        req: WithdrawalRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.record_withdrawal(
                db_session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.record_withdrawal(
                session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )

    async def add_note(
        self,
        tracking_record_id: str,
        req: NoteCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.add_note(
                db_session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.add_note(
                session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )

    async def assign_tag(
        self,
        tracking_record_id: str,
        req: TagAssignRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await outcomes_lifecycle_manager.assign_tag(
                db_session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await outcomes_lifecycle_manager.assign_tag(
                session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )

    async def preview_import(
        self, req: ImportPreviewRequest, *, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        if db_session:
            return await tracking_import_manager.preview_import(db_session, req)
        async with get_db_session() as session:
            return await tracking_import_manager.preview_import(session, req)

    async def confirm_import(
        self, batch_id: str, req: ImportConfirmRequest, *, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        if db_session:
            return await tracking_import_manager.confirm_import(db_session, batch_id, req)
        async with get_db_session() as session:
            return await tracking_import_manager.confirm_import(session, batch_id, req)

    async def scan_duplicates(
        self, *, applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> list[dict[str, Any]]:
        if db_session:
            return await tracking_duplicate_manager.scan_for_duplicates(
                db_session, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await tracking_duplicate_manager.scan_for_duplicates(
                session, applicant_profile_id=applicant_profile_id
            )

    async def list_duplicates(self, *, db_session: Optional[AsyncSession] = None) -> list[dict[str, Any]]:
        if db_session:
            return await tracking_duplicate_manager.list_duplicates(db_session)
        async with get_db_session() as session:
            return await tracking_duplicate_manager.list_duplicates(session)

    async def resolve_duplicate(
        self, relationship_id: str, req: DuplicateResolutionRequest, *, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        if db_session:
            return await tracking_duplicate_manager.resolve_duplicate(db_session, relationship_id, req)
        async with get_db_session() as session:
            return await tracking_duplicate_manager.resolve_duplicate(session, relationship_id, req)

    async def handle_canonical_job_merge(
        self,
        *,
        surviving_job_id: str,
        superseded_job_id: str,
        reason: str = "Canonical job duplicate merge",
        db_session: Optional[AsyncSession] = None,
    ) -> list[str]:
        if db_session:
            return await tracking_record_registry.handle_canonical_job_merge(
                db_session, surviving_job_id=surviving_job_id, superseded_job_id=superseded_job_id, reason=reason
            )
        async with get_db_session() as session:
            return await tracking_record_registry.handle_canonical_job_merge(
                session, surviving_job_id=surviving_job_id, superseded_job_id=superseded_job_id, reason=reason
            )

    async def handle_canonical_job_split(
        self,
        *,
        source_job_id: str,
        new_job_id: str,
        target_tracking_record_ids: Optional[list[str]] = None,
        reason: str = "Canonical job split",
        db_session: Optional[AsyncSession] = None,
    ) -> list[str]:
        if db_session:
            return await tracking_record_registry.handle_canonical_job_split(
                db_session,
                source_job_id=source_job_id,
                new_job_id=new_job_id,
                target_tracking_record_ids=target_tracking_record_ids,
                reason=reason,
            )
        async with get_db_session() as session:
            return await tracking_record_registry.handle_canonical_job_split(
                session,
                source_job_id=source_job_id,
                new_job_id=new_job_id,
                target_tracking_record_ids=target_tracking_record_ids,
                reason=reason,
            )

    async def sync_job_posting_closure(
        self,
        *,
        canonical_job_id: str,
        new_posting_status: str,
        reason: str = "Stage 30 job closure check",
        db_session: Optional[AsyncSession] = None,
    ) -> list[str]:
        if db_session:
            return await tracking_record_registry.sync_job_posting_closure(
                db_session, canonical_job_id=canonical_job_id, new_posting_status=new_posting_status, reason=reason
            )
        async with get_db_session() as session:
            return await tracking_record_registry.sync_job_posting_closure(
                session, canonical_job_id=canonical_job_id, new_posting_status=new_posting_status, reason=reason
            )

    async def list_attention_items(
        self, *, status: Optional[str] = "open", applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> list[dict[str, Any]]:
        if db_session:
            await attention_queue_manager.scan_and_refresh_queue(db_session, applicant_profile_id=applicant_profile_id)
            return await attention_queue_manager.list_attention_items(
                db_session, status=status, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            await attention_queue_manager.scan_and_refresh_queue(session, applicant_profile_id=applicant_profile_id)
            return await attention_queue_manager.list_attention_items(
                session, status=status, applicant_profile_id=applicant_profile_id
            )

    async def resolve_attention_item(
        self, item_id: str, actor: str = "user", *, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        if db_session:
            return await attention_queue_manager.resolve_item(db_session, item_id, actor=actor)
        async with get_db_session() as session:
            return await attention_queue_manager.resolve_item(session, item_id, actor=actor)

    async def list_follow_ups(
        self, *, applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> list[dict[str, Any]]:
        if db_session:
            return await follow_up_queue_manager.refresh_follow_up_queue(
                db_session, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await follow_up_queue_manager.refresh_follow_up_queue(
                session, applicant_profile_id=applicant_profile_id
            )

    async def request_follow_up(
        self,
        tracking_record_id: str,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await follow_up_queue_manager.request_manual_follow_up(
                db_session, tracking_record_id, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await follow_up_queue_manager.request_manual_follow_up(
                session, tracking_record_id, applicant_profile_id=applicant_profile_id
            )

    async def apply_follow_up_action(
        self, follow_up_id: str, req: FollowUpActionRequest, *, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        if db_session:
            return await follow_up_queue_manager.apply_follow_up_action(db_session, follow_up_id, req)
        async with get_db_session() as session:
            return await follow_up_queue_manager.apply_follow_up_action(session, follow_up_id, req)

    async def create_reminder(
        self,
        tracking_record_id: str,
        req: ReminderCreateRequest,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await follow_up_queue_manager.create_reminder(
                db_session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await follow_up_queue_manager.create_reminder(
                session, tracking_record_id, req, applicant_profile_id=applicant_profile_id
            )

    async def get_analytics_overview(
        self, *, applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> TrackingAnalyticsOverviewSchema:
        if db_session:
            return await tracking_analytics_engine.get_overview(
                db_session, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await tracking_analytics_engine.get_overview(
                session, applicant_profile_id=applicant_profile_id
            )

    async def get_analytics_funnel(
        self, *, applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        if db_session:
            return await tracking_analytics_engine.get_funnel(
                db_session, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await tracking_analytics_engine.get_funnel(
                session, applicant_profile_id=applicant_profile_id
            )

    async def get_analytics_cohorts(
        self, *, applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> list[dict[str, Any]]:
        if db_session:
            return await tracking_analytics_engine.get_cohorts(
                db_session, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await tracking_analytics_engine.get_cohorts(
                session, applicant_profile_id=applicant_profile_id
            )

    async def get_analytics_dimension(
        self, dimension: str, *, applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> list[dict[str, Any]]:
        if db_session:
            return await tracking_analytics_engine.get_dimension_metrics(
                db_session, dimension, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await tracking_analytics_engine.get_dimension_metrics(
                session, dimension, applicant_profile_id=applicant_profile_id
            )

    async def get_agent_productivity(
        self, *, applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        if db_session:
            return await tracking_analytics_engine.get_agent_productivity(
                db_session, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await tracking_analytics_engine.get_agent_productivity(
                session, applicant_profile_id=applicant_profile_id
            )

    async def get_aging_metrics(
        self, *, applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        if db_session:
            return await tracking_analytics_engine.get_aging_metrics(
                db_session, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await tracking_analytics_engine.get_aging_metrics(
                session, applicant_profile_id=applicant_profile_id
            )

    async def export_analytics(
        self,
        *,
        export_format: str = "json",
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        if db_session:
            return await tracking_analytics_engine.export_report(
                db_session, export_format=export_format, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await tracking_analytics_engine.export_report(
                session, export_format=export_format, applicant_profile_id=applicant_profile_id
            )

    async def get_settings(self, *, db_session: Optional[AsyncSession] = None) -> dict[str, Any]:
        async def _op(s: AsyncSession) -> dict[str, Any]:
            st = await s.get(TrackingSettingsModel, "default")
            if not st:
                st = TrackingSettingsModel(id="default")
                s.add(st)
                await s.flush()
            return self._settings_dict(st)

        if db_session:
            return await _op(db_session)
        async with get_db_session() as session:
            return await _op(session)

    async def update_settings(
        self, req: TrackingSettingsUpdateRequest, *, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        async def _op(s: AsyncSession) -> dict[str, Any]:
            st = await s.get(TrackingSettingsModel, "default")
            if not st:
                st = TrackingSettingsModel(id="default")
                s.add(st)
                await s.flush()
            for field, val in req.model_dump(exclude_none=True).items():
                setattr(st, field, val)
            st.updated_at = datetime.now(UTC)
            await s.flush()
            return self._settings_dict(st)

        if db_session:
            return await _op(db_session)
        async with get_db_session() as session:
            return await _op(session)

    async def get_diagnostics(self, *, db_session: Optional[AsyncSession] = None) -> dict[str, Any]:
        if db_session:
            return await tracking_reliability_manager.get_diagnostics(db_session)
        async with get_db_session() as session:
            return await tracking_reliability_manager.get_diagnostics(session)

    async def recover_startup(
        self, *, applicant_profile_id: Optional[str] = None, db_session: Optional[AsyncSession] = None
    ) -> dict[str, Any]:
        if db_session:
            return await tracking_reliability_manager.recover_and_reconcile_startup(
                db_session, applicant_profile_id=applicant_profile_id
            )
        async with get_db_session() as session:
            return await tracking_reliability_manager.recover_and_reconcile_startup(
                session, applicant_profile_id=applicant_profile_id
            )

    async def build_stage37_40_contracts(
        self,
        tracking_record_id: str,
        *,
        applicant_profile_id: Optional[str] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> dict[str, Any]:
        """Produces clean typed Stage 37–40 boundary contexts without executing future actions."""
        async def _op(s: AsyncSession) -> dict[str, Any]:
            rec = await tracking_record_registry.get_record(
                s, tracking_record_id, applicant_profile_id=applicant_profile_id
            )
            elig, _ = follow_up_queue_manager.evaluate_eligibility(rec)
            latest_resp = (
                await s.execute(
                    select(TrackingEmployerResponseModel)
                    .where(TrackingEmployerResponseModel.tracking_record_id == rec.id)
                    .order_by(desc(TrackingEmployerResponseModel.responded_at))
                    .limit(1)
                )
            ).scalar_one_or_none()
            latest_iv = (
                await s.execute(
                    select(TrackingInterviewRoundModel)
                    .where(TrackingInterviewRoundModel.tracking_record_id == rec.id)
                    .order_by(desc(TrackingInterviewRoundModel.round_number))
                    .limit(1)
                )
            ).scalar_one_or_none()
            latest_offer = (
                await s.execute(
                    select(TrackingOfferModel)
                    .where(TrackingOfferModel.tracking_record_id == rec.id)
                    .order_by(desc(TrackingOfferModel.received_at))
                    .limit(1)
                )
            ).scalar_one_or_none()

            s37 = Stage37ResponseDraftingContextContract(
                tracking_record_id=rec.id,
                employer_name=rec.employer_name,
                job_title=rec.job_title,
                employer_stage=rec.employer_stage,
                application_outcome=rec.application_outcome,
                do_not_contact=rec.do_not_contact,
                follow_up_eligibility=elig.value,
                latest_response_summary=latest_resp.summary if latest_resp else None,
            ).model_dump(mode="json")

            s38 = (
                Stage38InterviewPreparationContextContract(
                    tracking_record_id=rec.id,
                    interview_round_id=latest_iv.id,
                    canonical_job_id=rec.canonical_job_id,
                    employer_name=rec.employer_name,
                    job_title=rec.job_title,
                    round_type=latest_iv.round_type,
                    scheduled_at=latest_iv.scheduled_at,
                    dossier_version=rec.dossier_version,
                    resume_version=rec.resume_version,
                ).model_dump(mode="json")
                if latest_iv
                else None
            )

            s39 = (
                Stage39OfferEvaluationContextContract(
                    tracking_record_id=rec.id,
                    offer_id=latest_offer.id,
                    employer_name=rec.employer_name,
                    job_title=rec.job_title,
                    base_salary=latest_offer.base_salary,
                    currency=latest_offer.currency,
                    response_deadline=latest_offer.response_deadline,
                    offer_status=latest_offer.offer_status,
                ).model_dump(mode="json")
                if latest_offer
                else None
            )

            s40 = Stage40OutcomeFeedbackSignalContract(
                tracking_record_id=rec.id,
                career_strategy_id=rec.career_strategy_id,
                role_family=rec.role_family,
                source_platform=rec.source_platform,
                reached_response=bool(latest_resp) or rec.employer_stage not in {"not_yet_known", "application_received"},
                reached_interview=bool(latest_iv) or rec.employer_stage in {"interview_invited", "interview_in_progress", "interview_completed", "final_round", "offer_extended"},
                reached_offer=bool(latest_offer) or rec.employer_stage == "offer_extended",
                final_outcome=rec.application_outcome,
                provenance_status=rec.provenance_status,
            ).model_dump(mode="json")

            return {
                "stage37_response_context": s37,
                "stage38_interview_context": s38,
                "stage39_offer_context": s39,
                "stage40_feedback_signal": s40,
            }

        if db_session:
            return await _op(db_session)
        async with get_db_session() as session:
            return await _op(session)

    def _settings_dict(self, st: TrackingSettingsModel) -> dict[str, Any]:
        return {
            "portal_monitoring_enabled": st.portal_monitoring_enabled,
            "portal_check_interval_minutes": st.portal_check_interval_minutes,
            "respect_rate_limits": st.respect_rate_limits,
            "stale_application_days": st.stale_application_days,
            "default_follow_up_days": st.default_follow_up_days,
            "small_sample_threshold": st.small_sample_threshold,
            "notify_in_app": st.notify_in_app,
            "notify_windows_desktop": st.notify_windows_desktop,
            "privacy_sanitize_notifications": st.privacy_sanitize_notifications,
            "updated_at": st.updated_at.isoformat() if st.updated_at else None,
        }


application_tracking_service = ApplicationTrackingService()
