# Needs-Attention Queue (Stage 35)

Managed in [queue.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/attention/queue.py):

- Surfaces deduplicated urgent/high/normal attention items for `submission_outcome_unknown`, `status_conflict`, `assessment_due`, `offer_expiring`, `stale_application`, `duplicate_review`, and `portal_blocked`.
- Items close automatically when underlying reconciliation completes, conflicts are resolved, assessments are submitted, or offers receive decisions, or manually via `POST /api/v1/application-tracking/attention/{item_id}/resolve`.
