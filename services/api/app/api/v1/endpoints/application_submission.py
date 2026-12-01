"""Authenticated REST API endpoints for Stage 34 Controlled Job Application Submission Engine."""

from __future__ import annotations

from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import AuthDep, get_session
from app.recruitment.applications.submission.budgets.controller import (
    submission_budget_controller,
)
from app.recruitment.applications.submission.contracts import (
    ApprovalDecisionRequest,
    DuplicateCheckSchema,
    ExecuteSubmissionRequest,
    ManualSubmissionRecordRequest,
    ReconciliationCaseSchema,
    ReconciliationCheckRequest,
    RequestApprovalPayload,
    SubmissionAttemptSchema,
    SubmissionAuthorizationMode,
    SubmissionAuthorizationStatusSchema,
    SubmissionBudgetSnapshotSchema,
    SubmissionIntentCreateRequest,
    SubmissionIntentSchema,
    SubmissionOverviewStats,
    SubmissionPreflightReportSchema,
    SubmissionPreflightRequest,
    SubmissionReceiptSchema,
    SubmissionSettingsConfig,
)
from app.recruitment.applications.submission.errors import (
    ApprovalNotFoundError,
    AttemptNotFoundError,
    BudgetExhaustedError,
    DestinationMismatchError,
    DuplicateSubmissionError,
    EmergencyStopSubmissionError,
    IntentNotFoundError,
    JobUnavailableError,
    PreflightFailedError,
    ProviderRateLimitError,
    ReconciliationNotFoundError,
    ReservationConflictError,
    SubmissionAuthorizationError,
    SubmissionError,
    SubmissionOwnershipError,
    UnsafeRetrySubmissionError,
)
from app.recruitment.applications.submission.service import application_submission_service

router = APIRouter(prefix="/application-submission", tags=["application-submission"])


def _actor_id(auth: Any) -> str:
    return getattr(auth, "user_id", None) or getattr(auth, "actor_id", "default_user")


def _map_submission_error(ex: Exception) -> HTTPException:
    if isinstance(ex, (IntentNotFoundError, AttemptNotFoundError, ApprovalNotFoundError, ReconciliationNotFoundError)):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))
    if isinstance(ex, (EmergencyStopSubmissionError, SubmissionAuthorizationError, SubmissionOwnershipError, DestinationMismatchError)):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(ex))
    if isinstance(ex, (DuplicateSubmissionError, ReservationConflictError, UnsafeRetrySubmissionError)):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(ex))
    if isinstance(ex, (BudgetExhaustedError, ProviderRateLimitError)):
        return HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(ex))
    if isinstance(ex, (PreflightFailedError, JobUnavailableError)):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex))


@router.get("/status", response_model=SubmissionOverviewStats)
async def get_submission_status(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionOverviewStats:
    return await application_submission_service.get_overview_stats(session)


@router.get("/intents", response_model=list[SubmissionIntentSchema])
async def list_submission_intents(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    applicant_profile_id: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[SubmissionIntentSchema]:
    rows = await application_submission_service.list_intents(
        session, applicant_profile_id=applicant_profile_id, state=state, limit=limit
    )
    return [await application_submission_service.serialize_intent(r) for r in rows]


@router.post("/intents", response_model=SubmissionIntentSchema, status_code=status.HTTP_201_CREATED)
async def create_submission_intent(
    req: SubmissionIntentCreateRequest,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionIntentSchema:
    actor = _actor_id(auth)
    try:
        intent = await application_submission_service.create_intent(session, req, actor_id=actor)
        return await application_submission_service.serialize_intent(intent)
    except SubmissionError as ex:
        await session.rollback()
        raise _map_submission_error(ex)


@router.get("/intents/{submission_intent_id}", response_model=SubmissionIntentSchema)
async def get_submission_intent(
    submission_intent_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionIntentSchema:
    try:
        intent = await application_submission_service.get_intent_or_raise(
            session, submission_intent_id, actor_id=_actor_id(auth)
        )
        return await application_submission_service.serialize_intent(intent)
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.post("/intents/{submission_intent_id}/preflight", response_model=SubmissionPreflightReportSchema)
async def run_submission_preflight(
    submission_intent_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    req: Optional[SubmissionPreflightRequest] = None,
) -> SubmissionPreflightReportSchema:
    try:
        return await application_submission_service.run_preflight(
            session,
            submission_intent_id,
            req or SubmissionPreflightRequest(),
            actor_id=_actor_id(auth),
        )
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.get("/intents/{submission_intent_id}/preflight", response_model=SubmissionPreflightReportSchema)
async def get_latest_submission_preflight(
    submission_intent_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionPreflightReportSchema:
    try:
        intent = await application_submission_service.get_intent_or_raise(
            session, submission_intent_id, actor_id=_actor_id(auth)
        )
        if not intent.active_preflight_report_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No preflight report generated yet.")
        return await application_submission_service.get_preflight_report_schema(
            session, intent.active_preflight_report_id
        )
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.get("/intents/{submission_intent_id}/authorization", response_model=SubmissionAuthorizationStatusSchema)
async def get_submission_authorization(
    submission_intent_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    grant_ref: Optional[str] = Query(default=None),
) -> SubmissionAuthorizationStatusSchema:
    try:
        grants = [grant_ref] if grant_ref else None
        return await application_submission_service.get_authorization_status(
            session, submission_intent_id, grant_refs=grants, actor_id=_actor_id(auth)
        )
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.post("/intents/{submission_intent_id}/request-approval")
async def request_submission_approval(
    submission_intent_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    req: Optional[RequestApprovalPayload] = None,
) -> dict[str, Any]:
    try:
        lnk = await application_submission_service.request_approval(
            session, submission_intent_id, req or RequestApprovalPayload(), actor_id=_actor_id(auth)
        )
        return {
            "id": lnk.id,
            "submission_intent_id": lnk.submission_intent_id,
            "decision": lnk.decision,
            "grant_ref": lnk.grant_ref,
            "expires_at": lnk.expires_at,
        }
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.get("/approvals")
async def list_submission_approvals(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    status_filter: Optional[str] = Query(default=None, alias="status"),
) -> list[dict[str, Any]]:
    return await application_submission_service.list_approvals(session, status=status_filter)


@router.post("/approvals/{approval_id}/decide")
async def decide_submission_approval(
    approval_id: str,
    req: ApprovalDecisionRequest,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    try:
        lnk = await application_submission_service.decide_approval(
            session, approval_id, req, actor_id=_actor_id(auth)
        )
        return {
            "id": lnk.id,
            "submission_intent_id": lnk.submission_intent_id,
            "decision": lnk.decision,
            "grant_ref": lnk.grant_ref,
            "is_revoked": lnk.is_revoked,
            "decided_at": lnk.decided_at,
        }
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.post("/intents/{submission_intent_id}/execute", response_model=SubmissionAttemptSchema)
async def execute_submission(
    submission_intent_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    req: Optional[ExecuteSubmissionRequest] = None,
) -> SubmissionAttemptSchema:
    try:
        return await application_submission_service.execute_submission(
            session,
            submission_intent_id,
            req or ExecuteSubmissionRequest(),
            actor_id=_actor_id(auth),
        )
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.post("/intents/{submission_intent_id}/pause", response_model=SubmissionIntentSchema)
async def pause_submission_intent(
    submission_intent_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionIntentSchema:
    try:
        intent = await application_submission_service.pause_before_submission(
            session, submission_intent_id, actor_id=_actor_id(auth)
        )
        return await application_submission_service.serialize_intent(intent)
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.post("/intents/{submission_intent_id}/cancel", response_model=SubmissionIntentSchema)
async def cancel_submission_intent(
    submission_intent_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionIntentSchema:
    try:
        intent = await application_submission_service.cancel_before_submission(
            session, submission_intent_id, actor_id=_actor_id(auth)
        )
        return await application_submission_service.serialize_intent(intent)
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.get("/attempts", response_model=list[SubmissionAttemptSchema])
async def list_submission_attempts(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    submission_intent_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[SubmissionAttemptSchema]:
    return await application_submission_service.list_attempts(session, intent_id=submission_intent_id, limit=limit)


@router.get("/attempts/{attempt_id}")
async def get_submission_attempt_detail(
    attempt_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    try:
        return await application_submission_service.get_attempt_detail(
            session, attempt_id, actor_id=_actor_id(auth)
        )
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.get("/attempts/{attempt_id}/evidence")
async def get_submission_attempt_evidence(
    attempt_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    try:
        detail = await application_submission_service.get_attempt_detail(
            session, attempt_id, actor_id=_actor_id(auth)
        )
        return {"attempt_id": attempt_id, "evidence": detail["evidence"], "observations": detail["observations"]}
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.get("/receipts", response_model=list[SubmissionReceiptSchema])
async def list_submission_receipts(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    applicant_profile_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[SubmissionReceiptSchema]:
    return await application_submission_service.list_receipts(
        session, applicant_profile_id=applicant_profile_id, limit=limit
    )


@router.get("/intents/{submission_intent_id}/receipt", response_model=SubmissionReceiptSchema)
async def get_submission_receipt(
    submission_intent_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionReceiptSchema:
    try:
        rec = await application_submission_service.get_receipt_by_intent(
            session, submission_intent_id, actor_id=_actor_id(auth)
        )
        if not rec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No receipt recorded for intent.")
        return rec
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.get("/reconciliation-cases", response_model=list[ReconciliationCaseSchema])
async def list_reconciliation_cases(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    only_unresolved: bool = Query(default=False),
) -> list[ReconciliationCaseSchema]:
    return await application_submission_service.list_reconciliation_cases(
        session, only_unresolved=only_unresolved
    )


@router.post("/reconciliation-cases/{case_id}/check", response_model=ReconciliationCaseSchema)
async def run_reconciliation_check(
    case_id: str,
    req: ReconciliationCheckRequest,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReconciliationCaseSchema:
    try:
        return await application_submission_service.run_reconciliation(
            session, case_id, req, actor_id=_actor_id(auth)
        )
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.post("/intents/{submission_intent_id}/manual-record", response_model=SubmissionAttemptSchema)
async def record_manual_user_submission(
    submission_intent_id: str,
    req: ManualSubmissionRecordRequest,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionAttemptSchema:
    try:
        return await application_submission_service.record_manual_submission(
            session, submission_intent_id, req, actor_id=_actor_id(auth)
        )
    except SubmissionError as ex:
        raise _map_submission_error(ex)


@router.get("/duplicates", response_model=list[DuplicateCheckSchema])
async def list_duplicate_checks(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(default=100, ge=1, le=500),
) -> list[DuplicateCheckSchema]:
    return await application_submission_service.list_duplicate_checks(session, limit=limit)


@router.get("/budgets", response_model=SubmissionBudgetSnapshotSchema)
async def get_submission_budgets(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    applicant_profile_id: Optional[str] = Query(default=None),
) -> SubmissionBudgetSnapshotSchema:
    return await submission_budget_controller.get_snapshot(session, applicant_profile_id=applicant_profile_id)


@router.get("/settings", response_model=SubmissionSettingsConfig)
async def get_submission_settings(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionSettingsConfig:
    cfg = await submission_budget_controller.get_settings(session)
    return SubmissionSettingsConfig(
        default_autonomy_mode=SubmissionAuthorizationMode(cfg.default_autonomy_mode),
        max_daily_submissions=cfg.max_daily_submissions,
        max_weekly_submissions=cfg.max_weekly_submissions,
        max_per_employer_period=cfg.max_per_employer_period,
        max_per_platform_period=cfg.max_per_platform_period,
        max_concurrent_submissions=cfg.max_concurrent_submissions,
        preflight_ttl_seconds=cfg.preflight_ttl_seconds,
        capture_confirmation_screenshot=cfg.capture_confirmation_screenshot,
        block_possible_duplicates=cfg.block_possible_duplicates,
        allow_official_provider_api=cfg.allow_official_provider_api,
        require_explicit_legal_attestation_scope=cfg.require_explicit_legal_attestation_scope,
    )


@router.put("/settings", response_model=SubmissionSettingsConfig)
async def update_submission_settings(
    req: SubmissionSettingsConfig,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionSettingsConfig:
    cfg = await submission_budget_controller.update_settings(session, req.model_dump())
    await session.commit()
    return SubmissionSettingsConfig(
        default_autonomy_mode=SubmissionAuthorizationMode(cfg.default_autonomy_mode),
        max_daily_submissions=cfg.max_daily_submissions,
        max_weekly_submissions=cfg.max_weekly_submissions,
        max_per_employer_period=cfg.max_per_employer_period,
        max_per_platform_period=cfg.max_per_platform_period,
        max_concurrent_submissions=cfg.max_concurrent_submissions,
        preflight_ttl_seconds=cfg.preflight_ttl_seconds,
        capture_confirmation_screenshot=cfg.capture_confirmation_screenshot,
        block_possible_duplicates=cfg.block_possible_duplicates,
        allow_official_provider_api=cfg.allow_official_provider_api,
        require_explicit_legal_attestation_scope=cfg.require_explicit_legal_attestation_scope,
    )


@router.get("/diagnostics")
async def get_submission_diagnostics(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    return await application_submission_service.get_diagnostics(session)
