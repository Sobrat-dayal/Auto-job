# Stage 33 — 20-Check Pre-Submission Verification & Stage 34 Handoff Contract

## 1. Pre-Submission Checklist (`PreSubmissionVerificationEngine`)

Implemented in `services/api/app/recruitment/applications/completion/verification/pre_submission.py`. Deduplicating field actions to the latest attempt per `field_id`, it evaluates **20 verification checks**:
1. `correct_applicant` — Verified applicant identity bound
2. `correct_canonical_job` — Canonical job matched & open
3. `correct_employer` — Employer identity verified
4. `approved_destination` — Approved destination & origin intact
5. `current_form_version` — Current form schema version current
6. `mandatory_fields_complete` — All observed mandatory fields populated
7. `accurate_applicant_values` — Entered values verified by DOM/visual readback
8. `accurate_education` — Education status & expected/completed distinction intact
9. `accurate_employment` — Professional employment history not inflated
10. `approved_technical_claims` — Technical claims grounded in Stage 21/29 evidence
11. `approved_attachments` — Approved documents attached & verified
12. `approved_screening_answers` — Screening answers grounded & within constraints
13. `sensitive_disclosures_handled` — Sensitive disclosures & work-auth reviews handled
14. `legal_attestations_reviewed` — Legal attestations explicitly approved if required
15. `conditional_branches_resolved` — Observed conditional branches & all steps resolved
16. `portal_validation_errors` — Zero unresolved portal validation errors
17. `document_format_compliance` — Required document format & hash restrictions satisfied
18. `duplicate_application_check` — Duplicate application risk checked
19. `current_policy_compliance` — Current Stage 25 policy allows application
20. `submission_boundary_intact` — Submission boundary strictly locked in Stage 33

## 2. `Stage34HandoffContract` (`contract_version = "33.1.0"`)

Emitted with `PreSubmissionReadinessState` (e.g., `READY_FOR_STAGE34_REVIEW`, `MISSING_INFORMATION`, `SENSITIVE_APPROVAL_REQUIRED`, `UPLOAD_INCOMPLETE`, `VALIDATION_ERRORS`, `EXTERNAL_STATE_UNCERTAIN`), unconditionally locking `submitted_in_stage33 = False`, `submission_confirmed = False`, and `requires_live_revalidation_in_stage34 = True`.
