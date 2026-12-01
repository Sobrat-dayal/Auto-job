"""Authenticated REST API endpoints for Stage 35 Autonomous Job Application Tracking & Analytics."""

from __future__ import annotations

from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import AuthDep, get_session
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
    TagAssignRequest,
    TrackingAnalyticsOverviewSchema,
    TrackingCorrectionRequest,
    TrackingDetailResponse,
    TrackingListResponse,
    TrackingRecordSchema,
    TrackingSettingsUpdateRequest,
    WithdrawalRequest,
)
from app.recruitment.applications.tracking.errors import TrackingError
from app.recruitment.applications.tracking.service import application_tracking_service

router = APIRouter(prefix="/application-tracking", tags=["application-tracking"])


class CanonicalJobMergeSyncRequest(BaseModel):
    surviving_job_id: str
    superseded_job_id: str
    reason: str = "Canonical job duplicate merge"


class CanonicalJobSplitSyncRequest(BaseModel):
    source_job_id: str
    new_job_id: str
    target_tracking_record_ids: Optional[list[str]] = None
    reason: str = "Canonical job split"


class CanonicalJobPostingSyncRequest(BaseModel):
    canonical_job_id: str
    new_posting_status: str
    reason: str = "Stage 30 posting closure check"


def _actor_id(auth: Any) -> str:
    return getattr(auth, "user_id", None) or getattr(auth, "actor_id", "default_user")


def _raise_http(exc: TrackingError) -> None:
    raise HTTPException(
        status_code=exc.status_code,
        detail={"error_code": exc.error_code, "message": str(exc)},
    ) from exc


# ---------------------------------------------------------------------------
# Overview & Records
# ---------------------------------------------------------------------------


@router.get("/overview", response_model=TrackingAnalyticsOverviewSchema)
async def get_tracking_overview(
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> TrackingAnalyticsOverviewSchema:
    return await application_tracking_service.get_analytics_overview(
        applicant_profile_id=applicant_profile_id, db_session=session
    )


@router.get("/records", response_model=TrackingListResponse)
async def list_tracking_records(
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    operational_state: Optional[str] = Query(default=None),
    employer_stage: Optional[str] = Query(default=None),
    application_outcome: Optional[str] = Query(default=None),
    provenance_status: Optional[str] = Query(default=None),
    source_platform: Optional[str] = Query(default=None),
    include_superseded: bool = Query(default=False),
    include_archived: bool = Query(default=False),
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    session: AsyncSession = Depends(get_session),
) -> TrackingListResponse:
    return await application_tracking_service.list_records(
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
        db_session=session,
    )


@router.post("/records", response_model=TrackingRecordSchema)
async def create_manual_tracking_record(
    req: ManualTrackingRecordCreateRequest,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> TrackingRecordSchema:
    try:
        return await application_tracking_service.create_manual_record(req, db_session=session)
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/sync-stage34")
async def sync_stage34_submissions(
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return await application_tracking_service.sync_stage34_submissions(
        applicant_profile_id=applicant_profile_id, db_session=session
    )


@router.post("/records/sync-stage34/{submission_intent_id}", response_model=TrackingRecordSchema)
async def ingest_single_stage34_submission(
    submission_intent_id: str,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> TrackingRecordSchema:
    try:
        return await application_tracking_service.ingest_stage34_submission(
            submission_intent_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.get("/records/{tracking_record_id}", response_model=TrackingDetailResponse)
async def get_tracking_record_detail(
    tracking_record_id: str,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> TrackingDetailResponse:
    try:
        return await application_tracking_service.get_record_detail(
            tracking_record_id, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.patch("/records/{tracking_record_id}/status", response_model=TrackingRecordSchema)
async def update_tracking_status_manual(
    tracking_record_id: str,
    req: ManualStatusUpdateRequest,
    auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> TrackingRecordSchema:
    try:
        if req.actor == "user":
            req.actor = _actor_id(auth)
        return await application_tracking_service.update_status_manual(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/corrections", response_model=TrackingDetailResponse)
async def apply_tracking_correction(
    tracking_record_id: str,
    req: TrackingCorrectionRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> TrackingDetailResponse:
    try:
        return await application_tracking_service.apply_correction(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/resolve-conflict", response_model=TrackingRecordSchema)
async def resolve_tracking_conflict(
    tracking_record_id: str,
    req: ConflictResolutionRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> TrackingRecordSchema:
    try:
        return await application_tracking_service.resolve_conflict(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/rebuild-projection")
async def rebuild_tracking_projection(
    tracking_record_id: str,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.rebuild_projection(
            tracking_record_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


# ---------------------------------------------------------------------------
# Portals & Stage 36-40 Typed Boundary Hooks
# ---------------------------------------------------------------------------


@router.post("/portals/check")
async def check_portal_statuses(
    req: PortalStatusCheckRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.check_portal_statuses(
            req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/integrations/stage36-email-intake")
async def ingest_stage36_email_contract(
    contract: Stage36EmailIntakeContract,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.ingest_stage36_email_contract(
            contract, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.get("/records/{tracking_record_id}/downstream-contracts")
async def get_downstream_contracts(
    tracking_record_id: str,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.build_stage37_40_contracts(
            tracking_record_id, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


# ---------------------------------------------------------------------------
# Lifecycle Events: Responses, Assessments, Interviews, Offers, Withdrawals, Notes, Tags
# ---------------------------------------------------------------------------


@router.post("/records/{tracking_record_id}/responses")
async def record_employer_response(
    tracking_record_id: str,
    req: EmployerResponseCreateRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.record_employer_response(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/assessments")
async def record_assessment(
    tracking_record_id: str,
    req: AssessmentCreateRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.record_assessment(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.patch("/records/{tracking_record_id}/assessments/{assessment_id}")
async def update_assessment(
    tracking_record_id: str,
    assessment_id: str,
    req: AssessmentUpdateRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.update_assessment(
            tracking_record_id, assessment_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/interviews")
async def record_interview(
    tracking_record_id: str,
    req: InterviewRoundCreateRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.record_interview(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.patch("/records/{tracking_record_id}/interviews/{interview_id}")
async def update_interview(
    tracking_record_id: str,
    interview_id: str,
    req: InterviewRoundUpdateRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.update_interview(
            tracking_record_id, interview_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/offers")
async def record_offer(
    tracking_record_id: str,
    req: OfferCreateRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.record_offer(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/offers/{offer_id}/decide")
async def apply_offer_decision(
    tracking_record_id: str,
    offer_id: str,
    req: OfferDecisionRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.apply_offer_decision(
            tracking_record_id, offer_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/withdraw")
async def record_withdrawal(
    tracking_record_id: str,
    req: WithdrawalRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.record_withdrawal(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/notes")
async def add_tracking_note(
    tracking_record_id: str,
    req: NoteCreateRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.add_note(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/tags")
async def assign_tracking_tag(
    tracking_record_id: str,
    req: TagAssignRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.assign_tag(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


# ---------------------------------------------------------------------------
# Imports, Duplicates & Stage 27 Identity Hooks
# ---------------------------------------------------------------------------


@router.post("/imports/preview")
async def preview_tracking_import(
    req: ImportPreviewRequest,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.preview_import(req, db_session=session)
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/imports/{batch_id}/confirm")
async def confirm_tracking_import(
    batch_id: str,
    req: ImportConfirmRequest,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.confirm_import(batch_id, req, db_session=session)
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/duplicates/scan")
async def scan_duplicates(
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    items = await application_tracking_service.scan_duplicates(
        applicant_profile_id=applicant_profile_id, db_session=session
    )
    return {"items": items, "count": len(items)}


@router.get("/duplicates")
async def list_duplicates(
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return await application_tracking_service.list_duplicates(db_session=session)


@router.post("/duplicates/{relationship_id}/resolve")
async def resolve_duplicate(
    relationship_id: str,
    req: DuplicateResolutionRequest,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.resolve_duplicate(
            relationship_id, req, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/canonical-jobs/merge-sync")
async def sync_canonical_job_merge(
    req: CanonicalJobMergeSyncRequest,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    updated = await application_tracking_service.handle_canonical_job_merge(
        surviving_job_id=req.surviving_job_id,
        superseded_job_id=req.superseded_job_id,
        reason=req.reason,
        db_session=session,
    )
    return {"updated_tracking_record_ids": updated, "count": len(updated)}


@router.post("/canonical-jobs/split-sync")
async def sync_canonical_job_split(
    req: CanonicalJobSplitSyncRequest,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    updated = await application_tracking_service.handle_canonical_job_split(
        source_job_id=req.source_job_id,
        new_job_id=req.new_job_id,
        target_tracking_record_ids=req.target_tracking_record_ids,
        reason=req.reason,
        db_session=session,
    )
    return {"updated_tracking_record_ids": updated, "count": len(updated)}


@router.post("/canonical-jobs/posting-status-sync")
async def sync_canonical_job_posting_status(
    req: CanonicalJobPostingSyncRequest,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    updated = await application_tracking_service.sync_job_posting_closure(
        canonical_job_id=req.canonical_job_id,
        new_posting_status=req.new_posting_status,
        reason=req.reason,
        db_session=session,
    )
    return {"updated_tracking_record_ids": updated, "count": len(updated)}


# ---------------------------------------------------------------------------
# Attention, Follow-Up Queue & Reminders
# ---------------------------------------------------------------------------


@router.get("/attention")
async def list_attention_items(
    _auth: AuthDep,
    status: Optional[str] = Query(default="open"),
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return await application_tracking_service.list_attention_items(
        status=status, applicant_profile_id=applicant_profile_id, db_session=session
    )


@router.post("/attention/{item_id}/resolve")
async def resolve_attention_item(
    item_id: str,
    auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.resolve_attention_item(
            item_id, actor=_actor_id(auth), db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.get("/follow-ups")
async def list_follow_ups(
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return await application_tracking_service.list_follow_ups(
        applicant_profile_id=applicant_profile_id, db_session=session
    )


@router.post("/records/{tracking_record_id}/follow-up")
async def request_manual_follow_up(
    tracking_record_id: str,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.request_follow_up(
            tracking_record_id, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/follow-ups/{follow_up_id}/action")
async def apply_follow_up_action(
    follow_up_id: str,
    req: FollowUpActionRequest,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.apply_follow_up_action(
            follow_up_id, req, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


@router.post("/records/{tracking_record_id}/reminders")
async def create_tracking_reminder(
    tracking_record_id: str,
    req: ReminderCreateRequest,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    try:
        return await application_tracking_service.create_reminder(
            tracking_record_id, req, applicant_profile_id=applicant_profile_id, db_session=session
        )
    except TrackingError as exc:
        _raise_http(exc)


# ---------------------------------------------------------------------------
# Analytics, Settings & Diagnostics
# ---------------------------------------------------------------------------


@router.get("/analytics/funnel")
async def get_analytics_funnel(
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return await application_tracking_service.get_analytics_funnel(
        applicant_profile_id=applicant_profile_id, db_session=session
    )


@router.get("/analytics/cohorts")
async def get_analytics_cohorts(
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return await application_tracking_service.get_analytics_cohorts(
        applicant_profile_id=applicant_profile_id, db_session=session
    )


@router.get("/analytics/dimension/{dimension}")
async def get_analytics_dimension(
    dimension: str,
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    return await application_tracking_service.get_analytics_dimension(
        dimension, applicant_profile_id=applicant_profile_id, db_session=session
    )


@router.get("/analytics/agent-productivity")
async def get_agent_productivity(
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return await application_tracking_service.get_agent_productivity(
        applicant_profile_id=applicant_profile_id, db_session=session
    )


@router.get("/analytics/aging")
async def get_aging_metrics(
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return await application_tracking_service.get_aging_metrics(
        applicant_profile_id=applicant_profile_id, db_session=session
    )


@router.get("/analytics/export")
async def export_analytics_report(
    _auth: AuthDep,
    format: str = Query(default="json"),
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return await application_tracking_service.export_analytics(
        export_format=format, applicant_profile_id=applicant_profile_id, db_session=session
    )


@router.get("/settings")
async def get_tracking_settings(
    _auth: AuthDep, session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    return await application_tracking_service.get_settings(db_session=session)


@router.put("/settings")
async def update_tracking_settings(
    req: TrackingSettingsUpdateRequest,
    _auth: AuthDep,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return await application_tracking_service.update_settings(req, db_session=session)


@router.get("/diagnostics")
async def get_tracking_diagnostics(
    _auth: AuthDep, session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    return await application_tracking_service.get_diagnostics(db_session=session)


@router.post("/recover")
async def run_startup_recovery(
    _auth: AuthDep,
    applicant_profile_id: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    return await application_tracking_service.recover_startup(
        applicant_profile_id=applicant_profile_id, db_session=session
    )
