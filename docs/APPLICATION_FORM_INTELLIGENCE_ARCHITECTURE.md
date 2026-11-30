# Application Form Intelligence Engine Architecture (Stage 32)

## 1. Overview & Roadmap Position

Stage 32 implements the **Application Form Understanding Engine** inside **Phase 7 — Autonomous Job Application Execution**. Building cleanly on Stage 31 (`ApplicationIntentModel`, `ApplicationDossierModel`, and verified applicant/document references), Stage 32 inspects authorized application portals using hybrid DOM, ARIA Accessibility Tree, and screenshot/OCR visual grounding to produce validated, immutable form schemas and safe field-to-applicant mappings for Stage 33.

- **Strict Stage 32 Operational Boundary**:
  - **Zero Field Filling on Live Portals**: `forms_filled_count = 0`, `never_filled_verified = True`.
  - **Zero File Uploads**: Approved resume/cover letter mappings bind local `ApplicationDocumentManifestItemModel` SHA-256 metadata with `future_upload_prohibited_in_stage32 = True`.
  - **Zero Consent / Legal Attestation Activation**: Checkboxes/confirmations are blocked from autofill (`auto_fill_blocked = True`).
  - **Zero Application Submission**: `submission_confirmed = False`, `completion_executed = False` across every schema, endpoint, and workflow contract. Submission remains strictly isolated for Stage 34.

## 2. Package Architecture (`services/api/app/recruitment/applications/form_intelligence/`)

- **`service.py` (`FormIntelligenceService`, singleton `form_intelligence_service`)**: End-to-end inspection orchestrator coordinating authorization, portal detection, Playwright sessions, hybrid extraction, classification, conditional/multi-step modeling, applicant data mapping, readiness reporting, and checkpoint recovery.
- **`contracts.py`**: Typed Pydantic v2 enums and data contracts (`InspectionMode`, `PortalSupportCategory`, `PortalAuthState`, `ControlType`, `FieldRequiredness`, `SemanticCategory`, `MappingType`, `MappingConfidence`, `SensitiveQuestionCategory`, `FormCoverageState`, `Stage33ReadinessState`, `Stage33HandoffContract`, `AIFormFieldClassificationContract`).
- **`portals/`**: `registry.py` (`PortalRegistry`) and `authorization.py` (`FormAuthorizationGate`).
- **`security/`**: `origin_validation.py`, `side_effects.py`, `prompt_injection.py`, `redaction.py`.
- **`sessions/`**: `manager.py` (`FormBrowserSessionManager`) integrating Stage 16 `BrowserService`.
- **`observation/`**: `dom_inspector.py`, `accessibility_inspector.py`, `visual_inspector.py`, `hybrid_reconciler.py`.
- **`fields/`**: `classification.py` (`FieldClassifierEngine`), `locators.py` (`FieldLocatorEngine`).
- **`questions/`**: `semantics.py` (`QuestionSemanticAnalyzer`), `sensitive.py` (`SensitiveQuestionGuard`).
- **`dynamic/`**: `conditions.py` (`ConditionalLogicAnalyzer`), `multistep.py` (`MultiStepFormModeler`), `mutations.py`, `versioning.py` (`FormVersionManager`).
- **`mapping/`**: `applicant_fields.py` (`ApplicantFieldMapper`), `ai_classifier.py` (`AIFormOutputValidator`).
- **`readiness/`**: `evaluator.py` (`FormReadinessEvaluator`).
- **`recovery/`**: `checkpoints.py` (`FormRecoveryManager`).
- **`capabilities.py`**: 16 `application.form.*` multi-agent capabilities integrated into `CapabilityRegistry`, `application_agent`, and `PlanningAgent`.

## 3. Data Persistence (32 SQLite ORM Tables)

Defined in [models.py](file:///e:/proooo/AUTO%20JOB/services/api/app/db/models.py):
`ApplicationPortalModel`, `ApplicationPortalVersionModel`, `ApplicationFormSessionModel`, `ApplicationFormInspectionModel`, `ApplicationFormSnapshotModel`, `ApplicationFormVersionModel`, `ApplicationFormStepModel`, `ApplicationFormStepRelationshipModel`, `ApplicationFormFieldModel`, `ApplicationFormFieldVersionModel`, `ApplicationFormFieldLabelModel`, `ApplicationFormFieldOptionModel`, `ApplicationFormValidationRuleModel`, `ApplicationFormConditionModel`, `ApplicationFormDependencyEdgeModel`, `ApplicationFormLocatorModel`, `ApplicationFormVisualEvidenceModel`, `ApplicationFormStructuralEvidenceModel`, `ApplicationFormQuestionClassificationModel`, `ApplicationFormSensitiveQuestionModel`, `ApplicationFormFieldMappingModel`, `ApplicationFormMappingCandidateModel`, `ApplicationFormMappingVersionModel`, `ApplicationFormMappingConflictModel`, `ApplicationFormMissingInformationModel`, `ApplicationFormReviewRequestModel`, `ApplicationFormReadinessReportModel`, `ApplicationFormInspectionTaskModel`, `ApplicationFormCheckpointModel`, `ApplicationFormErrorModel`, `ApplicationFormAuditEventModel`, and `ApplicationFormIntelligenceSettingsModel`.

## 4. API & Desktop Integration

- **REST API**: 32 authenticated endpoints under `/api/v1/application-forms/*` ([application_forms.py](file:///e:/proooo/AUTO%20JOB/services/api/app/api/v1/endpoints/application_forms.py)). Zero submission or autofill endpoints exist.
- **Desktop UI**: `/recruitment/form-intelligence` ([FormIntelligenceWorkspace.tsx](file:///e:/proooo/AUTO%20JOB/apps/desktop/src/features/recruitment/form-intelligence/FormIntelligenceWorkspace.tsx)) backed by typed contracts in [form_intelligence.ts](file:///e:/proooo/AUTO%20JOB/packages/shared-types/src/form_intelligence.ts).
