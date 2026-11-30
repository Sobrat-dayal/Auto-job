# Stage 33 — Multi-Agent Capabilities & Orchestration Integration

## 1. Capability Registry (`application.completion.*`)

Defined in `services/api/app/recruitment/applications/completion/capabilities.py` and registered in `CapabilityRegistry` (`STAGE33_COMPLETION_CAPABILITIES`):
- Execution & Verification: `application.completion.validate_inputs`, `application.completion.get_session`, `application.completion.start`, `application.completion.resolve_fields`, `application.completion.fill_approved_field`, `application.completion.select_approved_option`, `application.completion.fill_approved_answer`, `application.completion.attach_approved_document`, `application.completion.navigate_intermediate`, `application.completion.handle_conditional_reveal`, `application.completion.verify_field_state`, `application.completion.collect_validation_errors`, `application.completion.generate_pre_submission_report`, `application.completion.prepare_handoff`
- Review & Lifecycle Control: `application.completion.request_sensitive_approval`, `application.completion.pause`, `application.completion.resume`, `application.completion.cancel`, `application.completion.get_checkpoint`

*(Note: 18 capabilities total — `validate_inputs` through `get_checkpoint`; read/verify/control capabilities sit in `pol_system_read_baseline` with `RiskLevel.LOW`, while portal mutation capabilities hold `RiskLevel.HIGH` in `CAPABILITY_RISK_MAP` requiring active Stage 14 grants.)*

## 2. Supervisor, Planner & `application_agent` Integration

- `PlanningAgent._generate_deterministic_plan` decomposes `"complete application form"` / `"fill application form"` goals into `step_validate_completion_inputs` -> `step_execute_completion` -> `step_pre_submission_report`.
- `application_agent` manifest (`orchestration/agents/manifests.py`) lists all 18 `application.completion.*` capabilities while preserving Stage 13 `AvailabilityState.LIMITED`.
- `Stage 31 PreparationCapabilitiesRegistry` retains `stage33_form_completion = FUTURE_STAGE` to preserve backward regression contracts.
