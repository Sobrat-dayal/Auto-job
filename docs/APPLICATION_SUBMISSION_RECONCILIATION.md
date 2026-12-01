# AUTONOM — Stage 34 Uncertain Outcome Reconciliation

Implemented in `services/api/app/recruitment/applications/submission/reconciliation/coordinator.py` (`ReconciliationCoordinator`).

## No Blind Retries Guarantee
`assert_safe_to_retry` permanently blocks automatic or manual retries whenever an attempt has `CONFIRMED_SUBMITTED` (`DuplicateSubmissionError`) or uncertain/dispatched states (`OUTCOME_UNKNOWN`, `REQUIRES_RECONCILIATION`, `DISPATCHED_AWAITING_OUTCOME`) (`UnsafeRetrySubmissionError`), unless reconciliation has verified `CONFIRMED_NOT_SUBMITTED`.

## Resolution Paths (`run_reconciliation`)
1. **Official Provider Status API Payload**: Evaluates explicit provider status (`submitted`/`received`/`confirmed` -> `CONFIRMED_PREVIOUSLY_SUBMITTED` as `ExternallyVerified`; `not_submitted`/`not_found` -> `CONFIRMED_NOT_SUBMITTED` unlocking a linked child retry with `retry_parent_attempt_id`).
2. **Authorized Portal Dashboard Read**: Parses employer portal application status views for existing submission records vs explicit `"no application on file"`, or surfaces `REQUIRES_AUTHENTICATION` when login/CAPTCHA blocks verification.
3. **Manual User Verification**: Records user-confirmed receipts strictly as `EvidenceVerificationState.USER_REPORTED` (`is_user_reported = True`).
