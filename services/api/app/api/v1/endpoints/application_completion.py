"""Authenticated REST API endpoints for Stage 33 Application Form Completion Engine."""

from __future__ import annotations

from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import AuthDep, get_session
from app.db.models import (
    ApplicationCompletionAuditEventModel,
    ApplicationCompletionConditionalBranchModel,
    ApplicationCompletionDocumentAttachmentModel,
    ApplicationCompletionErrorModel,
    ApplicationCompletionExecutionPlanModel,
    ApplicationCompletionFieldActionModel,
    ApplicationCompletionNavigationActionModel,
    ApplicationCompletionPreSubmissionCheckModel,
    ApplicationCompletionPreSubmissionReportModel,
    ApplicationCompletionRecoveryEventModel,
    ApplicationCompletionReviewRequestModel,
    ApplicationCompletionSensitiveApprovalModel,
    ApplicationCompletionValidationResultModel,
    ApplicationCompletionWorkerLeaseModel,
)
from app.recruitment.applications.completion.contracts import (
    CompletionCancelRequest,
    CompletionCheckpointSchema,
    CompletionFieldActionSchema,
    CompletionOverviewStats,
    CompletionPauseRequest,
    CompletionResumeRequest,
    CompletionRevalidateRequest,
    CompletionSessionCreateRequest,
    CompletionSessionSchema,
    CompletionSettingsConfig,
    CompletionSideEffectType,
    CompletionStartRequest,
    DocumentAttachmentRecordSchema,
    ExecutionMethod,
    ExecutionPlanSchema,
    ExecutionPlanStepSchema,
    PreSubmissionCheckItemSchema,
    PreSubmissionReadinessState,
    PreSubmissionReportSchema,
    ReviewQueueItemSchema,
    ReviewResolveRequest,
    SideEffectLedgerRecordSchema,
    SideEffectOutcome,
    Stage34HandoffContract,
    ValidationErrorRecordSchema,
)
from app.recruitment.applications.completion.errors import (
    AuthorizationBlockedError,
    CompletionError,
    DuplicateActiveSessionError,
    EmergencyStopBlockedError,
    OriginViolationError,
    ReviewNotFoundError,
    SessionNotFoundError,
    SessionOwnershipError,
    SubmissionBoundaryViolationError,
)
from app.recruitment.applications.completion.reliability.checkpoints import completion_recovery_manager
from app.recruitment.applications.completion.reliability.ledger import side_effect_ledger
from app.recruitment.applications.completion.service import application_completion_service
from app.recruitment.applications.completion.sessions.registry import completion_session_registry

router = APIRouter(prefix="/application-completion", tags=["application-completion"])


def _map_domain_error(ex: Exception) -> HTTPException:
    if isinstance(ex, (SessionNotFoundError, ReviewNotFoundError)):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))
    if isinstance(ex, (EmergencyStopBlockedError, AuthorizationBlockedError, OriginViolationError, SessionOwnershipError, SubmissionBoundaryViolationError)):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(ex))
    if isinstance(ex, DuplicateActiveSessionError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(ex))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex))


@router.get("/status", response_model=CompletionOverviewStats)
async def get_completion_status(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CompletionOverviewStats:
    return await application_completion_service.get_overview_stats(session)


@router.get("/sessions", response_model=list[CompletionSessionSchema])
async def list_completion_sessions(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    intent_id: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
) -> list[CompletionSessionSchema]:
    rows = await completion_session_registry.list_sessions(session, intent_id=intent_id, state=state)
    return [application_completion_service.to_session_schema(r) for r in rows]


@router.post("/sessions", response_model=CompletionSessionSchema, status_code=status.HTTP_201_CREATED)
async def create_completion_session(
    req: CompletionSessionCreateRequest,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CompletionSessionSchema:
    actor_id = getattr(auth, "user_id", None) or getattr(auth, "actor_id", "default_user")
    try:
        res = await application_completion_service.create_session(session, req, actor_id=actor_id)
        await session.commit()
        return res
    except CompletionError as ex:
        await session.rollback()
        raise _map_domain_error(ex)


@router.get("/sessions/{session_id}", response_model=CompletionSessionSchema)
async def get_completion_session(
    session_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CompletionSessionSchema:
    rec = await completion_session_registry.get_by_id(session, session_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Completion session not found.")
    return application_completion_service.to_session_schema(rec)


@router.post("/sessions/{session_id}/start", response_model=CompletionSessionSchema)
async def start_completion_session(
    session_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    req: Optional[CompletionStartRequest] = None,
) -> CompletionSessionSchema:
    actor_id = getattr(auth, "user_id", None) or getattr(auth, "actor_id", "default_user")
    try:
        res = await application_completion_service.start_completion(
            session, session_id, actor_id=actor_id, req=req
        )
        await session.commit()
        return res
    except CompletionError as ex:
        await session.commit()
        raise _map_domain_error(ex)


@router.post("/sessions/{session_id}/pause", response_model=CompletionSessionSchema)
async def pause_completion_session(
    session_id: str,
    req: CompletionPauseRequest,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CompletionSessionSchema:
    actor_id = getattr(auth, "user_id", None) or getattr(auth, "actor_id", "default_user")
    try:
        res = await application_completion_service.pause_session(session, session_id, req.reason, actor_id=actor_id)
        await session.commit()
        return res
    except CompletionError as ex:
        raise _map_domain_error(ex)


@router.post("/sessions/{session_id}/resume", response_model=CompletionSessionSchema)
async def resume_completion_session(
    session_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    req: Optional[CompletionResumeRequest] = None,
) -> CompletionSessionSchema:
    actor_id = getattr(auth, "user_id", None) or getattr(auth, "actor_id", "default_user")
    req = req or CompletionResumeRequest()
    try:
        res = await application_completion_service.resume_session(
            session,
            session_id,
            actor_id=actor_id,
            user_takeover_completed=req.user_takeover_completed,
        )
        await session.commit()
        return res
    except CompletionError as ex:
        await session.commit()
        raise _map_domain_error(ex)


@router.post("/sessions/{session_id}/cancel", response_model=CompletionSessionSchema)
async def cancel_completion_session(
    session_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    req: Optional[CompletionCancelRequest] = None,
) -> CompletionSessionSchema:
    actor_id = getattr(auth, "user_id", None) or getattr(auth, "actor_id", "default_user")
    req = req or CompletionCancelRequest()
    try:
        res = await application_completion_service.cancel_session(session, session_id, req.reason, actor_id=actor_id)
        await session.commit()
        return res
    except CompletionError as ex:
        raise _map_domain_error(ex)


@router.post("/sessions/{session_id}/revalidate", response_model=PreSubmissionReportSchema)
async def revalidate_completion_session(
    session_id: str,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    req: Optional[CompletionRevalidateRequest] = None,
) -> PreSubmissionReportSchema:
    try:
        rep = await application_completion_service.generate_pre_submission_report(session, session_id)
        await session.commit()
        return rep
    except CompletionError as ex:
        raise _map_domain_error(ex)


@router.get("/sessions/{session_id}/plan", response_model=Optional[ExecutionPlanSchema])
async def get_completion_plan(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Optional[ExecutionPlanSchema]:
    stmt = (
        select(ApplicationCompletionExecutionPlanModel)
        .where(ApplicationCompletionExecutionPlanModel.session_id == session_id)
        .order_by(desc(ApplicationCompletionExecutionPlanModel.plan_version))
        .limit(1)
    )
    plan = (await session.execute(stmt)).scalar_one_or_none()
    if not plan:
        return None
    return ExecutionPlanSchema(
        id=plan.id,
        session_id=plan.session_id,
        intent_id=plan.intent_id,
        form_snapshot_id=plan.form_snapshot_id,
        form_version=plan.form_version,
        plan_version=plan.plan_version,
        idempotency_key=plan.idempotency_key,
        total_steps=plan.total_steps,
        status=plan.status,
        submission_excluded=True,
        steps=[
            ExecutionPlanStepSchema(
                id=s.id,
                step_order=s.step_order,
                step_key=s.step_key,
                field_id=s.field_id,
                action_category=s.action_category,
                capability_id=s.capability_id,
                expected_control_type=s.expected_control_type,
                required_input_type=s.required_input_type,
                preferred_method=ExecutionMethod(s.preferred_method),
                fallback_method=ExecutionMethod(s.fallback_method) if s.fallback_method else None,
                side_effect_type=CompletionSideEffectType(s.side_effect_type),
                preconditions=s.preconditions_json or [],
                postconditions=s.postconditions_json or [],
                retry_policy=s.retry_policy_json or {},
                verification_method=s.verification_method,
                status=s.status,
            )
            for s in sorted(plan.steps or [], key=lambda x: x.step_order)
        ],
        created_at=plan.created_at,
    )


@router.get("/sessions/{session_id}/fields", response_model=list[CompletionFieldActionSchema])
async def get_completion_fields(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[CompletionFieldActionSchema]:
    rows = (
        await session.execute(
            select(ApplicationCompletionFieldActionModel).where(
                ApplicationCompletionFieldActionModel.session_id == session_id
            )
        )
    ).scalars().all()
    return [application_completion_service.to_field_action_schema(r) for r in rows]


@router.get("/sessions/{session_id}/actions", response_model=list[CompletionFieldActionSchema])
async def get_completion_actions(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[CompletionFieldActionSchema]:
    return await get_completion_fields(session_id, _auth, session)


@router.get("/sessions/{session_id}/attachments", response_model=list[DocumentAttachmentRecordSchema])
async def get_completion_attachments(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[DocumentAttachmentRecordSchema]:
    rows = (
        await session.execute(
            select(ApplicationCompletionDocumentAttachmentModel).where(
                ApplicationCompletionDocumentAttachmentModel.session_id == session_id
            )
        )
    ).scalars().all()
    return [application_completion_service.to_attachment_schema(r) for r in rows]


@router.get("/sessions/{session_id}/validation", response_model=list[ValidationErrorRecordSchema])
async def get_completion_validation(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[ValidationErrorRecordSchema]:
    rows = (
        await session.execute(
            select(ApplicationCompletionValidationResultModel).where(
                ApplicationCompletionValidationResultModel.session_id == session_id
            )
        )
    ).scalars().all()
    return [
        ValidationErrorRecordSchema(
            id=r.id,
            session_id=r.session_id,
            step_key=r.step_key,
            field_id=r.field_id,
            error_category=r.error_category,
            raw_error_message=r.raw_error_message,
            source=r.source,
            is_correctable=r.is_correctable,
            correction_attempted=r.correction_attempted,
            is_resolved=r.is_resolved,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/sessions/{session_id}/checkpoints", response_model=list[CompletionCheckpointSchema])
async def get_completion_checkpoints(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[CompletionCheckpointSchema]:
    rows = await completion_recovery_manager.list_checkpoints(session, session_id)
    return [
        CompletionCheckpointSchema(
            id=c.id,
            session_id=c.session_id,
            milestone_name=c.milestone_name,
            sequence_index=c.sequence_index,
            plan_version=c.plan_version,
            current_step_key=c.current_step_key,
            form_schema_version=c.form_schema_version,
            completed_action_ids=c.completed_action_ids_json or [],
            field_verifications=c.field_verifications_json or {},
            attachment_states=c.attachment_states_json or {},
            outstanding_reviews=c.outstanding_reviews_json or [],
            side_effect_refs=c.side_effect_refs_json or [],
            state_hash=c.state_hash,
            created_at=c.created_at,
        )
        for c in rows
    ]


@router.get("/sessions/{session_id}/history", response_model=list[dict[str, Any]])
async def get_completion_history(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            select(ApplicationCompletionAuditEventModel)
            .where(ApplicationCompletionAuditEventModel.session_id == session_id)
            .order_by(desc(ApplicationCompletionAuditEventModel.created_at))
        )
    ).scalars().all()
    return [
        {
            "id": e.id,
            "event_type": e.event_type,
            "actor": e.actor,
            "severity": e.severity,
            "message": e.message,
            "details": e.details_json or {},
            "created_at": e.created_at.isoformat(),
        }
        for e in rows
    ]


@router.get("/sessions/{session_id}/side-effects", response_model=list[SideEffectLedgerRecordSchema])
async def get_completion_side_effects(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[SideEffectLedgerRecordSchema]:
    rows = await side_effect_ledger.list_for_session(session, session_id)
    return [
        SideEffectLedgerRecordSchema(
            id=r.id,
            session_id=r.session_id,
            intent_id=r.intent_id,
            form_step_key=r.form_step_key,
            field_id=r.field_id,
            action_type=r.action_type,
            side_effect_classification=CompletionSideEffectType(r.side_effect_classification),
            authorization_ref=r.authorization_ref,
            input_fingerprint=r.input_fingerprint,
            outcome=SideEffectOutcome(r.outcome),
            verification_evidence=r.verification_evidence,
            retry_state=r.retry_state,
            started_at=r.started_at,
            ended_at=r.ended_at,
        )
        for r in rows
    ]


@router.get("/sessions/{session_id}/pre-submission", response_model=Optional[PreSubmissionReportSchema])
async def get_completion_pre_submission(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Optional[PreSubmissionReportSchema]:
    rep = (
        await session.execute(
            select(ApplicationCompletionPreSubmissionReportModel)
            .where(ApplicationCompletionPreSubmissionReportModel.session_id == session_id)
            .order_by(desc(ApplicationCompletionPreSubmissionReportModel.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    if not rep:
        return None
    checks = (
        await session.execute(
            select(ApplicationCompletionPreSubmissionCheckModel)
            .where(ApplicationCompletionPreSubmissionCheckModel.report_id == rep.id)
            .order_by(ApplicationCompletionPreSubmissionCheckModel.check_number.asc())
        )
    ).scalars().all()
    handoff = Stage34HandoffContract(**(rep.handoff_contract_json or {}))
    return PreSubmissionReportSchema(
        id=rep.id,
        session_id=rep.session_id,
        intent_id=rep.intent_id,
        dossier_version=rep.dossier_version,
        form_version=rep.form_version,
        current_portal_url=rep.current_portal_url,
        current_step_key=rep.current_step_key,
        readiness_state=PreSubmissionReadinessState(rep.readiness_state),
        fields_verified_count=rep.fields_verified_count,
        fields_incomplete_count=rep.fields_incomplete_count,
        uploads_verified_count=rep.uploads_verified_count,
        uploads_incomplete_count=rep.uploads_incomplete_count,
        validation_errors_count=rep.validation_errors_count,
        outstanding_reviews_count=rep.outstanding_reviews_count,
        unknown_outcomes_count=rep.unknown_outcomes_count,
        submission_boundary_locked=True,
        submission_executed=False,
        checks=[
            PreSubmissionCheckItemSchema(
                check_number=c.check_number,
                check_key=c.check_key,
                title=c.title,
                passed=c.passed,
                severity=c.severity,
                evidence_summary=c.evidence_summary,
            )
            for c in checks
        ],
        stage34_handoff_contract=handoff,
        created_at=rep.created_at,
    )


@router.post("/sessions/{session_id}/verify", response_model=PreSubmissionReportSchema)
async def verify_completion_session(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PreSubmissionReportSchema:
    try:
        rep = await application_completion_service.generate_pre_submission_report(session, session_id)
        await session.commit()
        return rep
    except CompletionError as ex:
        raise _map_domain_error(ex)


@router.post("/sessions/{session_id}/prepare-handoff", response_model=Stage34HandoffContract)
async def prepare_stage34_handoff(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Stage34HandoffContract:
    try:
        rep = await application_completion_service.generate_pre_submission_report(session, session_id)
        await session.commit()
        return rep.stage34_handoff_contract
    except CompletionError as ex:
        raise _map_domain_error(ex)


@router.get("/sessions/{session_id}/sensitive-approvals", response_model=list[dict[str, Any]])
async def get_session_sensitive_approvals(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            select(ApplicationCompletionSensitiveApprovalModel).where(
                ApplicationCompletionSensitiveApprovalModel.session_id == session_id
            )
        )
    ).scalars().all()
    return [
        {
            "id": r.id,
            "session_id": r.session_id,
            "field_id": r.field_id,
            "sensitivity_category": r.sensitivity_category,
            "statement_text": r.statement_text,
            "requested_action_value": r.requested_action_value,
            "decision": r.decision,
            "decided_by": r.decided_by,
            "expires_at": r.expires_at.isoformat() if r.expires_at else None,
        }
        for r in rows
    ]


@router.get("/sessions/{session_id}/conditional-branches", response_model=list[dict[str, Any]])
async def get_session_conditional_branches(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            select(ApplicationCompletionConditionalBranchModel).where(
                ApplicationCompletionConditionalBranchModel.session_id == session_id
            )
        )
    ).scalars().all()
    return [
        {
            "id": r.id,
            "trigger_field_id": r.trigger_field_id,
            "trigger_question": r.trigger_question,
            "approved_trigger_value": r.approved_trigger_value,
            "revealed_field_ids": r.revealed_field_ids_json or [],
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/sessions/{session_id}/navigation", response_model=list[dict[str, Any]])
async def get_session_navigation_history(
    session_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            select(ApplicationCompletionNavigationActionModel).where(
                ApplicationCompletionNavigationActionModel.session_id == session_id
            )
        )
    ).scalars().all()
    return [
        {
            "id": r.id,
            "from_step_key": r.from_step_key,
            "to_step_key": r.to_step_key,
            "control_label": r.control_label,
            "side_effect_type": r.side_effect_type,
            "is_submission_boundary": r.is_submission_boundary,
            "is_ambiguous_boundary": r.is_ambiguous_boundary,
            "blocked_by_guard": r.blocked_by_guard,
            "outcome": r.outcome,
            "explanation": r.explanation,
        }
        for r in rows
    ]


@router.get("/review-queue", response_model=list[ReviewQueueItemSchema])
async def list_completion_review_queue(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
    status_filter: Optional[str] = Query(default="pending"),
) -> list[ReviewQueueItemSchema]:
    stmt = select(ApplicationCompletionReviewRequestModel)
    if status_filter:
        stmt = stmt.where(ApplicationCompletionReviewRequestModel.status == status_filter)
    stmt = stmt.order_by(desc(ApplicationCompletionReviewRequestModel.created_at))
    rows = (await session.execute(stmt)).scalars().all()
    return [application_completion_service.to_review_schema(r) for r in rows]


@router.get("/reviews/{review_id}", response_model=ReviewQueueItemSchema)
async def get_completion_review(
    review_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReviewQueueItemSchema:
    row = (
        await session.execute(
            select(ApplicationCompletionReviewRequestModel).where(
                ApplicationCompletionReviewRequestModel.id == review_id
            )
        )
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review item not found.")
    return application_completion_service.to_review_schema(row)


@router.post("/reviews/{review_id}/resolve", response_model=ReviewQueueItemSchema)
async def resolve_completion_review(
    review_id: str,
    req: ReviewResolveRequest,
    auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReviewQueueItemSchema:
    actor_id = getattr(auth, "user_id", None) or getattr(auth, "actor_id", "default_user")
    try:
        res = await application_completion_service.resolve_review(session, review_id, req, actor_id=actor_id)
        await session.commit()
        return res
    except ReviewNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex))


@router.get("/tasks", response_model=list[dict[str, Any]])
async def list_completion_tasks(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict[str, Any]]:
    leases = (await session.execute(select(ApplicationCompletionWorkerLeaseModel))).scalars().all()
    return [
        {
            "id": lease.id,
            "intent_id": lease.intent_id,
            "session_id": lease.session_id,
            "owner_agent_id": lease.owner_agent_id,
            "is_active": lease.is_active,
            "acquired_at": lease.acquired_at.isoformat(),
            "expires_at": lease.expires_at.isoformat(),
        }
        for lease in leases
    ]


@router.get("/tasks/{task_id}", response_model=Optional[dict[str, Any]])
async def get_completion_task(
    task_id: str,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Optional[dict[str, Any]]:
    lease = (
        await session.execute(
            select(ApplicationCompletionWorkerLeaseModel).where(ApplicationCompletionWorkerLeaseModel.id == task_id)
        )
    ).scalar_one_or_none()
    if not lease:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task lease not found.")
    return {
        "id": lease.id,
        "intent_id": lease.intent_id,
        "session_id": lease.session_id,
        "owner_agent_id": lease.owner_agent_id,
        "is_active": lease.is_active,
        "acquired_at": lease.acquired_at.isoformat(),
        "expires_at": lease.expires_at.isoformat(),
    }


@router.get("/diagnostics", response_model=dict[str, Any])
async def get_completion_diagnostics(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    errs = (
        await session.execute(
            select(ApplicationCompletionErrorModel).order_by(desc(ApplicationCompletionErrorModel.created_at)).limit(25)
        )
    ).scalars().all()
    rec_evs = (
        await session.execute(
            select(ApplicationCompletionRecoveryEventModel).order_by(desc(ApplicationCompletionRecoveryEventModel.created_at)).limit(25)
        )
    ).scalars().all()
    return {
        "engine_status": "operational",
        "submission_boundary_locked": True,
        "recent_errors": [
            {"id": e.id, "code": e.error_code, "message": e.message, "created_at": e.created_at.isoformat()}
            for e in errs
        ],
        "recovery_events": [
            {
                "id": r.id,
                "session_id": r.session_id,
                "failure_type": r.failure_type,
                "outcome": r.outcome,
                "reconciled_unknown": r.reconciled_unknown_outcomes,
                "created_at": r.created_at.isoformat(),
            }
            for r in rec_evs
        ],
    }


@router.get("/settings", response_model=CompletionSettingsConfig)
async def get_completion_settings(
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CompletionSettingsConfig:
    return await application_completion_service.get_settings(session)


@router.put("/settings", response_model=CompletionSettingsConfig)
async def update_completion_settings(
    cfg: CompletionSettingsConfig,
    _auth: AuthDep,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CompletionSettingsConfig:
    res = await application_completion_service.update_settings(session, cfg)
    await session.commit()
    return res
