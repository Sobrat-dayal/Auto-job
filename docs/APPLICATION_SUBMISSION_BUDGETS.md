# AUTONOM — Stage 34 Submission Budgets & Rate-Limit Controls

Implemented in `services/api/app/recruitment/applications/submission/budgets/controller.py` (`SubmissionBudgetController`).

## Enforced Caps (`ApplicationSubmissionSettingsModel`)
- `max_daily_submissions` (default 20)
- `max_weekly_submissions` (default 80)
- `max_per_employer_period` (default 2)
- `max_per_platform_period` (default 15)
- `max_concurrent_submissions` (default 2)

## Conservative `OutcomeUnknown` Capacity Retention
`CONSUMING_STATES = ("reserved", "confirmed", "outcome_unknown")`:
- Attempts that fail strictly **before dispatch** settle to `released`, restoring budget.
- Attempts classified `outcome_unknown` settle to `outcome_unknown`, **keeping the budget slot consumed** so uncertain outcomes never unlock extra submission volume or rapid retries.
- HTTP 429 portal responses record `status = "cooldown"` with `cooldown_until`, blocking subsequent dispatches on that platform with `ProviderRateLimitError` until cooldown expiration.
