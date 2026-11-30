# Stage 33 — Factual Field Resolution & Anti-Fabrication Guards

## 1. Grounded Value Resolution (`CompletionFieldValueResolver`)

Implemented in `services/api/app/recruitment/applications/completion/execution/field_handlers.py`. Every input value is derived from Stage 31 dossier facts, Stage 32 verified mappings, Stage 21 applicant profile fields, Stage 24 approved answers, or approved human review entries — never improvised or hallucinated.

## 2. Mandatory Integrity & Minimization Rules

- **City-Only Location Minimization**: Requests for `SemanticCategory.CITY` read strictly `location.city`, stripping street addresses and extraneous residence fields.
- **Verified Degree Equivalence**: When Stage 32 records verified option equivalence (`Bachelor of Technology` -> `bachelors`) without ambiguity flags, Stage 33 selects the matching dropdown option; genuinely ambiguous equivalences escalate as `review_required`.
- **Enrolled vs. Completed Education Protection**: Current students (`academic_status = currently_enrolled`) map to `Currently Enrolled` and populate `expected_completion` for expected graduation fields, refusing to assert completed graduation dates on completion-only questions.
- **Zero Professional Experience Inflation**: Questions asking for `full-time professional`, `paid professional`, `commercial`, or `industry` experience inspect only `full_time` / `regular` employment entries. If an applicant only has internships or academic coursework/projects, resolution refuses fabrication and escalates `missing_or_conflicted` -> `WAITING_FOR_INFORMATION`.
- **Missing Mandatory Facts Escalation**: Optional unmapped fields become `optional_skipped`; missing required fields escalate cleanly into `ApplicationCompletionReviewRequestModel` while permitting independent verified fields on the page to complete.
