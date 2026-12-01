# Stage 35 Desktop UI Workspace

Implemented under [`apps/desktop/src/features/recruitment/application-tracking/`](file:///e:/proooo/AUTO%20JOB/apps/desktop/src/features/recruitment/application-tracking/ApplicationTrackingWorkspace.tsx) and wired to routes `/recruitment/application-tracking`, `/recruitment/pipeline`, `/recruitment/submitted`, `/recruitment/history`, `/recruitment/analytics`, and `/applications` ([App.tsx](file:///e:/proooo/AUTO%20JOB/apps/desktop/src/App.tsx), [navigation.ts](file:///e:/proooo/AUTO%20JOB/apps/desktop/src/config/navigation.ts)):

- **Overview**: Logical counts, Stage 34 sync trigger, manual application entry form, Phase 7 guarantee banner.
- **Pipeline Board**: 6-column Kanban pipeline across real tracked stages showing provenance and conflict badges.
- **All Applications & Detail Drawer**: Search/filter table + manual updates, conflict resolution, responses/assessments/interviews/offers (`Accept Offer` vs `Confirm Hired`), withdrawals, notes, and event timeline.
- **Attention & Follow-Ups**: Urgent reconciliation queue + follow-up draft reviewer (`Outbound disabled in Stage 35`).
- **Duplicates & Imports**: Duplicate consolidation panel + two-step CSV/JSON preview/confirm importer.
- **Recruitment Analytics**: Funnel bars, conversion rates with zero-denominator `"Not Available"` & small-sample caveats, right-censored cohorts, aging buckets, employer/role/source/strategy/agent productivity breakdowns, and CSV/JSON export.
- **Settings & Health**: Portal monitoring toggles, HTTP 429 cooldown enforcement, privacy notification toggles, and data-quality diagnostics.
