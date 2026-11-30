# Application Form Inspection Recovery, Checkpoints & Cancellation

## 1. Recovery Manager (`FormRecoveryManager`)

Implemented in [checkpoints.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/recovery/checkpoints.py) and backed by `ApplicationFormCheckpointModel`, `ApplicationFormErrorModel`, `ApplicationFormInspectionTaskModel`, and `ApplicationFormAuditEventModel`.

## 2. Durable Inspection Checkpoints

Every inspection records sequential resumable milestones:
1. `portal_validated` (Portal adapter + origin validation verified)
2. `session_ready` (Playwright browser context initialized)
3. `access_gate_checked` (Auth/MFA/CAPTCHA wall check passed passively)
4. `hybrid_observed` (DOM, Accessibility Tree, and Visual OCR signals captured)
5. `schema_persisted` (Steps, fields, conditions, locators, and version diff saved)
6. `mappings_and_readiness_completed` (Applicant mappings, sensitive gates, and Stage 33 contract computed)

## 3. Crash Recovery & Cooperative Cancellation

- **Browser / Sidecar Crash Recovery**: Persisted checkpoints retain the last verified milestone and snapshot ID, allowing `resume_inspection` to continue safely from local SQLite state rather than discarding completed work or blindly retrying unsafe portal interactions.
- **Cooperative Cancellation**: `cancel_form_inspection` (`POST /api/v1/application-forms/inspections/{inspection_id}/cancel`) transitions active inspections to `CANCELLED`, closes associated browser tabs cleanly, emits audit telemetry, and preserves partial read-only observations for review.
