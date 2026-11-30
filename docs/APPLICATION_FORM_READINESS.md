# Application Form Readiness & Safe Stage 33 Execution Contracts

## 1. Readiness Evaluator (`FormReadinessEvaluator`)

Implemented in [evaluator.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/readiness/evaluator.py) and persisted in `ApplicationFormReadinessReportModel`.

## 2. Readiness States (`Stage33ReadinessState`)

- `PORTAL_ACCESS_BLOCKED`: Login wall, MFA gate, CAPTCHA/Turnstile, or HTTP 403 prevented observation.
- `UNSUPPORTED_PORTAL`: Portal lacks inspectable schema or closed widgets prevent mapping.
- `INSPECTION_STALE`: Live DOM schema or locator validation drifted since snapshot capture (`stale_schema_detected`).
- `REQUIRES_APPLICANT_CLARIFICATION`: Missing required facts or unresolved conflicts (`ApplicationFormMappingConflictModel`, `ApplicationFormMissingInformationModel`).
- `REQUIRES_HUMAN_APPROVAL`: Sensitive/attestation questions require explicit user review (`pending_review_count > 0`).
- `READY_FOR_PARTIAL_COMPLETION`: Current visible step is cleanly mapped, but later steps are marked `ADDITIONAL_STEPS_UNKNOWN`.
- `READY_FOR_AUTHORIZED_COMPLETION`: All steps observed, zero blockers, zero unapproved sensitive gates, valid dossier/intent binding.

## 3. Stage 33 Handoff Contract (`Stage33HandoffContract`)

Every readiness report emits a structured `Stage33HandoffContract`:
- Links `intent_id`, `dossier_id`, `portal_id`, `form_snapshot_id`, `snapshot_version`.
- Summarizes `readiness_state`, `coverage_state`, `valid_locator_count`, `stale_locator_count`, `sensitive_manual_gate_count`.
- Sets `requires_live_revalidation_in_stage33 = True`.
- Enforces invariant flags: **`submission_confirmed = False`** and **`completion_executed = False`**.
