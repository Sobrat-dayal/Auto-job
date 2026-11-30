# Application Form Inspection Lifecycle

## 1. End-to-End Inspection Pipeline

Orchestrated by `FormIntelligenceService.inspect_application_form` in [service.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/service.py):

1. **Authorization & Policy Pre-Check**: Validates Emergency Stop, intent ownership, Stage 25 policies, and Stage 14 `READ` authorization.
2. **Origin & Portal Resolution**: Validates URL scheme/host via `OriginSecurityValidator` (SSRF/loopback/private-IP blocking on live modes) and identifies ATS adapter via `PortalRegistry`.
3. **Inspection Session Initialization**: Opens a sandboxed Stage 16 `BrowserService` session (`FormBrowserSessionManager`), creates `ApplicationFormInspectionModel` (`INITIATED` -> `INSPECTING`), and checkpoints `portal_validated`.
4. **Passive Auth / Anti-Bot Wall Detection**: Detects login walls, MFA prompts, Cloudflare Turnstile/reCAPTCHA, or 403/access blocks. Stops immediately with `AUTHENTICATION_REQUIRED` or `ACCESS_RESTRICTED` (`total_fields_count = 0`, zero bypass).
5. **Hybrid Multi-Signal Extraction**: Collects DOM (`DOMFormInspector`), Accessibility Tree (`AccessibilityFormInspector`), and optional screenshot + OCR (`VisualFormInspector`), then reconciles them (`HybridObservationReconciler`).
6. **Field Classification & Sensitivity Guards**: Resolves priority labels, `ControlType`, `FieldRequiredness`, `SemanticCategory`, validation rules, locators, and `SideEffectRisk` / `SensitiveQuestionGuard`.
7. **Dynamic & Multi-Step Modeling**: Extracts declarative/fixture conditions (`ConditionalLogicAnalyzer`), multi-step transitions (`MultiStepFormModeler`), and structural schema fingerprints (`FormVersionManager`).
8. **Applicant Data Mapping & AI Output Guard**: Maps verified Stage 31 dossier/profile facts via `ApplicantFieldMapper`, flagging conflicts, missing facts, and sensitive manual reviews.
9. **Readiness & Stage 33 Contract Generation**: Evaluates `Stage33ReadinessState` via `FormReadinessEvaluator`, enforcing `submission_confirmed = False` and `completion_executed = False`.

## 2. Inspection Modes (`InspectionMode`)

- `STRUCTURAL`: DOM + Accessibility Tree inspection without visual screenshot capture.
- `HYBRID`: Full DOM + Accessibility Tree + Screenshot + OCR reconciliation.
- `PASSIVE`: Read-only single-screen observation reporting unexplored subsequent steps as `ADDITIONAL_STEPS_UNKNOWN`.
- `FIXTURE_TEST`: Sandboxed HTML fixture testing allowing non-destructive conditional/multi-step transition exploration while blocking live submit and consent actions.
