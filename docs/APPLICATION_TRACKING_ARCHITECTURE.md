# Application Tracking Architecture (Stage 35)

Stage 35 is the fifth and final stage of **Phase 7 — Autonomous Job Application Execution** in AUTONOM. It establishes an append-only, event-sourced, non-destructive post-submission tracking, recruitment pipeline, outcome management, follow-up guardrail, and logical-grain analytics engine in [`services/api/app/recruitment/applications/tracking/`](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/service.py).

## Core Architectural Principles

1. **Logical Application Identity vs Technical Attempts**: Multiple submission attempts/retries against one canonical opportunity map to a single logical `RecruitmentApplicationTrackingRecordModel` via `TrackingSubmissionLinkModel`.
2. **Independent State Dimensions**: Operational state, employer recruitment stage, application outcome, job posting status, and provenance status evolve independently so job closure never implies rejection and submission confirmation never fabricates employer review.
3. **Append-Only Event Ledger & Replayable Projections**: Immutable `TrackingEventModel` records + audited `TrackingEventCorrectionModel` records allow deterministic chronological projection rebuilds (`TrackingProjectionModel` & `TrackingStageHistoryModel`).
4. **Honest Provenance & Analytics**: Verified/source-backed signals remain distinct from `UserReported` records, zero denominators render `"Not Available"`, small samples display explicit caveats, and Stage 36–40 actions stay strictly behind typed read-only intake contracts with zero outbound email sending.
