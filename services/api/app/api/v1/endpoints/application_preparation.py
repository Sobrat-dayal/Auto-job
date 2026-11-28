"""REST API endpoints for Stage 31 Application Preparation & Workflow."""

from __future__ import annotations

from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import AuthDep, get_session
from app.recruitment.applications.preparation.contracts import (
    ApprovalDecisionRequest,
    ApprovalRequirementResponse,
    DossierResponse,
    IntentCreateRequest,
    IntentResponse,
    PreparationCheckpointResponse,
    PreparationOverviewStats,
    PreparationSettingsConfig,
    PreparationTaskResponse,
    PreflightReport,
    ReadinessEvaluationResponse,
    WorkflowPlanResponse,
)
from app.recruitment.applications.preparation.errors import (
    ApplicationPreparationError,
    DossierNotFoundError,
    EmergencyStopActiveError,
    IntentNotFoundError,
    ResourceLimitExceededError,
)
from app.recruitment.applications.preparation.service import application_preparation_service

router = APIRouter(prefix="/application-preparation", tags=["application-preparation"])


@router.get("/status", response_model=PreparationOverviewStats)
async def get_preparation_status(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PreparationOverviewStats:
    """Returns application preparation engine status, KPI metrics, and system readiness."""
    return await application_preparation_service.get_overview_stats(session)


@router.get("/intents", response_model=dict)
async def list_intents(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    applicant_profile_id: Optional[str] = Query(None, description="Filter by applicant profile ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict:
    """Lists application preparation intents with pagination and status filters."""
    items, total = await application_preparation_service.list_intents(
        session,
        owner_id=_auth.user_id,
        applicant_profile_id=applicant_profile_id,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return {
        "items": [i.model_dump(mode="json") for i in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/intents", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_intent(
    req: IntentCreateRequest,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict:
    """Creates a new application preparation intent or reuses existing intent idempotently."""
    try:
        intent, is_new = await application_preparation_service.create_intent(
            session, owner_id=_auth.user_id, req=req
        )
        data = intent.model_dump(mode="json")
        data["is_new"] = is_new
        return data
    except EmergencyStopActiveError as ex:
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail=str(ex))
    except ApplicationPreparationError as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex))


@router.get("/intents/{intent_id}", response_model=IntentResponse)
async def get_intent(
    intent_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IntentResponse:
    """Retrieves an application preparation intent by ID."""
    try:
        return await application_preparation_service.get_intent(session, intent_id)
    except IntentNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.post("/intents/{intent_id}/cancel", response_model=IntentResponse)
async def cancel_intent(
    intent_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    reason: str = Query("Cancelled by user", description="Cancellation reason"),
) -> IntentResponse:
    """Cancels an active application intent."""
    try:
        return await application_preparation_service.cancel_intent(
            session, intent_id, reason=reason, actor=_auth.user_id
        )
    except IntentNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.post("/intents/{intent_id}/prepare", response_model=DossierResponse)
async def prepare_dossier_for_intent(
    intent_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DossierResponse:
    """Prepares and versions a complete application dossier for an intent."""
    try:
        return await application_preparation_service.prepare_dossier(
            session, intent_id=intent_id, actor=_auth.user_id
        )
    except IntentNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))
    except ResourceLimitExceededError as ex:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(ex))
    except EmergencyStopActiveError as ex:
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail=str(ex))


@router.post("/preflight", response_model=PreflightReport)
async def run_preflight(
    intent_id: str = Query(..., description="Application intent ID"),
    _auth: AuthDep = None,
    session: AsyncSession = Depends(get_session),
) -> PreflightReport:
    """Executes the 14 preflight checks for an application intent."""
    try:
        return await application_preparation_service.run_preflight(session, intent_id)
    except IntentNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/dossiers", response_model=list[DossierResponse])
async def list_dossiers(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    intent_id: Optional[str] = Query(None, description="Filter by intent ID"),
) -> list[DossierResponse]:
    """Lists application dossiers."""
    return await application_preparation_service.list_dossiers(session, intent_id=intent_id)


@router.get("/dossiers/{dossier_id}", response_model=DossierResponse)
async def get_dossier(
    dossier_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DossierResponse:
    """Retrieves an application dossier by ID."""
    try:
        return await application_preparation_service.get_dossier(session, dossier_id)
    except DossierNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.post("/dossiers/{dossier_id}/export", response_model=dict)
async def export_dossier(
    dossier_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict:
    """Exports application dossier manifest and verified artifacts locally."""
    try:
        export_path = await application_preparation_service.export_dossier(session, dossier_id)
        return {"status": "exported", "dossier_id": dossier_id, "export_path": export_path}
    except DossierNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/readiness/{intent_id}", response_model=ReadinessEvaluationResponse)
@router.post("/readiness/{intent_id}/evaluate", response_model=ReadinessEvaluationResponse)
async def evaluate_readiness(
    intent_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReadinessEvaluationResponse:
    """Evaluates 10-category application readiness for an intent."""
    try:
        return await application_preparation_service.evaluate_readiness(session, intent_id)
    except IntentNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.post("/plans", response_model=WorkflowPlanResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow_plan(
    intent_id: str = Query(...),
    dossier_id: str = Query(...),
    _auth: AuthDep = None,
    session: AsyncSession = Depends(get_session),
) -> WorkflowPlanResponse:
    """Compiles a validated DAG execution plan for an intent and dossier."""
    try:
        return await application_preparation_service.create_plan(session, intent_id, dossier_id)
    except (IntentNotFoundError, DossierNotFoundError) as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))
    except ApplicationPreparationError as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex))


@router.get("/plans/{plan_id}", response_model=WorkflowPlanResponse)
async def get_workflow_plan(
    plan_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> WorkflowPlanResponse:
    """Retrieves a workflow plan by ID."""
    try:
        return await application_preparation_service.get_plan(session, plan_id)
    except ValueError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.post("/plans/{plan_id}/execute-local", response_model=WorkflowPlanResponse)
async def execute_local_plan(
    plan_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> WorkflowPlanResponse:
    """Executes permitted local preparation steps of a workflow plan."""
    try:
        return await application_preparation_service.execute_local_plan(
            session, plan_id, actor=_auth.user_id
        )
    except EmergencyStopActiveError as ex:
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail=str(ex))
    except ValueError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/approvals", response_model=list[ApprovalRequirementResponse])
async def list_approvals(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    intent_id: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
) -> list[ApprovalRequirementResponse]:
    """Lists approval gates and review requests."""
    return await application_preparation_service.list_approvals(session, intent_id=intent_id, status=status_filter)


@router.post("/approvals/{approval_id}/decision", response_model=ApprovalRequirementResponse)
async def record_approval_decision(
    approval_id: str,
    req: ApprovalDecisionRequest,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApprovalRequirementResponse:
    """Approves or denies an approval requirement."""
    try:
        req.actor = _auth.user_id
        return await application_preparation_service.record_approval_decision(session, approval_id, req)
    except ValueError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.post("/approvals/{intent_id}/revoke", response_model=dict)
async def revoke_authorization(
    intent_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    reason: str = Query("Revoked by user"),
) -> dict:
    """Revokes active approvals for an intent."""
    count = await application_preparation_service.revoke_authorization(
        session, intent_id, reason=reason, actor=_auth.user_id
    )
    return {"status": "revoked", "intent_id": intent_id, "revoked_count": count}


@router.get("/tasks", response_model=list[PreparationTaskResponse])
async def list_tasks(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    intent_id: Optional[str] = Query(None),
) -> list[PreparationTaskResponse]:
    """Lists preparation background tasks."""
    return await application_preparation_service.list_tasks(session, intent_id=intent_id)


@router.get("/tasks/{task_id}/checkpoints", response_model=list[PreparationCheckpointResponse])
async def get_task_checkpoints(
    task_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[PreparationCheckpointResponse]:
    """Retrieves checkpoints for a preparation task."""
    return await application_preparation_service.get_checkpoints(session, task_id)


@router.get("/settings", response_model=PreparationSettingsConfig)
async def get_settings(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PreparationSettingsConfig:
    """Retrieves application preparation settings and limits."""
    return await application_preparation_service.get_settings(session)


@router.put("/settings", response_model=PreparationSettingsConfig)
async def update_settings(
    settings: PreparationSettingsConfig,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PreparationSettingsConfig:
    """Updates application preparation settings and limits."""
    return await application_preparation_service.update_settings(session, settings)


@router.get("/diagnostics", response_model=dict)
async def get_diagnostics(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict:
    """Returns engine diagnostics, hardware limits, and safety invariants."""
    stats = await application_preparation_service.get_overview_stats(session)
    return {
        "status": "healthy",
        "stage": "Stage 31 - Application Preparation & Workflow",
        "phase": "Phase 7 - Autonomous Job Application Execution",
        "safety_invariants": {
            "external_submission_prohibited": True,
            "browser_form_filling_prohibited": True,
            "standing_grants_bounded": True,
            "submission_confirmed_status_reachable": False,
        },
        "system_stats": stats.model_dump(mode="json"),
    }
