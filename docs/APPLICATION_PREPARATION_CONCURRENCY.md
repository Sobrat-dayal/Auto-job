# Application Preparation Concurrency & Budgeting (Stage 31)

## 1. Concurrency Management

Multiple specialist agents (e.g. Supervisor, Resume Agent, Writing Agent) may operate concurrently.
The `PreparationReservationManager` manages shared resource limits:

- `max_active_preparations`: Default 5 concurrent intent preparations.
- `max_concurrent_llm_tasks`: Default 2 concurrent LLM inference runs.
- `reservation_timeout_minutes`: 30 minutes with automatic expiry.

## 2. Idempotency & Transaction Safety

- Intent reservations use SQLite transactions to prevent race conditions when two agents pick the same job opportunity.
- The unique constraint on `(applicant_profile_id, canonical_job_id, status)` prevents duplicate active intents.
