# Application Form Intelligence Automated Testing & Verification

## 1. Stage 32 Backend Pytest Suites (`services/api/tests/`)

All **7** Stage 32 test files covering **21** automated test cases execute cleanly against real SQLite WAL persistence, real Playwright browser instances, and FastAPI ASGI endpoints (**21 passed in 36.59s**):

- **[test_form_portals_and_security.py](file:///e:/proooo/AUTO%20JOB/services/api/tests/test_form_portals_and_security.py)** (6 tests):
  - Honest ATS portal identification (Greenhouse, Workday auth requirement, generic HTML).
  - SSRF/metadata/loopback/scheme/redirect origin blocks.
  - Side-effect guards blocking submit, consent, and live Workday autosave.
  - Prompt injection quarantine and audit event logging.
  - Login wall & Cloudflare Turnstile CAPTCHA detection without bypass (`total_fields_count = 0`).
  - Stage 14 Emergency Stop fail-closed & cross-profile ownership isolation.
- **[test_form_dom_and_accessibility.py](file:///e:/proooo/AUTO%20JOB/services/api/tests/test_form_dom_and_accessibility.py)** (3 tests):
  - Basic HTML form extraction with zero fill & `submission_confirmed=False`.
  - ARIA combobox with listbox options, fieldset radio group aggregation, custom dropzone, and PDF transcript validation.
  - Open Shadow DOM traversal, Closed Shadow DOM explicit limitation reporting, same-origin iframe traversal, and cross-origin iframe isolation honesty.
- **[test_form_visual_and_hybrid.py](file:///e:/proooo/AUTO%20JOB/services/api/tests/test_form_visual_and_hybrid.py)** (1 test):
  - Playwright viewport screenshot + OCR visual grounding evidence capture and responsive viewport resize (`1280px -> 375px`) invalidating pixel coordinates while preserving DOM/AX locators.
- **[test_form_dynamic_and_multistep.py](file:///e:/proooo/AUTO%20JOB/services/api/tests/test_form_dynamic_and_multistep.py)** (4 tests):
  - Conditional sponsorship dependency extraction & fixture branch reveal.
  - 4-step fixture exploration never triggering submit.
  - Mandatory passive honesty (`ADDITIONAL_STEPS_UNKNOWN`, `READY_FOR_PARTIAL_COMPLETION`).
  - Version A -> Version B stale locator detection and ambiguous multi-match flagging.
- **[test_form_mapping_and_readiness.py](file:///e:/proooo/AUTO%20JOB/services/api/tests/test_form_mapping_and_readiness.py)** (4 tests):
  - Stage 31 dossier/resume binding, city-only minimization (no street leak), `"Bachelor of Technology"` -> `"Bachelor's Degree"` equivalence, `Stage33HandoffContract`.
  - Refusal to substitute academic Python projects for paid professional Python experience.
  - Conflicting graduation dates, missing clearance sponsor code, sensitive EEO/work-auth/attestation autofill blocks, and human review versioning.
  - AI output validation rejecting fabricated keys.
- **[test_form_recovery_and_agents.py](file:///e:/proooo/AUTO%20JOB/services/api/tests/test_form_recovery_and_agents.py)** (2 tests):
  - End-to-end `SupervisorAgent` -> `PlanningAgent` -> `application_agent` multi-step DAG workflow.
  - Durable 6-milestone checkpoint persistence, crash recovery, and cooperative cancellation.
- **[test_api_application_forms.py](file:///e:/proooo/AUTO%20JOB/services/api/tests/test_api_application_forms.py)** (1 test):
  - Full `/api/v1/application-forms/*` HTTP lifecycle and OpenAPI schema assertion verifying zero submission/submit routes exist.

## 2. Frontend, Regression & Native Verification Results

- **Stage 32 Frontend Suite (`FormIntelligenceWorkspace.test.tsx`) + Integration Tests**: 4 passed in `FormIntelligenceWorkspace.test.tsx`.
- **Full Desktop Vitest Suite**: **49 test files, 214 tests passed** (`33.86s`).
- **TypeScript & Production Bundle**: `tsc --noEmit` (**0 errors**) + `vite build` (**2537 modules transformed, built in 12.35s**).
- **Cross-Stage Backend Regressions (`pytest`)**: **27 passed in 45.03s** across Stages 13, 16, and 31 (`test_specialist_agents.py`, `test_browser_dom.py`, `test_migrations.py`, `test_application_*.py`).
- **Rust / Tauri Desktop Shell**: `cargo check` clean + `cargo test` (**6 passed, 0 failed**).
