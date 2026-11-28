# Application Workflow Planner & DAG Validator (Stage 31)

## 1. Overview

The `WorkflowPlanCompiler` generates a declarative 10-step execution graph that specifies dependencies, side-effect classes, timeouts, and approval gates.

```mermaid
flowchart TD
    S0[0. Validate Applicant & Job Records] --> S1[1. Verify Career Policies]
    S1 --> S2[2. Select Approved Documents]
    S1 --> S3[3. Resolve Approved Answers]
    S2 --> S4[4. Assemble Application Dossier]
    S3 --> S4
    S4 --> S5[5. Evaluate Application Readiness]
    S5 --> S6[6. Review Required Approval Gates]
    S6 --> S7[7. Live Form Understanding - Stage 32 Boundary]
    S7 --> S8[8. Authorized Form Completion - Stage 33 Boundary]
    S8 --> S9[9. Authorized Submission - Stage 34 Boundary]
    
    style S7 fill:#ff9,stroke:#bb0
    style S8 fill:#ff9,stroke:#bb0
    style S9 fill:#ff9,stroke:#bb0
```

## 2. Capability Boundaries

Steps 0 through 6 represent local preparation steps executable in Stage 31.
Steps 7 through 9 represent future stage capabilities:
- `stage32_form_understanding` (Stage 32)
- `stage33_form_completion` (Stage 33)
- `stage34_application_submission` (Stage 34)

In Stage 31, these future steps are marked `capability_availability = "future_stage"`, and the Local Execution Coordinator halts when reaching this boundary.
