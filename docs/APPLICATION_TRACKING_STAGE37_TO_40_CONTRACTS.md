# Downstream Stage 37–40 Typed Boundary Contracts

Implemented in [contracts.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/contracts.py) and `GET /api/v1/application-tracking/records/{tracking_record_id}/downstream-contracts`:

- `Stage37ResponseDraftingContextContract` (`outbound_sending_supported_in_stage35 = False`, `do_not_contact`, `follow_up_eligibility`)
- `Stage38InterviewPreparationContextContract` (latest scheduled/invited interview round, canonical job link, dossier/resume versions)
- `Stage39OfferEvaluationContextContract` (`auto_acceptance_prohibited = True`, salary, currency, deadline)
- `Stage40OutcomeFeedbackSignalContract` (career strategy ref, source platform, response/interview/offer/outcome outcome booleans + provenance)
