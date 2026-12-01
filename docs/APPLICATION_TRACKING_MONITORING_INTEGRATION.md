# Stage 30 Continuous Monitoring & Outbox Integration

- **Job Closure Isolation**: [registry.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/records/registry.py) exposes `sync_job_posting_closure` (`POST /api/v1/application-tracking/canonical-jobs/posting-status-sync`) so Stage 30 job-closed/reopened events update `job_posting_status` independently while leaving `employer_stage` and `application_outcome` untouched.
- **Deduplicated Outbox Notifications**: [monitoring.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/portals/monitoring.py) creates linked `RecruitmentAlertEventModel` and `RecruitmentNotificationOutboxModel` entries guarded by `TrackingNotificationDedupModel.dedup_key` and default privacy sanitization.
