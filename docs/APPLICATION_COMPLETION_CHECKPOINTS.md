# Stage 33 — Durable Checkpoints & Execution Plans

## 1. Checkpoint Architecture (`CompletionCheckpointRecoveryManager`)

Implemented in `services/api/app/recruitment/applications/completion/reliability/checkpoints.py`, persisting `ApplicationCompletionCheckpointModel` rows synchronized with Stage 20 `CheckpointManager`:
- Records step milestones (`authorization_preflight`, `form_revalidated`, `field_group_completed`, `step_completed`, `pre_submission_reviewed`).
- Persists `plan_version`, `current_step_key`, `form_schema_version`, `completed_action_ids`, `field_verifications`, `attachment_states`, `outstanding_reviews`, `side_effect_refs`, `authorization_snapshot_json`, and deterministic SHA-256 `state_hash`.
- Explicitly redacts/excludes raw sensitive answers or credentials from checkpoints and logs.

## 2. Idempotent Plan Compilation (`ExecutionPlanCompiler`)

Implemented in `planning/compiler.py`, compiling `ApplicationCompletionExecutionPlanModel` and ordered `ApplicationCompletionPlanStepModel` rows for non-submission controls (`submission_excluded=True`), keyed by `session_id`, `snapshot_id`, and `form_version`.
