# AUTONOM — Stage 34 Error Hierarchy & Provider Rate Limits

Implemented in `services/api/app/recruitment/applications/submission/errors.py` and mapped to HTTP status codes in `services/api/app/api/v1/endpoints/application_submission.py`:

| Exception | HTTP Status | Meaning & Recovery Behavior |
|---|---:|---|
| `IntentNotFoundError` / `AttemptNotFoundError` / `ApprovalNotFoundError` / `ReconciliationNotFoundError` | `404` | Missing Stage 34 record |
| `EmergencyStopSubmissionError` / `SubmissionAuthorizationError` / `SubmissionOwnershipError` / `DestinationMismatchError` | `403` | Halted immediately before dispatch; logged + review request created where applicable |
| `DuplicateSubmissionError` / `ReservationConflictError` / `UnsafeRetrySubmissionError` | `409` | Conflict / duplicate / unsafe retry prevented cleanly |
| `BudgetExhaustedError` / `ProviderRateLimitError` | `429` | Daily/employer budget exhausted or HTTP 429 cooldown active |
| `PreflightFailedError` / `JobUnavailableError` | `422` | Preflight blockers or job closed mid-flow |
