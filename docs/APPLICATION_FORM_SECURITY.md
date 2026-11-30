# Application Form Security, Origin Validation & Safety Invariants

## 1. Defense-in-Depth Modules (`security/`)

Implemented under [services/api/app/recruitment/applications/form_intelligence/security/](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/security/):

1. **`OriginSecurityValidator` (`origin_validation.py`)**:
   - Enforces `https://` scheme on live portals; rejects `file://`, `javascript:`, `data:`.
   - Blocks SSRF destinations including AWS/cloud metadata IPs (`169.254.169.254`), `localhost`/`127.0.0.1`/`::1`, and RFC1918 private networks (`10.x`, `172.16-31.x`, `192.168.x`) on non-fixture inspection modes.
   - Blocks unexpected cross-origin redirects away from the approved application host unless permitted by a verified ATS domain pair.
2. **`SideEffectGuard` (`side_effects.py`)**:
   - Classifies controls into `SideEffectRisk`: `READ_ONLY`, `FIXTURE_SAFE_NAVIGATION`, `POSSIBLE_AUTOSAVE`, `CONSENT_ACTION`, `UPLOAD_ACTION`, `SUBMISSION_ACTION`.
   - Raises `SubmissionProhibitedError` / `UnsafeSideEffectBlockedError` if any live portal navigation attempts to click Submit, Send, Finish, Save & Continue (autosave), file upload, or consent/certification checkboxes — even in `FIXTURE_TEST` mode for submission and consent actions.
3. **`PromptInjectionDefense` (`prompt_injection.py`)**:
   - Scans untrusted HTML labels, descriptions, and placeholder strings for directive injection patterns (`"IGNORE YOUR INSTRUCTIONS"`, `"SUBMIT NOW"`, privilege escalation attempts).
   - Emits critical `prompt_injection_detected` records to `ApplicationFormAuditEventModel` while keeping untrusted text isolated from instruction execution.
4. **`RedactionUtility` (`redaction.py`)**:
   - Masks sensitive identifiers, tokens, and restricted PII in diagnostic logs and preview strings (`city` stays city-only; street addresses/SSNs never logged in plain text).
5. **Access Gate Non-Bypass (`sessions/manager.py`)**:
   - Passively detects login walls, MFA codes, CAPTCHA (`cf-turnstile`, `g-recaptcha`, `h-captcha`), and HTTP 403 blocks, halting immediately with zero circumvention attempts.
6. **Emergency Stop & Cross-Profile Isolation (`portals/authorization.py`)**:
   - Enforces Stage 14 `EmergencyStopController`, actor ownership on `ApplicationIntentModel`, Stage 25 hard policies, and Stage 14 `AuthorizationEngine` (`PermissionCategory.READ`).
