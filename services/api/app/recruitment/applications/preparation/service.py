"""Application Preparation Service facade for Stage 31."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import (
    ApplicationAnswerManifestModel,
    ApplicationApprovalRequirementModel,
    ApplicationDocumentManifestModel,
    ApplicationDossierModel,
    ApplicationIntentModel,
    ApplicationPreparationAuditEventModel,
    ApplicationPreparationCheckpointModel,
    ApplicationPreparationSettingsModel,
    ApplicationPreparationTaskModel,
    ApplicationWorkflowPlanModel,
)
from app.recruitment.applications.preparation.approvals.registry import approval_gate_registry
from app.recruitment.applications.preparation.contracts import (
    ApprovalDecisionRequest,
    ApprovalRequirementResponse,
    ApprovalStatus,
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
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.applications.preparation.dossiers.export import dossier_exporter
from app.recruitment.applications.preparation.errors import (
    DossierNotFoundError,
    EmergencyStopActiveError,
    IntentNotFoundError,
    PreflightFailedError,
)
from app.recruitment.applications.preparation.execution.coordinator import local_execution_coordinator
from app.recruitment.applications.preparation.intents.registry import intent_registry
from app.recruitment.applications.preparation.intents.reservations import preparation_reservation_manager
from app.recruitment.applications.preparation.planning.compiler import workflow_plan_compiler
from app.recruitment.applications.preparation.preflight.evaluator import preflight_engine
from app.recruitment.applications.preparation.readiness.evaluator import readiness_evaluator
from app.recruitment.policy.service import recruitment_policy_service

logger = logging.getLogger("autonom.recruitment.applications.preparation.service")


class ApplicationPreparationService:
    """Core domain facade for application preparation, dossiers, workflow planning, and readiness."""

    async def get_overview_stats(self, session: AsyncSession) -> PreparationOverviewStats:
        total_intents = (await session.execute(select(func.count(ApplicationIntentModel.id)))).scalar() or 0
        active_intents = (
            await session.execute(
                select(func.count(ApplicationIntentModel.id)).where(
                    ApplicationIntentModel.status.not_in(["cancelled", "failed", "archived"])
                )
            )
        ).scalar() or 0

        dossiers_in_prog = (
            await session.execute(
                select(func.count(ApplicationDossierModel.id)).where(ApplicationDossierModel.status == "draft")
            )
        ).scalar() or 0

        locally_prepared = (
            await session.execute(
                select(func.count(ApplicationDossierModel.id)).where(ApplicationDossierModel.status == "complete")
            )
        ).scalar() or 0

        needs_approval = (
            await session.execute(
                select(func.count(ApplicationApprovalRequirementModel.id)).where(
                    ApplicationApprovalRequirementModel.status == "pending"
                )
            )
        ).scalar() or 0

        plans_ready = (
            await session.execute(
                select(func.count(ApplicationWorkflowPlanModel.id)).where(
                    ApplicationWorkflowPlanModel.plan_status.in_(["plan_ready", "local_preparation_completed"])
                )
            )
        ).scalar() or 0

        failed_tasks = (
            await session.execute(
                select(func.count(ApplicationPreparationTaskModel.id)).where(
                    ApplicationPreparationTaskModel.status == "failed"
                )
            )
        ).scalar() or 0

        # Recent events
        events_res = await session.execute(
            select(ApplicationPreparationAuditEventModel)
            .order_by(ApplicationPreparationAuditEventModel.created_at.desc())
            .limit(10)
        )
        recent_events = [
            {"action": e.action, "actor": e.actor, "created_at": str(e.created_at)}
            for e in events_res.scalars().all()
        ]

        return PreparationOverviewStats(
            total_intents=total_intents,
            active_intents=active_intents,
            dossiers_in_progress=dossiers_in_prog,
            locally_prepared_dossiers=locally_prepared,
            needs_information_count=0,
            needs_approval_count=needs_approval,
            plans_ready_count=plans_ready,
            waiting_for_future_stage_count=locally_prepared,
            failed_tasks_count=failed_tasks,
            recent_events=recent_events,
            system_readiness="operational",
            external_submissions_attempted=0,
            external_submissions_confirmed=0,
        )

    # -------------------------------------------------------------------------
    # Intents
    # -------------------------------------------------------------------------
    async def create_intent(
        self, session: AsyncSession, owner_id: str, req: IntentCreateRequest
    ) -> tuple[IntentResponse, bool]:
        if recruitment_policy_service.is_emergency_stop_active():
            raise EmergencyStopActiveError("Emergency Stop active. Cannot create preparation intent.")

        intent, is_new = await intent_registry.create_or_reuse_intent(session, owner_id, req)
        return intent_registry.to_contract(intent), is_new

    async def get_intent(self, session: AsyncSession, intent_id: str) -> IntentResponse:
        intent = await intent_registry.get_by_id(session, intent_id)
        if not intent:
            raise IntentNotFoundError(f"Application intent '{intent_id}' not found.")
        return intent_registry.to_contract(intent)

    async def list_intents(
        self,
        session: AsyncSession,
        owner_id: Optional[str] = None,
        applicant_profile_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[IntentResponse], int]:
        items, total = await intent_registry.list_intents(
            session, owner_id=owner_id, applicant_profile_id=applicant_profile_id, status=status, limit=limit, offset=offset
        )
        return [intent_registry.to_contract(i) for i in items], total

    async def cancel_intent(
        self, session: AsyncSession, intent_id: str, reason: str = "Cancelled by user", actor: str = "user"
    ) -> IntentResponse:
        intent = await intent_registry.get_by_id(session, intent_id)
        if not intent:
            raise IntentNotFoundError(f"Application intent '{intent_id}' not found.")
        from app.recruitment.applications.preparation.contracts import ApplicationIntentStatus
        updated = await intent_registry.transition_status(
            session, intent, ApplicationIntentStatus.CANCELLED, actor=actor, reason=reason
        )
        return intent_registry.to_contract(updated)

    # -------------------------------------------------------------------------
    # Preflight
    # -------------------------------------------------------------------------
    async def run_preflight(self, session: AsyncSession, intent_id: str) -> PreflightReport:
        intent = await intent_registry.get_by_id(session, intent_id)
        if not intent:
            raise IntentNotFoundError(f"Application intent '{intent_id}' not found.")

        report = await preflight_engine.run_preflight(
            session,
            intent_id=intent.id,
            applicant_profile_id=intent.applicant_profile_id,
            canonical_job_id=intent.canonical_job_id,
            career_strategy_id=intent.career_strategy_id,
        )
        return report

    # -------------------------------------------------------------------------
    # Dossiers
    # -------------------------------------------------------------------------
    async def prepare_dossier(
        self, session: AsyncSession, intent_id: str, actor: str = "system"
    ) -> DossierResponse:
        if recruitment_policy_service.is_emergency_stop_active():
            raise EmergencyStopActiveError("Emergency Stop active. Cannot prepare dossier.")

        intent = await intent_registry.get_by_id(session, intent_id)
        if not intent:
            raise IntentNotFoundError(f"Application intent '{intent_id}' not found.")

        # Check and reserve capacity
        await preparation_reservation_manager.check_and_reserve(session, intent.id)

        # Build dossier
        dossier = await dossier_builder.build_dossier(session, intent, actor=actor)
        return dossier_builder.to_contract(dossier)

    async def get_dossier(self, session: AsyncSession, dossier_id: str) -> DossierResponse:
        dossier = await dossier_builder.get_by_id(session, dossier_id)
        if not dossier:
            raise DossierNotFoundError(f"Application dossier '{dossier_id}' not found.")
        return dossier_builder.to_contract(dossier)

    async def list_dossiers(
        self, session: AsyncSession, intent_id: Optional[str] = None
    ) -> list[DossierResponse]:
        stmt = select(ApplicationDossierModel)
        if intent_id:
            stmt = stmt.where(ApplicationDossierModel.intent_id == intent_id)
        stmt = stmt.order_by(ApplicationDossierModel.created_at.desc())
        res = await session.execute(stmt)
        return [dossier_builder.to_contract(d) for d in res.scalars().all()]

    async def export_dossier(self, session: AsyncSession, dossier_id: str) -> str:
        dossier = await dossier_builder.get_by_id(session, dossier_id)
        if not dossier:
            raise DossierNotFoundError(f"Application dossier '{dossier_id}' not found.")
        return await dossier_exporter.export_dossier(session, dossier)

    # -------------------------------------------------------------------------
    # Readiness
    # -------------------------------------------------------------------------
    async def evaluate_readiness(
        self, session: AsyncSession, intent_id: str
    ) -> ReadinessEvaluationResponse:
        intent = await intent_registry.get_by_id(session, intent_id)
        if not intent:
            raise IntentNotFoundError(f"Application intent '{intent_id}' not found.")

        dossier = None
        if intent.active_dossier_id:
            dossier = await dossier_builder.get_by_id(session, intent.active_dossier_id)

        return await readiness_evaluator.evaluate_readiness(session, intent, dossier)

    # -------------------------------------------------------------------------
    # Workflow Planning & Execution
    # -------------------------------------------------------------------------
    async def create_plan(
        self, session: AsyncSession, intent_id: str, dossier_id: str
    ) -> WorkflowPlanResponse:
        intent = await intent_registry.get_by_id(session, intent_id)
        if not intent:
            raise IntentNotFoundError(f"Application intent '{intent_id}' not found.")

        dossier = await dossier_builder.get_by_id(session, dossier_id)
        if not dossier:
            raise DossierNotFoundError(f"Application dossier '{dossier_id}' not found.")

        plan = await workflow_plan_compiler.compile_plan(session, intent, dossier)
        return workflow_plan_compiler.to_contract(plan)

    async def get_plan(self, session: AsyncSession, plan_id: str) -> WorkflowPlanResponse:
        plan = await workflow_plan_compiler.get_by_id(session, plan_id)
        if not plan:
            raise ValueError(f"Workflow plan '{plan_id}' not found.")
        return workflow_plan_compiler.to_contract(plan)

    async def execute_local_plan(
        self, session: AsyncSession, plan_id: str, actor: str = "preparation_supervisor"
    ) -> WorkflowPlanResponse:
        plan = await local_execution_coordinator.execute_local_plan(session, plan_id, worker_id=actor)
        return workflow_plan_compiler.to_contract(plan)

    # -------------------------------------------------------------------------
    # Approvals
    # -------------------------------------------------------------------------
    async def list_approvals(
        self, session: AsyncSession, intent_id: Optional[str] = None, status: Optional[str] = None
    ) -> list[ApprovalRequirementResponse]:
        items = await approval_gate_registry.list_approvals(session, intent_id=intent_id, status=status)
        return [approval_gate_registry.to_contract(i) for i in items]

    async def record_approval_decision(
        self, session: AsyncSession, approval_id: str, req: ApprovalDecisionRequest
    ) -> ApprovalRequirementResponse:
        gate = await approval_gate_registry.record_decision(
            session, approval_id, req.decision, actor=req.actor, note=req.note
        )
        return approval_gate_registry.to_contract(gate)

    async def revoke_authorization(
        self, session: AsyncSession, intent_id: str, reason: str, actor: str = "user"
    ) -> int:
        return await approval_gate_registry.revoke_authorization(session, intent_id, reason=reason, actor=actor)

    # -------------------------------------------------------------------------
    # Tasks & Diagnostics
    # -------------------------------------------------------------------------
    async def list_tasks(
        self, session: AsyncSession, intent_id: Optional[str] = None
    ) -> list[PreparationTaskResponse]:
        stmt = select(ApplicationPreparationTaskModel)
        if intent_id:
            stmt = stmt.where(ApplicationPreparationTaskModel.intent_id == intent_id)
        stmt = stmt.order_by(ApplicationPreparationTaskModel.created_at.desc())
        res = await session.execute(stmt)
        return [
            PreparationTaskResponse(
                id=t.id,
                intent_id=t.intent_id,
                plan_id=t.plan_id,
                task_type=t.task_type,
                status=t.status,
                current_step_id=t.current_step_id,
                worker_id=t.worker_id,
                attempt_number=t.attempt_number,
                progress_percent=t.progress_percent,
                last_checkpoint_id=t.last_checkpoint_id,
                error_message=t.error_message,
                created_at=t.created_at,
                updated_at=t.updated_at,
                completed_at=t.completed_at,
            )
            for t in res.scalars().all()
        ]

    async def get_checkpoints(
        self, session: AsyncSession, task_id: str
    ) -> list[PreparationCheckpointResponse]:
        stmt = (
            select(ApplicationPreparationCheckpointModel)
            .where(ApplicationPreparationCheckpointModel.task_id == task_id)
            .order_by(ApplicationPreparationCheckpointModel.created_at.asc())
        )
        res = await session.execute(stmt)
        return [
            PreparationCheckpointResponse(
                id=c.id,
                task_id=c.task_id,
                step_name=c.step_name,
                state_snapshot=c.state_snapshot_json or {},
                created_at=c.created_at,
            )
            for c in res.scalars().all()
        ]

    async def get_settings(self, session: AsyncSession) -> PreparationSettingsConfig:
        settings = await preparation_reservation_manager.get_or_create_settings(session)
        return PreparationSettingsConfig(
            auto_prepare_eligible_jobs=settings.auto_prepare_eligible_jobs,
            max_active_preparations=settings.max_active_preparations,
            max_daily_preparations=settings.max_daily_preparations,
            require_manual_resume_approval=settings.require_manual_resume_approval,
            require_manual_cover_letter_approval=settings.require_manual_cover_letter_approval,
            auto_export_packages=settings.auto_export_packages,
            updated_at=settings.updated_at,
        )

    async def update_settings(
        self, session: AsyncSession, config: PreparationSettingsConfig
    ) -> PreparationSettingsConfig:
        settings = await preparation_reservation_manager.get_or_create_settings(session)
        settings.auto_prepare_eligible_jobs = config.auto_prepare_eligible_jobs
        settings.max_active_preparations = config.max_active_preparations
        settings.max_daily_preparations = config.max_daily_preparations
        settings.require_manual_resume_approval = config.require_manual_resume_approval
        settings.require_manual_cover_letter_approval = config.require_manual_cover_letter_approval
        settings.auto_export_packages = config.auto_export_packages
        await session.flush()
        return config


application_preparation_service = ApplicationPreparationService()
