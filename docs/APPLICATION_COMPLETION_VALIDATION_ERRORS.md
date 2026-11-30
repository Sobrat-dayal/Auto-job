# Stage 33 — Portal Validation Error Inspection

## 1. Live Validation Scanning (`inspect_portal_validation_errors`)

Implemented in `services/api/app/recruitment/applications/completion/verification/field_verifier.py`.
After completing fields in a step (`VALIDATING_CURRENT_STEP`), Stage 33:
1. Marks prior unresolved `ApplicationCompletionValidationResultModel` rows for `(session_id, step_key)` as `is_resolved = True`.
2. Evaluates visible DOM controls matching `[aria-invalid="true"]`, `input:invalid`, `select:invalid`, and `textarea:invalid` (filtering out hidden off-step controls using computed CSS visibility).
3. Extracts visible portal error banners (`[role="alert"]`, `.error-message`, `.field-error`, `.invalid-feedback`).
4. Runs every observed error message through `CompletionPromptInjectionGuard.scan_and_audit` before saving `ApplicationCompletionValidationResultModel` entries classified into categories such as `required_field_missing`, `invalid_phone`, `invalid_date`, `file_rejected`, or `portal_validation_error`.
