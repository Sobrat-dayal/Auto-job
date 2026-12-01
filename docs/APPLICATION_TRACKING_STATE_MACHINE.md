# Application Tracking State Machine & Non-Inference Rules (Stage 35)

Defined across [contracts.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/contracts.py), [normalization.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/states/normalization.py), and [transitions.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/states/transitions.py).

## Separate Dimensions
- `OperationalState`: `opportunity_identified` -> `application_prepared` -> `submitted_confirmed` / `submission_outcome_unknown` / `submission_failed` / `requires_manual_reconciliation`
- `EmployerRecruitmentStage`: `not_yet_known`, `application_received`, `under_review`, `screening_scheduled`, `assessment_invited/completed`, `interview_invited/in_progress/completed`, `final_round`, `offer_extended`, `closed_*`
- `ApplicationOutcome`: `undecided`, `offer_received`, `offer_accepted`, `offer_declined`, `hired_confirmed`, `rejected`, `withdrawn_by_applicant`, `expired_no_outcome`, `duplicate_superseded`
- `JobPostingStatus`: `active`, `closed`, `reopened`, `expired`, `unknown`

## Strict Anti-Fabrication Guarantees
1. Submission confirmation maps only to `application_received` + `undecided`, never `under_review`.
2. `job_posting_status == "closed"` never infers `rejected`.
3. `SubmissionOutcomeUnknown` never counts as confirmed submitted or rejected.
4. `offer_accepted` never automatically advances to `hired_confirmed`; explicit hire confirmation is required.
5. Incompatible cross-source transitions flag `has_status_conflict = True`, set `provenance_status = "conflicted"`, preserve conflicting evidence, and open a `status_conflict` attention item.
