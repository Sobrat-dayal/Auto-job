# Crash Recovery & Checkpointing (Stage 35)

Implemented in [recovery.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/reliability/recovery.py):

- `recover_and_reconcile_startup()` re-syncs uningested Stage 34 terminal/uncertain submission intents idempotently, rebuilds all `TrackingProjectionModel` snapshots from `tracking_events`, and transitions interrupted `TrackingWorkerCheckpointModel` entries stuck in `"running"` cleanly to `"recovered_idle"`.
