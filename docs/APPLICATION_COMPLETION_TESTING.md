# Stage 33 — Automated Verification & Testing Report

## 1. Backend Pytest Coverage (6 Test Modules — 17 Tests)

- `services/api/tests/test_completion_basic_and_selections.py`:
  - Basic form completion with city-only minimization, DOM readback verification, zero submit.
  - Dropdown verified equivalence (`Bachelor of Technology` -> `bachelors`), enrolled status preservation (`Currently Enrolled`), anti-fabrication experience check (`py_years` untouched), and `MISSING_INFORMATION` escalation.
  - Approved screening question short-variant enforcement under `maxlength="60"` and missing required fact escalation.
- `services/api/tests/test_completion_sensitive_and_guards.py`:
  - Strict separation of ordinary grants from work authorization, voluntary disability self-identification, and legal certification checkbox; explicit scoped resolution workflow + Stage 34 handoff (`submitted_in_stage33=False`).
  - Untrusted prompt injection quarantine audit and cross-profile actor isolation.
- `services/api/tests/test_completion_attachments.py`:
  - Approved PDF resume upload, SHA-256 verification, and Playwright DOM confirmation.
  - Cross-profile artifact leakage rejection (`SessionOwnershipError`).
  - `.docx` rejection against `accept=".pdf"` without extension spoofing (`UnsupportedFileTypeError`).
  - Simulated upload timeout -> `OUTCOME_UNKNOWN` ledger logging + duplicate retry prevention across `resume_session`.
- `services/api/tests/test_completion_dynamic_and_visual.py`:
  - Conditional field reveal (`USA` -> `visa_sponsor`) -> live Stage 32 reinspection & sensitivity approval gate.
  - 4-step wizard traversal across intermediate `Next Step` / `Review` controls stopping cleanly before `#final_submit`.
  - Ambiguous `"Continue"` button blocking and `application.form.save_draft` grant enforcement.
  - Form A -> Form B live locator drift reconstruction plus visual fallback grounding & shifted-viewport coordinate rejection (`1280px` -> `800px`).
- `services/api/tests/test_completion_reliability_and_agents.py`:
  - Playwright browser crash simulation -> durable checkpoint recovery without duplicate upload side effects.
  - Live Stage 25 employer blocklist interruption mid-session and Stage 14 Emergency Stop fail-closed behavior.
  - Per-intent exclusive worker lease locking and end-to-end `SupervisorAgent` 3-step workflow.
- `services/api/tests/test_api_application_completion.py`:
  - End-to-end REST API lifecycle over `/api/v1/application-completion/*`, settings invariant check (`strict_submission_boundary_locked=True`), 20-check pre-submission report, review resolution, cancellation, and OpenAPI audit verifying zero submission routes.

## 2. Frontend & Rust Verification

- `apps/desktop/src/test/ApplicationCompletionWorkspace.test.tsx`: 3 Vitest component tests covering Stage 33 safety banners, session controls, and review resolution.
- Verified together with full `tsc --noEmit`, `vitest run --run`, `vite build`, Ruff checks, cross-stage backend regressions, and `cargo check` / `cargo test`.
