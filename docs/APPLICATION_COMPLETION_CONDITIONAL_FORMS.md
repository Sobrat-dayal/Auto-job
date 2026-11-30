# Stage 33 — Dynamic Conditional Forms & Schema Revalidation

## 1. Pre-Fill Schema & Locator Revalidation

Before interacting with any control in a step (`start_completion` -> `REVALIDATING_FORM`), `DynamicFormReinspector.validate_live_schema_and_locators` inspects the live Playwright DOM against stored Stage 32 snapshot keys and locators.
- When form structure mutates (e.g., Form A `#old_email` replaced by Form B `#candidate_contact_email`), `material_drift=True` triggers live Stage 32 reinspection (`version_number` increments), reloads mappings and sensitive classifications, and recompiles an updated `ApplicationCompletionExecutionPlanModel` v+1 before filling.

## 2. Dynamic Conditional Branch Discovery

Whenever a `SELECT_DROPDOWN`, `COMBOBOX`, `RADIO_GROUP`, or `CHECKBOX` succeeds (or matches a Stage 32 `snapshot.conditions` trigger):
- Live visible controls are compared against the prior visible field set.
- Newly revealed DOM controls (such as dynamic sponsorship dropdowns revealed by selecting Country = `USA`) trigger immediate Stage 32 reinspection, record an `ApplicationCompletionConditionalBranchModel` trace with `sensitive_reevaluation_triggered=True`, emit `application.completion.conditional_branch_changed`, and subject newly revealed fields to full Stage 14 sensitivity/grant checks.
