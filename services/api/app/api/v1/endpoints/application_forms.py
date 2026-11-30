"""Authenticated REST API endpoints for Stage 32 Application Form Intelligence Engine."""

from __future__ import annotations

from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import AuthDep, get_session
from app.db.models import (
    ApplicationFormAuditEventModel,
    ApplicationFormCheckpointModel,
    ApplicationFormErrorModel,
    ApplicationFormSessionModel,
    ApplicationFormSnapshotModel,
    ApplicationFormVersionModel,
)
from app.recruitment.applications.form_intelligence.contracts import (
    FieldMappingSchema,
    FormFieldSchema,
    FormInspectionSummarySchema,
    FormInspectRequest,
    FormIntelligenceSettingsConfig,
    FormOverviewStats,
    FormReadinessReportSchema,
    FormSnapshotSchema,
    MappingConflictSchema,
    MappingReviewRequest,
    MissingInformationSchema,
    PortalAdapterDescriptor,
    ReviewQueueItemSchema,
    SensitiveQuestionSchema,
)
from app.recruitment.applications.form_intelligence.errors import (
    AuthorizationBlockedError,
    EmergencyStopBlockedError,
    FormFieldNotFoundError,
    FormIntelligenceError,
    FormSnapshotNotFoundError,
    InspectionNotFoundError,
    OriginSecurityBlockedError,
    PortalAccessRestrictedError,
)
from app.recruitment.applications.form_intelligence.service import form_intelligence_service

router = APIRouter(prefix="/application-forms", tags=["application-forms"])


@router.get("/status", response_model=FormOverviewStats)
async def get_form_intelligence_status(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FormOverviewStats:
    """Returns real-time Stage 32 Application Form Intelligence telemetry and invariants."""
    return await form_intelligence_service.get_overview_stats(session)


@router.get("/portals", response_model=list[PortalAdapterDescriptor])
async def list_portals(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[PortalAdapterDescriptor]:
    """Lists supported and recognized application portal descriptors."""
    return await form_intelligence_service.list_portals(session)


@router.get("/portals/{portal_id}", response_model=PortalAdapterDescriptor)
async def get_portal(
    portal_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PortalAdapterDescriptor:
    """Retrieves detailed capabilities and limitations for a portal adapter."""
    p = await form_intelligence_service.get_portal(session, portal_id)
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Portal '{portal_id}' not found.")
    return p


@router.get("/sessions", response_model=list[dict])
async def list_form_sessions(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict]:
    """Lists recent portal inspection sessions without leaking cookies/secrets."""
    res = await session.execute(
        select(ApplicationFormSessionModel).order_by(ApplicationFormSessionModel.last_activity_at.desc()).limit(50)
    )
    return [
        {
            "id": s.id,
            "intent_id": s.intent_id,
            "portal_id": s.portal_id,
            "origin": s.origin,
            "current_url": s.current_url,
            "inspection_mode": s.inspection_mode,
            "auth_state": s.auth_state,
            "status": s.status,
            "form_version": s.form_version,
            "last_activity_at": s.last_activity_at.isoformat(),
        }
        for s in res.scalars().all()
    ]


@router.post("/intents/{intent_id}/inspect", response_model=FormInspectionSummarySchema, status_code=status.HTTP_201_CREATED)
async def inspect_intent_form(
    intent_id: str,
    req: FormInspectRequest,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FormInspectionSummarySchema:
    """Executes authorized hybrid DOM/AX/visual inspection and local applicant mapping for a Stage 31 intent.
    Strictly performs read-only/passive observation; never fills or submits forms.
    """
    try:
        return await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent_id,
            actor_id=_auth.user_id,
            req=req,
        )
    except EmergencyStopBlockedError as ex:
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail=str(ex))
    except (OriginSecurityBlockedError, AuthorizationBlockedError) as ex:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(ex))
    except PortalAccessRestrictedError as ex:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(ex))
    except InspectionNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))
    except FormIntelligenceError as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex))


@router.get("/inspections", response_model=list[FormInspectionSummarySchema])
async def list_inspections(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    intent_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
) -> list[FormInspectionSummarySchema]:
    return await form_intelligence_service.list_inspections(session, intent_id=intent_id, limit=limit)


@router.get("/inspections/{inspection_id}", response_model=FormInspectionSummarySchema)
async def get_inspection(
    inspection_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FormInspectionSummarySchema:
    try:
        return await form_intelligence_service.get_inspection(session, inspection_id)
    except InspectionNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.post("/inspections/{inspection_id}/cancel", response_model=FormInspectionSummarySchema)
async def cancel_inspection(
    inspection_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    reason: str = Query("Cancelled by user"),
) -> FormInspectionSummarySchema:
    try:
        return await form_intelligence_service.cancel_inspection(
            session, inspection_id, reason=reason, actor=_auth.user_id
        )
    except InspectionNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.post("/inspections/{inspection_id}/resume", response_model=dict)
async def resume_inspection(
    inspection_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict:
    try:
        return await form_intelligence_service.resume_inspection(session, inspection_id)
    except InspectionNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/inspections/{inspection_id}/snapshots", response_model=list[dict])
async def list_inspection_snapshots(
    inspection_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict]:
    res = await session.execute(
        select(ApplicationFormSnapshotModel).where(ApplicationFormSnapshotModel.inspection_id == inspection_id)
    )
    return [
        {
            "id": s.id,
            "version_number": s.version_number,
            "form_fingerprint": s.form_fingerprint,
            "coverage_state": s.coverage_state,
            "is_stale": s.is_stale,
            "observation_timestamp": s.observation_timestamp.isoformat(),
        }
        for s in res.scalars().all()
    ]


@router.get("/inspections/{inspection_id}/checkpoints", response_model=list[dict])
async def list_inspection_checkpoints(
    inspection_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict]:
    res = await session.execute(
        select(ApplicationFormCheckpointModel)
        .where(ApplicationFormCheckpointModel.inspection_id == inspection_id)
        .order_by(ApplicationFormCheckpointModel.sequence_index.asc())
    )
    return [
        {
            "id": c.id,
            "milestone_name": c.milestone_name,
            "sequence_index": c.sequence_index,
            "state_hash": c.state_hash,
            "is_recoverable": c.is_recoverable,
            "created_at": c.created_at.isoformat(),
        }
        for c in res.scalars().all()
    ]


@router.get("/inspections/{inspection_id}/events", response_model=list[dict])
async def list_inspection_events(
    inspection_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict]:
    res = await session.execute(
        select(ApplicationFormAuditEventModel)
        .where(ApplicationFormAuditEventModel.inspection_id == inspection_id)
        .order_by(ApplicationFormAuditEventModel.created_at.desc())
    )
    return [
        {
            "id": e.id,
            "event_type": e.event_type,
            "actor": e.actor,
            "severity": e.severity,
            "message": e.message,
            "details": e.details_json,
            "created_at": e.created_at.isoformat(),
        }
        for e in res.scalars().all()
    ]


@router.get("/forms/{form_id}", response_model=FormSnapshotSchema)
async def get_form_snapshot(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FormSnapshotSchema:
    try:
        return await form_intelligence_service.get_form_snapshot(session, form_id)
    except FormSnapshotNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/forms/{form_id}/structure", response_model=FormSnapshotSchema)
async def get_form_structure(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FormSnapshotSchema:
    try:
        return await form_intelligence_service.get_form_snapshot(session, form_id)
    except FormSnapshotNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/forms/{form_id}/steps", response_model=list[dict])
async def get_form_steps(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict]:
    nav = await form_intelligence_service.get_form_navigation(session, form_id)
    return nav["steps"]


@router.get("/forms/{form_id}/fields", response_model=list[FormFieldSchema])
async def get_form_fields(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[FormFieldSchema]:
    try:
        snap = await form_intelligence_service.get_form_snapshot(session, form_id)
        return snap.fields
    except FormSnapshotNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/forms/{form_id}/conditions", response_model=list[dict])
async def get_form_conditions(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict]:
    try:
        snap = await form_intelligence_service.get_form_snapshot(session, form_id)
        return [c.model_dump(mode="json") for c in snap.conditions]
    except FormSnapshotNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/forms/{form_id}/navigation", response_model=dict)
async def get_form_navigation(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict:
    try:
        return await form_intelligence_service.get_form_navigation(session, form_id)
    except FormSnapshotNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/fields/{field_id}", response_model=FormFieldSchema)
async def get_field(
    field_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FormFieldSchema:
    try:
        return await form_intelligence_service.get_field_detail(session, field_id)
    except FormFieldNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/fields/{field_id}/evidence", response_model=dict)
async def get_field_evidence(
    field_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict:
    try:
        fld = await form_intelligence_service.get_field_detail(session, field_id)
        return {
            "field_id": fld.id,
            "hybrid_confidence": fld.hybrid_confidence.value,
            "structural_evidence": [s.model_dump(mode="json") for s in fld.structural_evidence],
            "visual_evidence": [v.model_dump(mode="json") for v in fld.visual_evidence],
        }
    except FormFieldNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/fields/{field_id}/locators", response_model=list[dict])
async def get_field_locators(
    field_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict]:
    try:
        fld = await form_intelligence_service.get_field_detail(session, field_id)
        return [loc.model_dump(mode="json") for loc in fld.locators]
    except FormFieldNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/forms/{form_id}/mappings", response_model=list[FieldMappingSchema])
async def get_form_mappings(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[FieldMappingSchema]:
    return await form_intelligence_service.get_form_mappings(session, form_id)


@router.post("/mappings/{mapping_id}/review", response_model=FieldMappingSchema)
async def review_mapping(
    mapping_id: str,
    req: MappingReviewRequest,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FieldMappingSchema:
    try:
        return await form_intelligence_service.review_mapping(session, mapping_id, req)
    except FormFieldNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/forms/{form_id}/missing-information", response_model=list[MissingInformationSchema])
async def get_form_missing_info(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[MissingInformationSchema]:
    return await form_intelligence_service.get_missing_information(session, form_id)


@router.get("/forms/{form_id}/sensitive-questions", response_model=list[SensitiveQuestionSchema])
async def get_form_sensitive_questions(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[SensitiveQuestionSchema]:
    return await form_intelligence_service.get_sensitive_questions(session, form_id)


@router.get("/forms/{form_id}/conflicts", response_model=list[MappingConflictSchema])
async def get_form_conflicts(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[MappingConflictSchema]:
    return await form_intelligence_service.get_mapping_conflicts(session, form_id)


@router.get("/forms/{form_id}/readiness", response_model=Optional[FormReadinessReportSchema])
async def get_form_readiness(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Optional[FormReadinessReportSchema]:
    return await form_intelligence_service.get_readiness_report(session, form_id)


@router.post("/forms/{form_id}/validate", response_model=dict)
async def validate_form_viewport_and_locators(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    viewport: Optional[dict[str, Any]] = None,
) -> dict:
    try:
        return await form_intelligence_service.invalidate_visual_and_locators_on_change(
            session, form_id, viewport or {}
        )
    except FormSnapshotNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/forms/{form_id}/versions", response_model=list[dict])
async def get_form_versions(
    form_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict]:
    res = await session.execute(
        select(ApplicationFormVersionModel)
        .where(ApplicationFormVersionModel.snapshot_id == form_id)
        .order_by(ApplicationFormVersionModel.version_number.desc())
    )
    return [
        {
            "id": v.id,
            "version_number": v.version_number,
            "form_fingerprint": v.form_fingerprint,
            "diff_summary": v.diff_summary_json,
            "change_reason": v.change_reason,
            "created_at": v.created_at.isoformat(),
        }
        for v in res.scalars().all()
    ]


@router.get("/review-queue", response_model=list[ReviewQueueItemSchema])
async def list_review_queue(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    status_filter: Optional[str] = Query(None, alias="status"),
) -> list[ReviewQueueItemSchema]:
    return await form_intelligence_service.list_review_queue(session, status_filter=status_filter)


@router.get("/diagnostics", response_model=dict)
async def get_form_diagnostics(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict:
    err_res = await session.execute(
        select(ApplicationFormErrorModel).order_by(ApplicationFormErrorModel.created_at.desc()).limit(25)
    )
    audit_res = await session.execute(
        select(ApplicationFormAuditEventModel).order_by(ApplicationFormAuditEventModel.created_at.desc()).limit(30)
    )
    return {
        "engine_status": "operational",
        "stage_boundary": "stage_32_read_only_inspection_only",
        "forms_filled": 0,
        "submissions_executed": 0,
        "recent_errors": [
            {
                "id": e.id,
                "inspection_id": e.inspection_id,
                "error_code": e.error_code,
                "category": e.category,
                "message": e.message,
                "created_at": e.created_at.isoformat(),
            }
            for e in err_res.scalars().all()
        ],
        "recent_audit_events": [
            {
                "id": a.id,
                "inspection_id": a.inspection_id,
                "event_type": a.event_type,
                "severity": a.severity,
                "message": a.message,
                "created_at": a.created_at.isoformat(),
            }
            for a in audit_res.scalars().all()
        ],
    }


@router.get("/settings", response_model=FormIntelligenceSettingsConfig)
async def get_settings(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FormIntelligenceSettingsConfig:
    return await form_intelligence_service.get_settings(session)


@router.put("/settings", response_model=FormIntelligenceSettingsConfig)
async def update_settings(
    cfg: FormIntelligenceSettingsConfig,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FormIntelligenceSettingsConfig:
    return await form_intelligence_service.update_settings(session, cfg)
