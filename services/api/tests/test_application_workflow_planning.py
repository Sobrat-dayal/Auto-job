"""Tests for Stage 31 Application Workflow Planner, DAG Validation, and Capability Registry."""

import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.recruitment.applications.preparation.contracts import (
    IntentCreateRequest,
    SideEffectClass,
    StepCapabilityAvailability,
    WorkflowStepStatus,
)
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.applications.preparation.errors import PlanValidationError
from app.recruitment.applications.preparation.intents.registry import intent_registry
from app.recruitment.applications.preparation.planning.capabilities_registry import (
    preparation_capabilities_registry,
)
from app.recruitment.applications.preparation.planning.compiler import workflow_plan_compiler
from app.recruitment.applications.preparation.planning.validator import plan_validator


def test_capabilities_registry_future_stages_unavailable():
    # Future capabilities MUST be unavailable in Stage 31
    future_caps = [
        "stage32_form_understanding",
        "stage33_form_completion",
        "stage34_application_submission",
        "stage35_application_tracking",
    ]
    for cap_id in future_caps:
        assert preparation_capabilities_registry.is_available(cap_id) is False
        cap = preparation_capabilities_registry.get_capability(cap_id)
        assert cap is not None
        assert cap["availability"] == StepCapabilityAvailability.FUTURE_STAGE


def test_dag_validation_rejects_missing_dependency():
    invalid_steps = [
        {"step_key": "step_a", "dependencies": ["step_non_existent"]},
    ]
    with pytest.raises(PlanValidationError) as exc:
        plan_validator.validate_dag(invalid_steps)
    assert "depends on missing step" in str(exc.value)


def test_dag_validation_rejects_cycles():
    circular_steps = [
        {"step_key": "step_a", "dependencies": ["step_b"]},
        {"step_key": "step_b", "dependencies": ["step_c"]},
        {"step_key": "step_c", "dependencies": ["step_a"]},
    ]
    with pytest.raises(PlanValidationError) as exc:
        plan_validator.validate_dag(circular_steps)
    assert "Cycle detected" in str(exc.value)


@pytest.mark.asyncio
async def test_compile_workflow_plan_creates_10_steps_dag():
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id="job_plan_test_01",
            display_title="Distributed Systems Engineer",
            normalized_title="distributed systems engineer",
            status="active",
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=IntentCreateRequest(
                applicant_profile_id="prof_primary_applicant",
                canonical_job_id="job_plan_test_01",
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

        assert plan is not None
        assert plan.intent_id == intent.id
        assert plan.dossier_id == dossier.id
        assert len(plan.steps) == 10

        # Steps 0-6 are local preparation steps
        for step in plan.steps[:7]:
            assert step.capability_availability != "future_stage"
            assert step.status == WorkflowStepStatus.PENDING.value

        # Steps 7-9 are future stage steps (form understanding, completion, submission)
        for step in plan.steps[7:]:
            assert step.capability_availability == "future_stage"
            assert step.status in (WorkflowStepStatus.PENDING.value, WorkflowStepStatus.BLOCKED_ON_FUTURE_STAGE.value)
