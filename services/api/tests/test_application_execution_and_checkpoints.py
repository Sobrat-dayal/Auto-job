"""Tests for Stage 31 Local Execution Coordinator, Checkpoints, and Emergency Stop."""

import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.recruitment.applications.preparation.contracts import (
    ApplicationIntentStatus,
    IntentCreateRequest,
    WorkflowPlanStatus,
    WorkflowStepStatus,
)
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.applications.preparation.errors import EmergencyStopActiveError
from app.recruitment.applications.preparation.execution.checkpoints import checkpoint_manager
from app.recruitment.applications.preparation.execution.coordinator import local_execution_coordinator
from app.recruitment.applications.preparation.intents.registry import intent_registry
from app.recruitment.applications.preparation.planning.compiler import workflow_plan_compiler
from app.recruitment.policy.service import recruitment_policy_service


@pytest.mark.asyncio
async def test_execute_local_plan_runs_local_steps_and_halts_at_future_boundary():
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id="job_exec_test_01",
            display_title="Cloud Infrastructure Architect",
            normalized_title="cloud infrastructure architect",
            status="active",
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=IntentCreateRequest(
                applicant_profile_id="prof_primary_applicant",
                canonical_job_id="job_exec_test_01",
            ),
        )

        dossier = await dossier_builder.build_dossier(
            session=session,
            intent=intent,
            actor="test_runner",
        )

        plan = await workflow_plan_compiler.compile_plan(
            session=session,
            intent=intent,
            dossier=dossier,
        )

        # Execute local steps
        executed_plan = await local_execution_coordinator.execute_local_plan(
            session=session,
            plan_id=plan.id,
            worker_id="worker_test_01",
        )

        assert executed_plan is not None
        assert executed_plan.plan_status == WorkflowPlanStatus.LOCAL_PREPARATION_COMPLETED.value

        # Local preparation steps (first 7) must be completed
        for step in executed_plan.steps[:7]:
            assert step.status == WorkflowStepStatus.COMPLETED.value

        # Future steps (7-9) must be halted at capability boundary
        for step in executed_plan.steps[7:]:
            assert step.status == WorkflowStepStatus.BLOCKED_ON_FUTURE_STAGE.value

        # Check intent state updated to PREPARATION_COMPLETED
        updated_intent = await intent_registry.get_by_id(session, intent.id)
        assert updated_intent.status == ApplicationIntentStatus.PREPARATION_COMPLETED.value


@pytest.mark.asyncio
async def test_emergency_stop_blocks_execution():
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id="job_exec_estop_01",
            display_title="Security Engineer",
            normalized_title="security engineer",
            status="active",
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=IntentCreateRequest(
                applicant_profile_id="prof_primary_applicant",
                canonical_job_id="job_exec_estop_01",
            ),
        )

        dossier = await dossier_builder.build_dossier(
            session=session,
            intent=intent,
            actor="test_runner",
        )

        plan = await workflow_plan_compiler.compile_plan(
            session=session,
            intent=intent,
            dossier=dossier,
        )

        # Activate Emergency Stop
        recruitment_policy_service.set_emergency_stop(True)
        try:
            with pytest.raises(EmergencyStopActiveError):
                await local_execution_coordinator.execute_local_plan(
                    session=session,
                    plan_id=plan.id,
                    worker_id="worker_estop",
                )
        finally:
            recruitment_policy_service.set_emergency_stop(False)
