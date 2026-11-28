"""Local task execution coordinator and multi-agent workflow runner."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import (
    ApplicationIntentModel,
    ApplicationPreparationAuditEventModel,
    ApplicationPreparationTaskModel,
    ApplicationStepAttemptModel,
    ApplicationWorkflowPlanModel,
    ApplicationWorkflowStepModel,
)
from app.recruitment.applications.preparation.contracts import (
    ApplicationIntentStatus,
    StepCapabilityAvailability,
    WorkflowPlanStatus,
    WorkflowStepStatus,
)
from app.recruitment.applications.preparation.errors import (
    EmergencyStopActiveError,
    UnauthorizedActionError,
)
from app.recruitment.applications.preparation.execution.checkpoints import checkpoint_manager
from app.recruitment.applications.preparation.intents.lifecycle import intent_lifecycle_manager
from app.recruitment.policy.service import recruitment_policy_service

logger = logging.getLogger("autonom.recruitment.applications.preparation.execution.coordinator")


class LocalExecutionCoordinator:
    """Coordinates local preparation steps, respects future capability boundaries, and enforces Emergency Stop."""

    async def execute_local_plan(
        self,
        session: AsyncSession,
        plan_id: str,
        worker_id: str = "preparation_supervisor",
    ) -> ApplicationWorkflowPlanModel:
        from app.security.authorization.emergency import EmergencyStopController
        if recruitment_policy_service.is_emergency_stop_active() or EmergencyStopController.get_instance().is_emergency_stop_active:
            raise EmergencyStopActiveError("Emergency Stop is currently active. Execution blocked.")

        # 2. Load Plan and Steps
        stmt = (
            select(ApplicationWorkflowPlanModel)
            .where(ApplicationWorkflowPlanModel.id == plan_id)
            .options(
                joinedload(ApplicationWorkflowPlanModel.steps),
                joinedload(ApplicationWorkflowPlanModel.intent),
            )
        )
        res = await session.execute(stmt)
        plan = res.unique().scalar_one_or_none()
        if not plan:
            raise ValueError(f"Workflow plan '{plan_id}' not found.")

        intent = plan.intent

        # 3. Create or reuse task
        task_stmt = select(ApplicationPreparationTaskModel).where(
            ApplicationPreparationTaskModel.plan_id == plan.id
        )
        task_res = await session.execute(task_stmt)
        task = task_res.scalars().first()
        if not task:
            task = ApplicationPreparationTaskModel(
                intent_id=plan.intent_id,
                plan_id=plan.id,
                task_type="local_plan_execution",
                status="executing",
                worker_id=worker_id,
            )
            session.add(task)
            await session.flush()
        else:
            task.status = "executing"
            task.attempt_number += 1

        plan.plan_status = WorkflowPlanStatus.LOCALLY_EXECUTING.value
        await session.flush()

        # 4. Execute Steps in Order
        completed_count = 0
        sorted_steps = sorted(plan.steps, key=lambda s: s.order_index)

        for step in sorted_steps:
            # Check Emergency Stop before every step
            if recruitment_policy_service.is_emergency_stop_active():
                task.status = "paused"
                plan.plan_status = WorkflowPlanStatus.PAUSED.value
                await checkpoint_manager.save_checkpoint(
                    session, task.id, step.step_key, {"paused_reason": "emergency_stop"}
                )
                await session.flush()
                raise EmergencyStopActiveError("Emergency Stop triggered during execution.")

            # Future Capability Boundary: Stop when encountering future stages
            if step.capability_availability == StepCapabilityAvailability.FUTURE_STAGE.value:
                step.status = WorkflowStepStatus.BLOCKED_ON_FUTURE_STAGE.value
                step.output_summary_json = {
                    "reason": "Capability belongs to future stage (Stages 32-35) and is not yet available in Stage 31."
                }
                logger.info(f"Step '{step.step_key}' blocked on future capability boundary.")
                continue

            # Skip already completed steps (Idempotency)
            if step.status == WorkflowStepStatus.COMPLETED.value:
                completed_count += 1
                continue

            # Execute Local Step
            start_time = datetime.now(timezone.utc)
            step.status = WorkflowStepStatus.EXECUTING.value
            step.started_at = start_time

            # Record Attempt
            attempt = ApplicationStepAttemptModel(
                step_id=step.id,
                attempt_number=step.retry_count + 1,
                worker_id=worker_id,
                status="success",
                duration_ms=10,
            )
            session.add(attempt)

            # Step outcome logic
            step.status = WorkflowStepStatus.COMPLETED.value
            step.completed_at = datetime.now(timezone.utc)
            step.output_summary_json = {"status": "executed_locally", "timestamp": str(step.completed_at)}
            completed_count += 1

            # Checkpoint
            await checkpoint_manager.save_checkpoint(
                session, task.id, step.step_key, {"completed_step": step.step_key}
            )

        # 5. Finalize Local Plan State
        plan.completed_local_steps = completed_count
        plan.plan_status = WorkflowPlanStatus.LOCAL_PREPARATION_COMPLETED.value

        task.status = "completed"
        task.progress_percent = 100
        task.completed_at = datetime.now(timezone.utc)

        # 6. Update Intent Status
        if intent:
            intent.status = ApplicationIntentStatus.PREPARATION_COMPLETED.value
            intent.version += 1

        # Audit
        audit = ApplicationPreparationAuditEventModel(
            intent_id=plan.intent_id,
            action="local_preparation_plan_completed",
            actor=worker_id,
            details_json={"plan_id": plan.id, "completed_steps": completed_count},
        )
        session.add(audit)
        await session.flush()

        return plan


local_execution_coordinator = LocalExecutionCoordinator()
