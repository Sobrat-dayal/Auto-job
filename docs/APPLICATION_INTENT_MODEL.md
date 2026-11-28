# Application Intent Model & Lifecycle (Stage 31)

## 1. Overview

An **Application Intent** represents the applicant's deliberate decision to prepare for one particular vacancy. It is uniquely indexed to avoid duplicate preparation pipelines across concurrent agents or multiple career strategies.

## 2. Intent Relational Schema

```mermaid
erDiagram
    APPLICATION_INTENT ||--o{ APPLICATION_INTENT_VERSION : tracks
    APPLICATION_INTENT ||--o{ APPLICATION_INTENT_STRATEGY_LINK : shares
    APPLICATION_INTENT ||--o{ APPLICATION_DOSSIER : produces
    APPLICATION_INTENT ||--o{ APPLICATION_WORKFLOW_PLAN : generates
    APPLICATION_INTENT ||--o{ APPLICATION_PREPARATION_RESERVATION : reserves
    APPLICATION_INTENT {
        string id PK
        string owner_id
        string applicant_profile_id FK
        string canonical_job_id FK
        string career_strategy_id
        string preparation_mode
        string status
        string active_dossier_id
        string active_plan_id
        datetime created_at
        datetime updated_at
    }
```

## 3. Cross-Strategy Duplicate Protection

When an opportunity matches multiple active strategies (e.g. "Backend Engineering" and "Fullstack Engineering"), the system creates a single canonical `ApplicationIntentModel` and registers secondary linkages in `ApplicationIntentStrategyLinkModel`. This prevents redundant document generation, duplicate database writes, and accidental double applications.

## 4. Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Validating: Run Preflight
    Validating --> AwaitingInformation: Missing Facts
    Validating --> PreparingDossier: Preflight Passed
    AwaitingInformation --> Validating: Info Provided
    PreparingDossier --> EvaluatingReadiness: Dossier Assembled
    EvaluatingReadiness --> ReadyForPlanning: Readiness Verified
    EvaluatingReadiness --> NeedsReview: Sensitive Question
    NeedsReview --> ReadyForPlanning: Review Resolved
    ReadyForPlanning --> Planning: Compile DAG
    Planning --> PlanReady: Plan Validated
    PlanReady --> PreparationCompleted: Local Steps Executed
    PreparationCompleted --> WaitingForFutureStage: Boundary Reached
    WaitingForFutureStage --> [*]
```

> [!CAUTION]
> The lifecycle explicitly rejects any state named `submitted` or `submitting`.
