# AUTONOM — Stage 34 Autonomy Modes & Governance Boundaries

Defined by `SubmissionAuthorizationMode` in `services/api/app/recruitment/applications/submission/contracts.py`:

- `manual_approval` *(default)*: Requires an explicit per-application approval decision in `ApplicationSubmissionAuthorizationLinkModel` before dispatch.
- `bounded_autonomous`: Permits autonomous execution strictly within non-revoked Stage 14 standing grants (`AuthorizationGrantRecord`) + live Stage 25 career policies + daily/weekly/employer/platform budgets, still halting on unapproved legal declarations, duplicate risk, CAPTCHA/MFA, or destination mismatch.
- `preparation_only`: Stage 31–33 preparation/completion may run, but Stage 34 preflight and executor strictly block external submission (`SubmissionAuthorizationError`).
- `suspended`: Temporary pause before external dispatch (`PAUSED` / `SUSPENDED`); resumes only via explicit user action or mode transition.
- `emergency_stop`: Immediate halt triggered globally via Stage 14 killswitch (`EmergencyStopSubmissionError`).
