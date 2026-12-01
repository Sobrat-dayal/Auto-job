# Manual Tracking Updates & CSV/JSON Imports (Stage 35)

Implemented in [updates.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/manual/updates.py) and [imports.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/manual/imports.py).

- Manual records and edits enforce `UserReported` or `UserConfirmed` provenance so analytics separate verified external signals from self-reported records.
- Historical imports follow a safe two-phase flow:
  1. `POST /api/v1/application-tracking/imports/preview` parses CSV/JSON, validates required fields and date formats, detects existing duplicates, and flags unknown status strings with explicit warnings rather than guessing outcomes.
  2. `POST /api/v1/application-tracking/imports/{batch_id}/confirm` idempotently commits only valid non-duplicate rows (`skip_duplicates=True`).
