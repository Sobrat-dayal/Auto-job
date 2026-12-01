# Duplicate Application Detection & Non-Destructive Supersession (Stage 35)

Implemented in [manager.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/duplicates/manager.py):

- Detects duplicates sharing `canonical_job_id`, `employer_application_id`, or normalized `(employer_name, job_title)`.
- `supersede` marks the losing record `is_duplicate_superseded = True` and `application_outcome = "duplicate_superseded"`, inserts a `TrackingAliasModel` pointer, copies attempt/receipt metadata refs onto the winning record's `consolidated_duplicate_attempts`, and excludes the superseded row from logical analytics counts while keeping all Stage 34 links/receipts and immutable events accessible.
