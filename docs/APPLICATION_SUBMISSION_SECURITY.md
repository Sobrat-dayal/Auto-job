# AUTONOM — Stage 34 Security, Prompt Injection Defense & Privacy

- **Origin & `<form action>` Validation**: Blocks navigation or form POST actions resolving to external/unapproved origins (`DestinationMismatchError`).
- **Prompt Injection Defense**: Reuses Stage 32/33 detectors on live submission and confirmation DOM payloads, logging findings to audit/observation metadata while guaranteeing portal text can never escalate grants, weaken policies, or disable budgets.
- **Zero Auth/Anti-Bot Bypass**: Immediately pauses (`AUTHENTICATION_REQUIRED` / `ACCESS_REJECTED`) when encountering login walls, MFA prompts, Cloudflare/CAPTCHA challenges, or HTTP 403 responses.
- **No Credential Exposure & PII Redaction**: Never reads plaintext credentials or echoes full SSN/email payloads in response previews (`_redact_preview`).
- **Strict Ownership & Cross-Profile Isolation**: Enforces actor ownership (`SubmissionOwnershipError`) and matching `applicant_profile_id` scopes across Stage 14 grants.
