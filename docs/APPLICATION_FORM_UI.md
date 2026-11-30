# Application Form Understanding Desktop Workspace UI (Stage 32)

## 1. Navigation & Route Mounting

- Route: `/recruitment/form-intelligence` registered in [App.tsx](file:///e:/proooo/AUTO%20JOB/apps/desktop/src/App.tsx).
- Navigation Entry: `jobs-form-intelligence` under **Jobs & Applications** in [navigation.ts](file:///e:/proooo/AUTO%20JOB/apps/desktop/src/config/navigation.ts).
- Shared TypeScript Contracts: [form_intelligence.ts](file:///e:/proooo/AUTO%20JOB/packages/shared-types/src/form_intelligence.ts) and typed client methods in [api-client.ts](file:///e:/proooo/AUTO%20JOB/apps/desktop/src/lib/api-client.ts).

## 2. Workspace Tabs ([FormIntelligenceWorkspace.tsx](file:///e:/proooo/AUTO%20JOB/apps/desktop/src/features/recruitment/form-intelligence/FormIntelligenceWorkspace.tsx))

Built with shared `ModulePage`, `ModuleHeader`, and `ModuleTabs` design primitives featuring permanent Stage 32 boundary indicators (`Forms Filled: 0 (Prohibited)`, `Submissions: 0 (Stage 34 Boundary)`):
1. **`Overview & Portals` (`overview`)**: Live KPI telemetry cards, portal support registry badges, active inspection launcher (bound to Stage 31 intents with HTML fixture / hybrid / passive mode selector), and cancel/refresh controls.
2. **`Form Structure & Fields` (`structure`)**: Interactive `FormStructureTreePanel` displaying discovered steps, fields, semantic badges, requiredness, and selectable `FieldInspectorPanel`.
3. **`Visual Grounding & Locators` (`visual`)**: Side-by-side DOM vs Accessibility Tree vs OCR evidence inspection plus ranked Playwright locator chains with validation/staleness states.
4. **`Applicant Data Mapping` (`mapping`)**: `ApplicantMappingTablePanel` displaying mapped applicant facts, redaction previews, local approved document SHA-256 links, conflict alerts, and missing facts with one-click human approval/rejection.
5. **`Readiness & Stage 33` (`readiness`)**: `Stage33ReadinessPanel` surfacing `Stage33HandoffContract`, blockers, sensitive autofill blocks, and explicit Stage 34 submission lock notice.
6. **`Review Queue & Diagnostics` (`diagnostics`)**: Pending human clarification queue, version diff log, checkpoint milestones, audit events, and runtime safety toggles (`passive_portal_mode_enforced`).
