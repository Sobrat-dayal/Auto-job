# AUTONOM — Stage 34 Final 24-Check Preflight Validation (`APPLICATION_FINAL_PREFLIGHT`)

Implemented in `services/api/app/recruitment/applications/submission/preflight/validator.py` (`FinalSubmissionPreflightValidator`).

## Check Catalog
Before any reservation lock or portal dispatch occurs, every `ApplicationSubmissionIntentModel` is evaluated across **24 deterministic checks**:
1. `trusted_actor`: Verifies ownership (`intent.owner_id` vs `actor_id`, rejecting cross-profile impersonation).
2. `application_intent`: Verifies bound Stage 31 `ApplicationIntentModel`.
3. `canonical_job`: Confirms bound `CanonicalJobModel` identity and version.
4. `employer_identity`: Confirms resolved employer name / ID.
5. `job_availability`: Evaluates `JobAvailabilityState` (`closed`, `expired`, `archived`, `filled`, `cancelled` -> `JOB_UNAVAILABLE`).
6. `application_destination`: Verifies approved portal origin matches Stage 33 session and live browser URL (`DESTINATION_MISMATCH` if altered).
7. `stage33_completion`: Confirms Stage 33 completion actions resolved cleanly without pending validation errors or `submitted_in_stage33 == True`.
8. `required_documents`: Confirms dossier integrity and version binding.
9. `upload_verification`: Rejects any upload in `upload_outcome == outcome_unknown` or incomplete upload state (`UPLOAD_UNCERTAIN`).
10. `applicant_fact_integrity`: Ensures no ungrounded experience inflation or fabrication flags remain.
11. `screening_answers`: Blocks on unresolved `missing_fact_or_review` questions (`NEEDS_APPLICANT_REVIEW`).
12. `sensitive_approvals`: Blocks if work authorization, sponsorship, or demographic prompts remain unapproved (`NEEDS_SENSITIVE_APPROVAL`).
13. `legal_declarations`: Blocks if any legal declaration / certification checkbox lacks an explicit non-expired approval (`NEEDS_SENSITIVE_APPROVAL`).
14. `employer_policies`: Checks live Stage 25 employer blocklists & strict allowlist mode (`BLOCKED_BY_POLICY`).
15. `career_restrictions`: Validates active career strategy rules and policy version.
16. `source_restrictions`: Verifies approved portal / source access configuration.
17. `submission_authorization`: Validates Stage 14 standing grant or explicit per-application approval (`NEEDS_AUTHORIZATION`).
18. `duplicate_application_status`: Checks internal receipts, attempts, legacy applications, and Stage 27 duplicate clusters (`BLOCKED_AS_DUPLICATE` / `EXISTING_SUBMISSION_UNKNOWN`).
19. `budget_availability`: Verifies daily, weekly, per-employer, and per-platform quota.
20. `rate_limits`: Confirms no active HTTP 429 cooldown for target portal.
21. `browser_session_health`: Verifies Playwright session or official provider API adapter readiness.
22. `submission_control_identity`: Confirms visible final submission control presence on Stage 32 snapshot / live DOM.
23. `emergency_stop`: Enforces Stage 14 `EmergencyStopController` clear state.
24. `side_effect_ledger_state`: Ensures zero unresolved Stage 33 `OUTCOME_UNKNOWN` side effects.

## Version Bindings & TTL Invalidation
Every `ApplicationSubmissionPreflightReportModel` binds `{dossier_version, form_version, policy_version, duplicate_protection_key}`, supersedes prior active reports on re-evaluation, expires after `preflight_ttl_seconds` (default 600s), and is invalidated whenever an explicit approval changes.
