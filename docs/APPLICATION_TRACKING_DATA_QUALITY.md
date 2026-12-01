# Tracking Data Quality Checks (Stage 35)

Implemented in [recovery.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/reliability/recovery.py) (`scan_data_quality`):

- Audits Stage 34 `ApplicationSubmissionReceiptModel` entries lacking Stage 35 `tracking_submission_links`.
- Audits missing `TrackingProjectionModel` rows and materialized column vs projection drift.
- Surfaces anomalies in `GET /api/v1/application-tracking/diagnostics` and `TrackingDataQualityIssueModel`.
