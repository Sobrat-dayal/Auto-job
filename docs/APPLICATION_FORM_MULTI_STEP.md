# Application Form Multi-Step Modeling & Honest Coverage

## 1. Overview (`MultiStepFormModeler`)

Implemented in [multistep.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/dynamic/multistep.py) — modeling step sequences (`ApplicationFormStepModel`) and navigation transitions (`ApplicationFormStepRelationshipModel`).

## 2. Mandatory Passive Honesty Principle

When inspecting a live employer portal passively (`explore_multistep_fixtures=False` or live `STRUCTURAL` / `HYBRID` / `PASSIVE` mode):
- If Step 1 contains forward navigation controls (`Next`, `Continue`, `Save & Continue`, `Step 2`) that cannot be safely clicked without side effects, Stage 32 **never guesses or fabricates hidden later steps**.
- Instead:
  - `FormCoverageState` is explicitly marked `ADDITIONAL_STEPS_UNKNOWN`.
  - `InspectionStatus` is marked `PARTIALLY_INSPECTED`.
  - `Stage33ReadinessState` is capped at `READY_FOR_PARTIAL_COMPLETION` (NEVER `READY_FOR_AUTHORIZED_COMPLETION`).
  - `FormReadinessReportModel.unobserved_steps_exist` is `True` with explicit blocker `"Subsequent multi-step screens remain unobserved under passive inspection."`

## 3. Fixture Multi-Step Exploration

Under `InspectionMode.FIXTURE_TEST` with `explore_multistep_fixtures=True`, `FormIntelligenceService` traverses visible `NAVIGATION_BUTTON` transitions (skipping hidden step controls and strictly halted before `SUBMISSION_CONTROL` and `CONSENT_ACTION` elements by `SideEffectGuard`), capturing each step's fields and marking the final step `is_submission_boundary = True` (`FormCoverageState.FULL_FORM_OBSERVED`, `submission_confirmed = False`).
