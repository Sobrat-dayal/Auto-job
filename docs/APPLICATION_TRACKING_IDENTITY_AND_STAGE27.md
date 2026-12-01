# Stage 27 Canonical Job Identity Merge & Split Integration

Stage 27 merge and split engines ([merge.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/aggregation/identity_operations/merge.py) and [split.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/aggregation/identity_operations/split.py)) notify [registry.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/records/registry.py) inside the same SQLAlchemy transaction:

- **Merge**: Updates `canonical_job_id` to `surviving_job_id`, retains `original_canonical_job_id`, records remap history, increments tracking record version, appends `recruitment.tracking.job_identity_remapped`, and preserves all `tracking_submission_links` and Stage 34 receipts intact.
- **Split**: Separates wrongly merged requisitions cleanly without losing prior attempts, receipts, or timeline events.
