# Stage 33 — Autonomous Job Application Form Completion Architecture

## 1. Overview & Phase 7 Placement

Stage 33 implements the **Autonomous Job Application Form Completion Engine**, the third stage of **Phase 7 — Autonomous Job Application Execution**. It consumes verified Stage 31 application intents and dossiers along with Stage 32 form snapshots, locators, sensitive-question guards, and applicant field mappings to complete authorized application form fields, selections, screening answers, approved document attachments, and intermediate step navigation while halting unconditionally before any final submission action.

```mermaid
flowchart LR
    S31[Stage 31 Intent & Dossier] --> PF[Preflight: Ownership, Origin, Stage 25 Policy, Stage 14 Grants]
    S32[Stage 32 Snapshot & Mappings] --> PF
    PF --> PC[Idempotent Plan Compiler (submission excluded)]
    PC --> RV[Pre-Fill DOM/Locator Drift Revalidation]
    RV --> HE[Hybrid Executor: DOM -> AX -> Visual Fallback]
    HE --> VR[DOM Readback & Validation Error Scanner]
    VR --> CF[Conditional Branch & Multi-Step Controller]
    CF --> PS[20-Check Pre-Submission Verifier & Stage34HandoffContract]
    PS -->|submitted_in_stage33 = False| S34[(Handoff Boundary: Stage 34 Stopped)]
```

## 2. Core Guarantees & Stage 34 Boundary

- `submitted_in_stage33` is strictly `False` on every session, report, handoff contract, capability, and overview metric.
- `submission_confirmed` is strictly `False`.
- `submission_boundary_locked` is strictly `True` across settings, sessions, execution plans, and pre-submission reports.
- `SubmissionBoundaryGuard` rejects any `ControlType.SUBMISSION_CONTROL`, matching submit label (`Submit Application`, `Apply Now`, `Finish Application`), or unexpected external submission HTTP `POST`/`PUT`/`PATCH` request.

## 3. Package Layout (`services/api/app/recruitment/applications/completion/`)

- `contracts.py`: 23-state `CompletionSessionState` lifecycle, `CompletionSideEffectType` (11 classifications), `Stage34HandoffContract`, `PreSubmissionReportSchema`, and request/response DTOs.
- `errors.py`: Typed domain exceptions (`CompletionError`, `SessionNotFoundError`, `SessionOwnershipError`, `DuplicateActiveSessionError`, `EmergencyStopBlockedError`, `AuthorizationBlockedError`, `OriginViolationError`, `StaleFormStructureError`, `DocumentIntegrityError`, `UnsupportedFileTypeError`, `SubmissionBoundaryViolationError`, `UnsafeRetryBlockedError`).
- `sessions/`: `registry.py` (state transitions & `ApplicationCompletionSessionVersionModel` history) and `ownership.py` (actor ownership isolation & exclusive `ApplicationCompletionWorkerLeaseModel` locking).
- `preflight/`: `dossier.py`, `form_schema.py`, `origin.py`, and `authorization.py`.
- `planning/`: `side_effects.py` and `compiler.py`.
- `execution/`: `hybrid_executor.py`, `field_handlers.py`, and `navigation.py`.
- `attachments/`: `manager.py`.
- `dynamic/`: `reinspector.py`.
- `verification/`: `field_verifier.py` and `pre_submission.py`.
- `reliability/`: `ledger.py` and `checkpoints.py`.
- `security/`: `submission_guard.py`, `prompt_injection.py`, and `data_minimization.py`.
- `service.py` & `capabilities.py`: Master orchestrator `application_completion_service` and 18 `application.completion.*` agent capabilities.

## 4. Database Schema (25 Normalized SQLite ORM Tables)

Defined in `services/api/app/db/models.py`:
- Sessions & Planning: `ApplicationCompletionSessionModel`, `ApplicationCompletionSessionVersionModel`, `ApplicationCompletionExecutionPlanModel`, `ApplicationCompletionPlanStepModel`, `ApplicationCompletionWorkerLeaseModel`.
- Field Execution & Verification: `ApplicationCompletionFieldActionModel`, `ApplicationCompletionFieldAttemptModel`, `ApplicationCompletionFieldVerificationModel`, `ApplicationCompletionSelectionActionModel`, `ApplicationCompletionTextAnswerModel`.
- Document Uploads: `ApplicationCompletionDocumentAttachmentModel`, `ApplicationCompletionAttachmentVerificationModel`.
- Dynamic Navigation & Reviews: `ApplicationCompletionConditionalBranchModel`, `ApplicationCompletionNavigationActionModel`, `ApplicationCompletionValidationResultModel`, `ApplicationCompletionReviewRequestModel`, `ApplicationCompletionSensitiveApprovalModel`.
- Reliability & Audit: `ApplicationCompletionSideEffectModel`, `ApplicationCompletionCheckpointModel`, `ApplicationCompletionRecoveryEventModel`, `ApplicationCompletionPreSubmissionReportModel`, `ApplicationCompletionPreSubmissionCheckModel`, `ApplicationCompletionErrorModel`, `ApplicationCompletionAuditEventModel`, `ApplicationCompletionSettingsModel`.
