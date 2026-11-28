# Application Preparation Checkpoints & Recovery (Stage 31)

## 1. Overview

Stage 31 integrates durable state checkpoints using SQLite in WAL mode. Every meaningful transition during local preparation is snapshotted:

1. `intent_validated`
2. `documents_resolved`
3. `answers_manifested`
4. `dossier_saved`
5. `readiness_evaluated`
6. `plan_validated`
7. `local_steps_executed`

## 2. Crash Recovery Protocol

```mermaid
sequenceDiagram
    participant Worker as Execution Coordinator
    participant DB as SQLite DB
    participant CP as Checkpoint Manager

    Worker->>DB: Execute Step i
    Worker->>CP: Record Checkpoint (Step i, Artifact Hashes)
    Note over Worker: [Simulated Crash / Desktop Restart]
    Worker->>CP: Query Latest Valid Checkpoint for Plan
    CP-->>Worker: Return Step i State & Output Summary
    Worker->>Worker: Revalidate Inputs (Job & Profile hashes)
    Worker->>DB: Resume Execution from Step i+1
```

Idempotency keys prevent duplicate dossier generation or repeated artifact writes during retries.
