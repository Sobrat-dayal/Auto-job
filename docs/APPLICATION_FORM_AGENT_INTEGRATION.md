# Multi-Agent Integration & Orchestration for Stage 32

## 1. Registered Stage 32 Capabilities (`capabilities.py`)

Registered centrally in `CapabilityRegistry` ([registry.py](file:///e:/proooo/AUTO%20JOB/services/api/app/orchestration/capabilities/registry.py)) under `STAGE32_FORM_CAPABILITIES` (`16` capabilities):
- `application.form.inspect_portal`
- `application.form.inspect_structure`
- `application.form.inspect_accessibility`
- `application.form.capture_observation`
- `application.form.list_fields`
- `application.form.inspect_field`
- `application.form.get_validation_rules`
- `application.form.get_conditions`
- `application.form.get_navigation`
- `application.form.generate_mappings`
- `application.form.validate_mappings`
- `application.form.get_missing_information`
- `application.form.get_sensitive_questions`
- `application.form.get_readiness`
- `application.form.get_history`
- `application.form.cancel_inspection`

## 2. Specialist Agent & Security Baselines

- **Manifest Integration**: Bound cleanly to `application_agent` inside [manifests.py](file:///e:/proooo/AUTO%20JOB/services/api/app/orchestration/agents/manifests.py) (`AvailabilityState.LIMITED` preserved accurately until Stage 34 live execution).
- **Authorization Policy**: All 16 read-only/inspection capabilities included in `pol_system_read_baseline` ([default_policies.py](file:///e:/proooo/AUTO%20JOB/services/api/app/security/authorization/default_policies.py)).
- **Deterministic Multi-Agent Workflow (`PlanningAgent`)**: `planner.py` routes application-form inspection goals through the deterministic DAG:
  1. `step_inspect_portal` (`application.form.inspect_portal`)
  2. `step_verify_mappings` (`application.form.validate_mappings`, depends on `step_inspect_portal`)
  3. `step_evaluate_readiness` (`application.form.get_readiness`, depends on `step_verify_mappings`)
- Verified end-to-end by `SupervisorAgent` in [test_form_recovery_and_agents.py](file:///e:/proooo/AUTO%20JOB/services/api/tests/test_form_recovery_and_agents.py) storing results under `WorkflowContext.step_outputs`.
