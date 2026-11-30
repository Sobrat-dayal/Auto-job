# Stage 33 — Completion Security, Submission Boundary Guard & Isolation

## 1. Multi-Layer Defense Model

1. **Submission Boundary Guard (`security/submission_guard.py`)**:
   - Backend assertion rejects `ControlType.SUBMISSION_CONTROL`, final submit phrases (`Submit Application`, `Apply Now`, `Finalize Application`), and ambiguous terminal `Continue` buttons.
   - Playwright network route interceptor aborts any unexpected `POST`, `PUT`, or `PATCH` to submit-like endpoints (`/submit`, `/apply`, `/applications/confirm`, `/finalize-application`).
2. **Stage 14 Emergency Stop & Scoped Grants (`preflight/authorization.py`)**:
   - Fail-closed checks run at creation, start, every field, navigation, and resume.
   - Generic ordinary fill grants cannot trigger file uploads (`application.form.attach.*`), remote autosave (`application.form.save_draft`), work authorization, demographics, or legal attestations (`ApplicationCompletionSensitiveApprovalModel`).
3. **Live Stage 25 Policy Re-Evaluation**: Checks both Stage 31 policy resolver and active `CareerStrategy.employers` blocklists mid-session.
4. **Origin & Redirect Lock (`preflight/origin.py`)**: Validates portal scheme and domain against the approved Stage 31 destination.
5. **Untrusted Text Prompt Injection Defense (`security/prompt_injection.py`)**: Quarantines adversarial instructions embedded in portal DOM labels or validation banners to `security.prompt_injection_quarantined` audit records.
6. **Cross-Profile Isolation & PII Redaction (`sessions/ownership.py`, `security/data_minimization.py`)**: Blocks unauthorized actors and cross-profile documents; redacts emails, phones, and sensitive values before storage.
