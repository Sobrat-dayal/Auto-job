# Application Form Dynamic & Conditional Logic Engine

## 1. Conditional Dependency Modeling (`ConditionalLogicAnalyzer`)

Implemented in [conditions.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/dynamic/conditions.py) and persisted across `ApplicationFormConditionModel` and `ApplicationFormDependencyEdgeModel`.

## 2. Typed Predicate Expressions

Supports declarative DOM expressions (`data-show-if`, `data-depends-on`, `data-condition`, including JSON rules and expressions like `sponsorship == 'yes'`) mapped to `PredicateOperator`:
- `EQUALS`, `NOT_EQUALS`, `INCLUDES`, `NOT_INCLUDES`, `IS_CHECKED`, `IS_SELECTED`, `GREATER_THAN`, `LESS_THAN`, `UNKNOWN_PREDICATE`.

Each condition records:
- `source_field_id`, `target_field_id`, `expected_value`, `effect_type` (e.g., `show_and_require`), `is_observed`, and `evidence_source`.

## 3. Passive Analysis vs. Safe Fixture Exploration

- **Live / Passive Mode (`InspectionMode.STRUCTURAL` / `HYBRID` / `PASSIVE`)**: Strictly read-only. Reads declarative DOM conditional attributes and visible fields without changing form selections or mutating live portal inputs.
- **Sandboxed Fixture Mode (`InspectionMode.FIXTURE_TEST` with `explore_conditional_fixtures=True`)**: Safely tests radio/select branch triggers inside local HTML fixtures (verified non-submit/non-consent controls) to observe newly revealed fields, tagging them cleanly with `revealed_by_fixture_branch`.
- **`mutations.py` (`DOMMutationTracker`)**: Computes before/after DOM field fingerprints to diff added, removed, or requirement-changed fields during fixture exploration.
