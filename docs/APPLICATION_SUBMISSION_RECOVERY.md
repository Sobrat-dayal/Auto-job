# AUTONOM — Stage 34 Crash Recovery, Worker Leases & Manual Takeover

## Durable Checkpoints & Lease Recovery
- `ApplicationSubmissionRecoveryCheckpointModel` records SHA-256 hashed milestones (`write_ahead_reserved`, `outcome_unknown_reconciliation_opened`, `confirmed_submitted_receipt_saved`) bound to attempt and dispatch state.
- `ApplicationSubmissionService.recover_stale_attempts` sweeps expired `ApplicationSubmissionWorkerLeaseModel` records whose attempts have no final classification, automatically closing the expired lease, classifying the attempt `OUTCOME_UNKNOWN`, and opening a reconciliation case rather than blindly re-executing dispatch.

## Pause, Cancel & Manual Takeover
- **Pause (`POST /intents/{id}/pause`)**: Transitions pre-dispatch intents safely to `SUSPENDED`.
- **Cancel (`POST /intents/{id}/cancel`)**: Permitted strictly before external dispatch; blocked once an attempt enters `DISPATCHED_AWAITING_OUTCOME` without `DEFINITIVELY_NOT_SUBMITTED` verification.
- **Manual User Submission (`POST /intents/{id}/manual-record`)**: Creates an immutable `manual_user_reported` attempt and `UserReported` receipt when the user completes an application directly in the browser.
