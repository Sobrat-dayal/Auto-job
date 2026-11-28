# Application Workflow State Machine (Stage 31)

## 1. Plan Execution States

```mermaid
stateDiagram-v2
    [*] --> PlanReady: Compiled & Validated
    PlanReady --> LocallyExecuting: Start Local Coordinator
    LocallyExecuting --> LocalPreparationCompleted: Steps 0-6 Completed
    LocalPreparationCompleted --> WaitingForFutureStage: Halted at Step 7 Boundary
    LocallyExecuting --> Paused: User Pause / E-Stop
    Paused --> LocallyExecuting: Resume
    LocallyExecuting --> Failed: Permanent Step Error
    PlanReady --> Stale: Inputs Changed
    LocalPreparationCompleted --> Stale: Profile / Job Changed
    WaitingForFutureStage --> Archived: Job Closed / Cancelled
```

## 2. Invariant Rejection of Submission States

The state machine explicitly rejects transitions to:
- `submitted`
- `submitting`
- `application_submitted`
- `external_submission_complete`

Attempting to transition into these states raises an `UnauthorizedActionError`.
