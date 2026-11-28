# AUTONOM Application Preparation Architecture (Stage 31)

## 1. Executive Summary

Stage 31 establishes the **Application Preparation and Workflow Orchestration Engine**, representing the inaugural stage of **Phase 7 — Autonomous Job Application Execution**.

The system bridges recruitment intelligence (Stage 21 Profile, Stage 22 GitHub Evidence, Stage 23 Resumes, Stage 24 Writing, Stage 25 Policy, Stage 27 Canonical Jobs, Stage 28 Requirements, Stage 29 Matching, Stage 30 Opportunity Queue) with execution planning.

```mermaid
flowchart TD
    Queue[Stage 30 Opportunity Queue] --> Intake[Opportunity Intake & Deduplication]
    Intake --> Intent[Application Intent Registry]
    Intent --> Preflight[14 Deterministic Preflight Checks]
    Preflight --> Builder[Application Dossier Builder]
    Builder --> DocSelect[Document Selection Engine Stage 23/24]
    Builder --> AnsSelect[Answer Resolver Engine Stage 24]
    DocSelect --> Dossier[Versioned Application Dossier]
    AnsSelect --> Dossier
    Dossier --> Readiness[Readiness Evaluator: 10 Categories]
    Readiness --> Compiler[Workflow Plan DAG Compiler]
    Compiler --> LocalExec[Local Execution Coordinator]
    LocalExec --> Checkpoint[Durable Checkpoint Storage]
    LocalExec --> FutureBoundary[Halt at Stage 32-35 Future Boundary]
```

## 2. Core Architectural Safety Invariant

The engine strictly enforces four distinct decisions:
1. **Opportunity Suitability**: The vacancy matches applicant preferences (Stage 29).
2. **Preparation Readiness**: AUTONOM has verified local information and documents to build a local package.
3. **Action Authorization**: The user has granted explicit scoped permission under Stage 14/Stage 25.
4. **Submission Confirmation**: An external employer system has verified receipt of the application (Stage 34 only).

> [!IMPORTANT]
> In Stage 31, `submission_confirmed` MUST ALWAYS be `False`. Stage 31 strictly prohibits external submission states, employer form filling, document uploads to employers, or recruiter messaging. Those capabilities belong strictly to Stages 32–35.

## 3. Component Inventory

| Component | Responsibility |
|---|---|
| `ApplicationIntentRegistry` | Idempotent vacancy intake, cross-strategy deduplication, version tracking |
| `PreflightEngine` | 14 deterministic validation checks prior to dossier assembly |
| `DocumentSelectionEngine` | Role-matched resume, cover letter, and portfolio link resolution |
| `DocumentIntegrityValidator` | Cryptographic SHA-256 fingerprinting and format/size verification |
| `AnswerResolverEngine` | Verified profile factual answers and sensitive question classification |
| `ApplicationDossierBuilder` | Assembly of document, answer, and requirement manifests into local packages |
| `ApplicationReadinessEngine` | 10 distinct category readiness evaluation with explainable root causes |
| `WorkflowPlanCompiler` | Declarative 10-step DAG generation with DFS cycle detection |
| `ApprovalGateRegistry` | Mandatory human decision tracking and Stage 14 bounded grant integration |
| `PreparationReservationManager` | Global and per-agent concurrency budgeting and slot reservations |
| `LocalExecutionCoordinator` | Safe execution of 7 local preparation steps and halting at future stage boundary |
| `CheckpointManager` | Durable SQLite state capture for crash recovery and retry safety |
