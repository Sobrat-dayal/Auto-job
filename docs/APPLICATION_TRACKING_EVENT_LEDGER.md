# Application Tracking Event Ledger & Replay (Stage 35)

Implemented in [ledger.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/events/ledger.py) and [projections.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/events/projections.py).

- Every ingestion, portal observation, manual edit, stage update, or withdrawal appends a SHA-256 checksummed row to `tracking_events` with optional unique `idempotency_key`.
- Out-of-order timestamps (`event_timestamp` preceding prior sequence numbers) are sorted chronologically during replay (`reduce_events_to_projection` in [transitions.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/states/transitions.py)) without mutating historical events.
- Corrections append compensating `TrackingEventCorrectionModel` records rather than deleting history.
- Materialized `tracking_projections` and `tracking_stage_history` rows can be wiped and deterministically rebuilt on demand or via crash recovery.
