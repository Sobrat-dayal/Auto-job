# AUTONOM — Stage 34: Controlled Job Application Submission Architecture

## 1. Purpose & Phase 7 Position
Stage 34 is the fourth stage of **Phase 7 — Autonomous Job Application Execution**. It consumes:
- **Stage 31** (`ApplicationIntentModel`, `ApplicationDossierModel`)
- **Stage 32** (`ApplicationFormSnapshotModel`)
- **Stage 33** (`ApplicationCompletionSessionModel`, verified field actions, SHA-256 confirmed document attachments, scoped sensitive approvals, and `Stage34HandoffContract`)
- **Stage 25** (Live employer policies, career strategy rules, emergency pause/stop)
- **Stage 27** (`CanonicalJobModel`, `CanonicalEmployerModel`, `JobDuplicateCandidateModel`, `CanonicalJobRelationshipModel`)
- **Stage 14** (`AuthorizationGrantRecord`, `EmergencyStopController`)
- **Stage 16** (`BrowserService` Playwright session runtime)

Stage 34 is the **sole boundary permitted to execute an irreversible job application submission**, guarded by strict preflight checks, scoped grants, SQLite unique duplicate reservations, budget controls, write-ahead logging, authoritative confirmation verification, and non-destructive outcome reconciliation.

## 2. Package Layout (`services/api/app/recruitment/applications/submission/`)
- `contracts.py`: Pydantic v2 DTOs, 19-state `SubmissionIntentState`, `SubmissionAuthorizationMode`, 13-outcome `PreflightOutcome`, `SubmissionOutcomeClassification`, `ReconciliationResultState`, `EvidenceVerificationState`, `SubmissionReceiptSchema`, and `Stage35HandoffContract`.
- `errors.py`: Typed Stage 34 exceptions (`IntentNotFoundError`, `AttemptNotFoundError`, `ApprovalNotFoundError`, `ReconciliationNotFoundError`, `SubmissionOwnershipError`, `EmergencyStopSubmissionError`, `SubmissionAuthorizationError`, `PreflightFailedError`, `DuplicateSubmissionError`, `ReservationConflictError`, `BudgetExhaustedError`, `ProviderRateLimitError`, `DestinationMismatchError`, `JobUnavailableError`, `UnsafeRetrySubmissionError`).
- `intents/registry.py`: `SubmissionIntentRegistry` binding Stage 31/32/33 versions, generating `duplicate_protection_key`, and enforcing valid state transitions.
- `preflight/validator.py`: `FinalSubmissionPreflightValidator` running 24 mandatory checks with TTL expiration.
- `permissions/gate.py`: `SubmissionAuthorizationGate` enforcing Stage 14 Emergency Stop, scoped standing grants, explicit approval links, legal attestation scope checks, and cross-profile isolation.
- `duplicates/checker.py` & `duplicates/reservations.py`: `DuplicateProtectionChecker` and `SubmissionReservationManager` enforcing unique SQLite `duplicate_protection_key` locks, worker leases, and SHA-256 state checkpoints.
- `budgets/controller.py`: `SubmissionBudgetController` tracking daily, weekly, per-employer, and per-platform caps while retaining capacity on `OutcomeUnknown`.
- `execution/adapter.py` & `execution/executor.py`: `ProviderSubmissionAdapter` and `ControlledSubmissionExecutor` performing last-moment auth rechecks, form-action origin validation, Playwright single-click dispatch, and HTTP 429 / crash / timeout isolation.
- `confirmation/observer.py` & `confirmation/receipt.py`: `ConfirmationObserver` and `ReceiptBuilder` distinguishing confirmed outcomes, `IdentifierAbsent`, validation rejections, unconfirmed redirects, and `ExternallyVerified` vs `UserReported` receipts.
- `reconciliation/coordinator.py`: `ReconciliationCoordinator` resolving `OutcomeUnknown` via official provider payloads, portal dashboards, or manual verification without blind duplicate retries.
- `service.py` & `capabilities.py`: Master `ApplicationSubmissionService` and 16 `application.submission.*` multi-agent capabilities.

## 3. Relational Persistence (24 ORM Tables)
Defined in `services/api/app/db/models.py`:
`ApplicationSubmissionIntentModel`, `ApplicationSubmissionIntentVersionModel`, `ApplicationSubmissionPreflightReportModel`, `ApplicationSubmissionPreflightCheckModel`, `ApplicationSubmissionAuthorizationLinkModel`, `ApplicationSubmissionReservationModel`, `ApplicationSubmissionAttemptModel`, `ApplicationSubmissionAttemptEventModel`, `ApplicationSubmissionSideEffectModel`, `ApplicationSubmissionResponseObservationModel`, `ApplicationSubmissionConfirmationEvidenceModel`, `ApplicationSubmissionConfirmationIdentifierModel`, `ApplicationSubmissionReceiptModel`, `ApplicationSubmissionDuplicateCheckModel`, `ApplicationSubmissionDuplicateRelationshipModel`, `ApplicationSubmissionBudgetReservationModel`, `ApplicationSubmissionReconciliationCaseModel`, `ApplicationSubmissionReconciliationCheckModel`, `ApplicationSubmissionRecoveryCheckpointModel`, `ApplicationSubmissionWorkerLeaseModel`, `ApplicationSubmissionReviewRequestModel`, `ApplicationSubmissionErrorModel`, `ApplicationSubmissionAuditEventModel`, and `ApplicationSubmissionSettingsModel`.
