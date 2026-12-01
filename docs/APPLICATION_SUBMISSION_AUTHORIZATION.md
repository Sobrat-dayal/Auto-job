# AUTONOM — Stage 34 Submission Authorization & Legal Scope Enforcement

Implemented in `services/api/app/recruitment/applications/submission/permissions/gate.py` (`SubmissionAuthorizationGate`).

## Security Invariants
1. **Fail-Closed Emergency Stop**: Checks both Stage 14 `EmergencyStopController.is_emergency_stop_active` and `recruitment_policy_service.is_emergency_stop_active()`. Any active stop raises `EmergencyStopSubmissionError`.
2. **Non-Submission Grant Isolation**: Preparation (`recruitment.application.prepare`), form inspection (`application.form.inspect_portal`), and form-filling grants (`application.form.fill.*`, `application.form.select.*`, `application.form.attach.*`, `application.form.save_draft`) **never** satisfy final submission authorization (`SUBMISSION_CAPS`).
3. **Scoped Standing Grants (`BOUNDED_AUTONOMOUS`)**: `AuthorizationGrantRecord` rows must be non-revoked, non-expired, within `max_uses`, match `applicant_profile_id`, and match `allowed_employers`, `allowed_origins`, and `allowed_job_categories`.
4. **Manual Per-Application Approvals (`MANUAL_APPROVAL`)**: Standing grants alone are insufficient in Manual Approval mode; an explicit approved `ApplicationSubmissionAuthorizationLinkModel` matching `canonical_job_id` and `portal_origin` (and not linked to a revoked grant) is mandatory.
5. **Legal Attestation Non-Bypass**: Unapproved or expired `ApplicationCompletionSensitiveApprovalModel` items categorized as `legal_declaration`, `consent_acknowledgement`, `legal_attestation`, or `consent` always block final submission regardless of any standing `"execute_authorized"` grant.
6. **Last-Moment Re-Verification**: `ControlledSubmissionExecutor.execute_controlled_submission` re-runs `evaluate_submission_authority` immediately prior to external dispatch.
