# Stage 34 Submission Handoff Ingestion (Stage 35)

Implemented in [intake.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/submissions/intake.py).

- Consumes Stage 34 `ApplicationSubmissionIntentModel`, `ApplicationSubmissionAttemptModel`, `ApplicationSubmissionReceiptModel` (`stage35_handoff_json` `contract_version = "34.1.0"`), and `ApplicationSubmissionReconciliationCaseModel`.
- Groups multiple technical attempts under a single `RecruitmentApplicationTrackingRecordModel` keyed by `duplicate_protection_key` or active `(applicant_profile_id, canonical_job_id)`.
- Preserves links in `tracking_submission_links` (`attempt_id` unique) so idempotent re-syncs never create duplicate records or double-count attempts.
- Maps `outcome_unknown` to `submission_outcome_unknown` and raises an urgent `submission_outcome_unknown` item in `tracking_attention_items`.
