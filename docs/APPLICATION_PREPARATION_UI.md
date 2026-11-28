# Application Preparation Desktop Workspace UI (Stage 31)

## 1. Overview

The Application Preparation Workspace is accessible at `/recruitment/application-preparation` within the AUTONOM desktop application (Tauri 2 + React + TypeScript + Tailwind CSS).

It implements the approved standard layout with `ModulePage`, `ModuleHeader`, and `ModuleTabs`.

## 2. Workspace Tabs

1. **Overview**: Metric cards for total intents, active preparations, locally prepared packages, review queues, and readiness indicators.
2. **Application Intents**: Operational table of application intents with status filters, candidate details, and actions.
3. **Application Dossiers**: Detailed manifest inspector for resumes, cover letters, portfolio links, and requirements.
4. **Readiness Inspector**: 10-category checklist displaying pass/fail states and remediation hints.
5. **Workflow DAG**: Interactive visualization of the 10-step DAG with clear demarcation of local vs. future stage steps.
6. **Approval Center**: Pending human-in-the-loop decisions (work authorization, legal attestations).
7. **Tasks & Recovery**: Task queue, durable checkpoint inspector, and retry controls.
