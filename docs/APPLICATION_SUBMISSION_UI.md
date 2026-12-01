# AUTONOM — Stage 34 Desktop Submission Control Center & UI Contracts

Implemented in:
- Shared Types: `packages/shared-types/src/application_submission.ts`
- API Client: 25 typed REST methods on `apps/desktop/src/lib/api-client.ts` (`/api/v1/application-submission/*`)
- UI Workspace: `apps/desktop/src/features/recruitment/application-submission/ApplicationSubmissionWorkspace.tsx` and `components/SubmissionSubPanels.tsx`
- Routing & Navigation: `/recruitment/application-submission` (`jobs-application-submission`) in `App.tsx`, `navigation.ts`, `QuickActions.tsx`, and `AgentsWorkspace.tsx`.

## Tabs & Panels
1. **Overview & Queue**: KPI cards (`Prepared / Awaiting`, `Authorized Ready`, `Confirmed Submitted`, `Outcome Unknown (Hold)`), queue launcher, active controls (preflight, approval request, execute, pause, cancel), and manual user submission recorder.
2. **Final Preflight (24)**: Displays detailed pass/fail evidence across all 24 Stage 34 checks and version bindings.
3. **Approval Center**: Approve, reject, or revoke exact per-application submission scopes.
4. **Confirmation & Receipts**: Separates `ExternallyVerified` receipts from `UserReported` entries alongside the write-ahead attempt dispatch ledger and `Stage35HandoffContract` version.
5. **Unknown Outcomes & Recovery**: Interactive reconciliation controls (portal dashboard check, mark `UserReported`, confirm not submitted to unlock safe retry).
6. **Duplicates & Budgets**: Duplicate history audit rows and live daily/weekly/employer/hold capacity metrics.
7. **Policies & Diagnostics**: Submission guardrail configuration and recent audit events/checkpoints.
