# Application Form Schema Versioning & Stale Drift Detection

## 1. Version Manager (`FormVersionManager`)

Implemented in [versioning.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/dynamic/versioning.py) and persisted across `ApplicationFormSnapshotModel`, `ApplicationFormVersionModel`, `ApplicationFormFieldVersionModel`, and `ApplicationFormMappingVersionModel`.

## 2. Structural Schema Fingerprinting

`FormVersionManager` computes deterministic SHA-256 structural fingerprints over normalized portal domain, step sequence, ordered field keys, control types, requiredness constraints, and conditional rules.

## 3. Version Comparison & Stale Invalidation

When re-inspecting an application intent (`version_number = 1 -> 2`):
- Compares previous snapshot fields against newly observed controls (`added_fields`, `removed_fields`, `modified_fields`, `breaking_changes`).
- Automatically marks prior snapshots `is_stale = True` when structural changes break locator assumptions or add new required screening questions.
- Persists structural diffs inside `ApplicationFormVersionModel` (`diff_summary_json`) so operators can inspect exactly what changed between portal visits and trigger Stage 33 re-validation before any completion workflow proceeds.
