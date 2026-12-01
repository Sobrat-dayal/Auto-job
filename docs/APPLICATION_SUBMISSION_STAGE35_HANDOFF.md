# AUTONOM — Stage 34 to Stage 35 Application Tracking Handoff Contract

Stage 34 persists `stage35_handoff_json` (`Stage35HandoffContract`, `contract_version = "34.1.0"`) inside `ApplicationSubmissionReceiptModel` (`services/api/app/recruitment/applications/submission/confirmation/receipt.py`):

- `submission_intent_id` & `application_intent_id`
- `canonical_job_id`, `canonical_job_version`, `employer_id`, `employer_name`, `portal_id`
- `career_strategy_ref`, `applicant_profile_ref`
- `submission_attempt_id` & `submission_outcome` (`confirmed_submitted`)
- `confirmation_evidence_ref`, `employer_application_id`, `actual_submission_timestamp`
- `resume_version`, `cover_letter_version`, `dossier_version`
- `authorization_ref`, `duplicate_protection_key`, `reconciliation_state`

Stage 34 stops strictly prior to Stage 35 post-submission status tracking and email synchronization.
