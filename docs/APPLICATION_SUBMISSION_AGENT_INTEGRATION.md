# AUTONOM — Stage 34 Multi-Agent Integration (`ApplicationSubmissionCapabilities`)

Implemented in `services/api/app/recruitment/applications/submission/capabilities.py`.

## Registered Capabilities (16 `application.submission.*`)
- **Low-Risk Read/Verify (`pol_system_read_baseline`)**: `application.submission.run_final_preflight`, `verify_authorization`, `check_duplicate_history`, `reserve_budget_slot`, `inspect_confirmation`, `generate_receipt`, `get_status`, `get_diagnostics`.
- **Moderate-Risk Control/Governance**: `application.submission.create_intent`, `request_user_approval`, `record_manual_submission`, `reconcile_uncertain_outcome`, `pause`, `cancel`.
- **High-Risk Execution (`requires_approval = True`)**: `application.submission.acquire_lock`, `application.submission.execute_authorized`.

## Orchestration & Planner
- `PlanningAgent._generate_deterministic_plan` (`services/api/app/orchestration/planner.py`) decomposes submission workflow goals into a 4-step verified DAG (`step_create_submission_intent -> step_final_preflight -> step_execute_submission -> step_verify_receipt`).
- `application_agent` manifest includes all 16 capabilities while preserving `AvailabilityState.LIMITED` until Stage 35 activation.
