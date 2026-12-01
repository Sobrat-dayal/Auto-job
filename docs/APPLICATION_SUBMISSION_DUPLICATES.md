# AUTONOM — Stage 34 Cross-Strategy Duplicate Prevention & Atomic Reservations

Implemented across `duplicates/checker.py` and `duplicates/reservations.py`:

## Multi-Layer Duplicate Checks (`DuplicateProtectionChecker`)
1. Prior Stage 34 `ApplicationSubmissionReceiptModel` rows for `(applicant_profile_id, canonical_job_id)`.
2. Prior `ApplicationSubmissionAttemptModel` rows across **all** career strategies and monitoring watches (`confirmed_submitted`, `outcome_unknown`, `requires_reconciliation`, or `dispatched_awaiting_outcome`).
3. Legacy historical `Application` table records (`submitted`, `interviewing`, `offer`).
4. Stage 27 `JobDuplicateCandidateModel` and `CanonicalJobRelationshipModel` clusters (blocking cross-posting duplicates without silently merging canonical jobs).

## Atomic Reservation & Worker Concurrency Lock (`SubmissionReservationManager`)
- Uses `duplicate_protection_key` (`sha256(applicant_profile_id|canonical_job_id|recruitment_cycle_ref)[:48]`) enforced by a SQLite **UNIQUE index** on `application_submission_reservations.duplicate_protection_key`.
- Acquires an exclusive `ApplicationSubmissionWorkerLeaseModel` per `submission_intent_id` enforcing concurrent capacity limits and blocking competing workers with `ReservationConflictError`.
- Retains active locks for `finalized_confirmed` and `outcome_unknown`; releases only upon confirmed non-submission (`released`).
