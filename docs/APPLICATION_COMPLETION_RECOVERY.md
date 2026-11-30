# Stage 33 — Crash Recovery, Pause Handling & Safe Cancellation

## 1. Crash & Pause Recovery (`ApplicationCompletionService.resume_session`)

When Playwright closes unexpectedly or an operator pauses for authentication/review:
1. `CompletionAuthorizationGate.assert_emergency_stop_clear()` ensures Emergency Stop is inactive, and `CompletionOwnershipManager.assert_actor_owns_intent` verifies caller ownership.
2. Transitions the session to `RECOVERING` and emits `application.completion.recovery_started`.
3. `_ensure_live_page` spawns a clean Stage 16 Playwright session if the previous browser died.
4. Reconciles any `OUTCOME_UNKNOWN` attachments and side-effect rows against live DOM state before resuming (`_inspect_live_upload_dom_state`), keeping unconfirmed entries in `OUTCOME_UNKNOWN` rather than re-uploading blindly.
5. Writes an `ApplicationCompletionRecoveryEventModel` audit record referencing the latest checkpoint and resumes execution cleanly.

## 2. Exclusive Leases & Safe Cancellation

`CompletionOwnershipManager.acquire_lease` enforces exclusive `ApplicationCompletionWorkerLeaseModel` locks per `intent_id` plus global concurrency caps, releasing leases reliably on completion, exception, or cancellation (`cancel_session`).
