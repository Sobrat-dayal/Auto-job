# Stage 33 — Sensitive Question & Legal Attestation Approvals

## 1. Hard Separation from Ordinary Fill Grants

Implemented in `CompletionAuthorizationGate` (`preflight/authorization.py`). Generic ordinary fill grants (`application.form.fill.*`) **never** unlock:
- Work authorization questions (`WORK_AUTHORIZATION`)
- Visa sponsorship questions (`SPONSORSHIP`)
- Voluntary EEO/disability/veteran self-identification (`VOLUNTARY_DEMOGRAPHIC`)
- Certification checkboxes & legal attestations (`LEGAL_DECLARATION`, `CONSENT_ACKNOWLEDGEMENT`)

## 2. Scoped Approval Workflow

1. Encountering a sensitive field creates an `ApplicationCompletionSensitiveApprovalModel` record (storing `statement_version_hash`, category, and `decision="pending"`) plus an `ApplicationCompletionReviewRequestModel` item.
2. Session execution safely continues filling independent ordinary fields while recording `requires_pause=WAITING_FOR_APPROVAL` and leaving the sensitive checkbox/radio untouched.
3. Operators resolve requests through `POST /api/v1/application-completion/reviews/{review_id}/resolve` (`approve`, `provide_value`, `decline_to_state`, or `reject`) with explicit expiration (`expires_hours`).
4. On `resume_session`, `CompletionAuthorizationGate` checks that `decision == "approved"`, the approval has not expired, and `statement_version_hash` matches the live legal wording before executing the control.
