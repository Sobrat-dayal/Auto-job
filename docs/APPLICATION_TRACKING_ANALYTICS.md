# Logical-Grain Recruitment Analytics (Stage 35)

Implemented in [engine.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/analytics/engine.py).

- **Logical Grain**: Excludes `is_duplicate_superseded == True`, technical retry counts, and `submission_outcome_unknown` records from `submitted_confirmed_count`.
- **Zero-Denominator Discipline**: Any rate with denominator `0` returns `rate_percent: null` and `display_value: "Not Available"`.
- **Small Sample & Cohort Honesty**: Flags `is_small_sample: true` below `small_sample_threshold` (default `5`), separates `externally_verified` vs `user_reported` counts, and tracks `right_censored_recent_count` (<7–14 days).
- **Breakdowns**: Conversion funnel, monthly cohorts, employer, role family, source/portal, career strategy, waiting-application aging buckets, Stage 31–35 agent/workflow productivity, and local CSV/JSON exports.
