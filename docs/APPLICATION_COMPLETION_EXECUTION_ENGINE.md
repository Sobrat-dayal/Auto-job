# Stage 33 — Execution Engine (`ApplicationCompletionService`)

## 1. Execution State Machine (`CompletionSessionState`)

Stage 33 tracks explicit non-submitting operational states inside `ApplicationCompletionSessionRegistry`:
- `created`, `validating_inputs`, `validating_authorization`, `opening_portal`, `revalidating_form`, `ready_to_fill`
- `filling_fields`, `uploading_approved_documents`, `validating_current_step`, `navigating_authorized_steps`
- `waiting_for_information`, `waiting_for_approval`, `waiting_for_browser_interaction`, `waiting_for_authentication`
- `paused`, `recovering`, `form_completed`, `pre_submission_verification`, `ready_for_submission_handoff`, `partially_completed`
- `failed`, `cancelled`, `stale`

There is **no** `Submitted` state anywhere in Stage 33.

## 2. Step-by-Step Pipeline

1. **Preflight Binding**: `CompletionDossierResolver` loads Stage 31 intent/dossier, verifies actor ownership, checks canonical job openness, and checks Stage 25 policy restrictions. `CompletionFormSchemaResolver` loads the Stage 32 snapshot, field mappings, and sensitive classifications. `CompletionOriginValidator` enforces scheme and origin locks against redirect hijacking.
2. **Idempotent Plan Compilation**: `ExecutionPlanCompiler` produces a deterministic step plan strictly filtering out submission controls (`submission_excluded=True`).
3. **Browser & Challenge Inspection**: `ApplicationCompletionService._ensure_live_page` opens/reattaches Stage 16 `BrowserService`, installs `SubmissionBoundaryGuard` Playwright route interception, revalidates origin, and detects login/MFA/CAPTCHA gates (`WAITING_FOR_AUTHENTICATION`).
4. **Live Schema & Locator Drift Check**: `DynamicFormReinspector.validate_live_schema_and_locators` inspects the live DOM before filling any control; material drift triggers live Stage 32 reinspection and plan v+1 compilation.
5. **Field & Upload Execution Loop**: Processes visible non-submission fields, scanning field labels through `CompletionPromptInjectionGuard`, checking Stage 14 grants & scoped approvals, executing actions, and verifying readback via DOM/visual checks.
6. **Pre-Submission Verification**: `PreSubmissionVerificationEngine` runs 20 checks and builds `Stage34HandoffContract` (`submitted_in_stage33=False`).
