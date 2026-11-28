"""Workflow Plan Compiler and DAG Generation Engine."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import (
    ApplicationDossierModel,
    ApplicationIntentModel,
    ApplicationStepDependencyModel,
    ApplicationWorkflowPlanModel,
    ApplicationWorkflowPlanVersionModel,
    ApplicationWorkflowStepModel,
)
from app.recruitment.applications.preparation.contracts import (
    SideEffectClass,
    StepCapabilityAvailability,
    WorkflowPlanResponse,
    WorkflowPlanStatus,
    WorkflowStepResponse,
    WorkflowStepStatus,
)
from app.recruitment.applications.preparation.planning.capabilities_registry import preparation_capabilities_registry
from app.recruitment.applications.preparation.planning.validator import plan_validator

logger = logging.getLogger("autonom.recruitment.applications.preparation.planning.compiler")


class WorkflowPlanCompiler:
    """Compiles declarative workflow execution plans with dependency graphs."""

    async def get_by_id(
        self, session: AsyncSession, plan_id: str
    ) -> Optional[ApplicationWorkflowPlanModel]:
        stmt = (
            select(ApplicationWorkflowPlanModel)
            .where(ApplicationWorkflowPlanModel.id == plan_id)
            .options(
                joinedload(ApplicationWorkflowPlanModel.steps).joinedload(
                    ApplicationWorkflowStepModel.dependencies
                ),
                joinedload(ApplicationWorkflowPlanModel.versions),
            )
        )
        res = await session.execute(stmt)
        return res.unique().scalar_one_or_none()

    async def compile_plan(
        self,
        session: AsyncSession,
        intent: ApplicationIntentModel,
        dossier: ApplicationDossierModel,
    ) -> ApplicationWorkflowPlanModel:
        # Define the canonical steps & dependencies DAG
        raw_steps = [
            {
                "step_key": "step_validate_records",
                "title": "Validate Applicant & Job Records",
                "capability_id": "application.intake.validate",
                "dependencies": [],
                "order_index": 0,
            },
            {
                "step_key": "step_verify_policies",
                "title": "Verify Career Policies",
                "capability_id": "application.policy.verify",
                "dependencies": ["step_validate_records"],
                "order_index": 1,
            },
            {
                "step_key": "step_resolve_documents",
                "title": "Select Approved Documents",
                "capability_id": "application.documents.resolve",
                "dependencies": ["step_verify_policies"],
                "order_index": 2,
            },
            {
                "step_key": "step_resolve_answers",
                "title": "Resolve Screening Answers",
                "capability_id": "application.answers.resolve",
                "dependencies": ["step_verify_policies"],
                "order_index": 3,
            },
            {
                "step_key": "step_assemble_dossier",
                "title": "Assemble Application Dossier",
                "capability_id": "application.dossier.prepare",
                "dependencies": ["step_resolve_documents", "step_resolve_answers"],
                "order_index": 4,
            },
            {
                "step_key": "step_evaluate_readiness",
                "title": "Evaluate Application Readiness",
                "capability_id": "application.readiness.evaluate",
                "dependencies": ["step_assemble_dossier"],
                "order_index": 5,
            },
            {
                "step_key": "step_review_approval_gates",
                "title": "Review Required Approval Gates",
                "capability_id": "application.approvals.check",
                "dependencies": ["step_evaluate_readiness"],
                "order_index": 6,
            },
            # Future Stages: Explicitly Unavailable in Stage 31
            {
                "step_key": "step_future_stage32_form_understanding",
                "title": "Live Form Understanding (Stage 32)",
                "capability_id": "stage32_form_understanding",
                "dependencies": ["step_review_approval_gates"],
                "order_index": 7,
            },
            {
                "step_key": "step_future_stage33_form_completion",
                "title": "Authorized Form Completion (Stage 33)",
                "capability_id": "stage33_form_completion",
                "dependencies": ["step_future_stage32_form_understanding"],
                "order_index": 8,
            },
            {
                "step_key": "step_future_stage34_application_submission",
                "title": "Authorized Submission (Stage 34)",
                "capability_id": "stage34_application_submission",
                "dependencies": ["step_future_stage33_form_completion"],
                "order_index": 9,
            },
        ]

        # 1. Validate DAG
        plan_validator.validate_dag(raw_steps)

        # 2. Create Plan Record
        plan = ApplicationWorkflowPlanModel(
            intent_id=intent.id,
            dossier_id=dossier.id,
            version_number=1,
            plan_status=WorkflowPlanStatus.PLAN_READY.value,
            total_steps=len(raw_steps),
            completed_local_steps=0,
            is_valid=True,
        )
        session.add(plan)
        await session.flush()

        step_models: dict[str, ApplicationWorkflowStepModel] = {}

        # 3. Create Step Models
        for s in raw_steps:
            cap_meta = preparation_capabilities_registry.get_capability(s["capability_id"])
            avail = cap_meta["availability"] if cap_meta else StepCapabilityAvailability.UNAVAILABLE
            side_effect = cap_meta["side_effect_class"] if cap_meta else SideEffectClass.LOCAL_COMPUTATION

            step = ApplicationWorkflowStepModel(
                plan_id=plan.id,
                step_key=s["step_key"],
                step_title=s["title"],
                capability_id=s["capability_id"],
                capability_availability=avail.value,
                side_effect_class=side_effect.value,
                status=WorkflowStepStatus.PENDING.value,
                order_index=s["order_index"],
                requires_approval=s["step_key"] in ("step_review_approval_gates", "step_future_stage34_application_submission"),
                approval_status="pending" if s["step_key"] in ("step_review_approval_gates", "step_future_stage34_application_submission") else "approved",
                idempotency_key=f"step:{plan.id}:{s['step_key']}",
            )
            session.add(step)
            step_models[s["step_key"]] = step

        await session.flush()

        # 4. Create Step Dependencies
        for s in raw_steps:
            current_step = step_models[s["step_key"]]
            for dep_key in s["dependencies"]:
                parent_step = step_models[dep_key]
                dep_model = ApplicationStepDependencyModel(
                    step_id=current_step.id,
                    depends_on_step_id=parent_step.id,
                    dependency_type="hard",
                )
                session.add(dep_model)

        # 5. Add Plan Version
        plan_ver = ApplicationWorkflowPlanVersionModel(
            plan_id=plan.id,
            version_number=1,
            step_graph_json={"steps": [s["step_key"] for s in raw_steps]},
            change_summary="Initial compiled workflow plan with 7 local steps and 3 future execution gates.",
        )
        session.add(plan_ver)

        intent.active_plan_id = plan.id
        await session.flush()
        return await self.get_by_id(session, plan.id)

    def to_contract(self, plan: ApplicationWorkflowPlanModel) -> WorkflowPlanResponse:
        steps_out: list[WorkflowStepResponse] = []
        for s in (plan.steps or []):
            try:
                dep_ids = [d.depends_on_step_id for d in (s.dependencies or [])]
            except Exception:
                dep_ids = []
            steps_out.append(WorkflowStepResponse(
                id=s.id,
                plan_id=s.plan_id,
                step_key=s.step_key,
                step_title=s.step_title,
                capability_id=s.capability_id,
                capability_availability=StepCapabilityAvailability(s.capability_availability),
                side_effect_class=SideEffectClass(s.side_effect_class),
                status=WorkflowStepStatus(s.status),
                order_index=s.order_index,
                requires_approval=s.requires_approval,
                approval_status=s.approval_status,
                timeout_seconds=s.timeout_seconds,
                retry_count=s.retry_count,
                max_retries=s.max_retries,
                idempotency_key=s.idempotency_key,
                dependencies=dep_ids,
                output_summary=s.output_summary_json or {},
                error_message=s.error_message,
                started_at=s.started_at,
                completed_at=s.completed_at,
            ))

        return WorkflowPlanResponse(
            id=plan.id,
            intent_id=plan.intent_id,
            dossier_id=plan.dossier_id,
            version_number=plan.version_number,
            plan_status=WorkflowPlanStatus(plan.plan_status),
            total_steps=plan.total_steps,
            completed_local_steps=plan.completed_local_steps,
            is_valid=plan.is_valid,
            validation_error=plan.validation_error,
            steps=steps_out,
            created_at=plan.created_at,
            updated_at=plan.updated_at,
        )


workflow_plan_compiler = WorkflowPlanCompiler()
