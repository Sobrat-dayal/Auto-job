# AUTONOM — Stage 34 Confirmation Observation & Identifier Integrity

Implemented in `services/api/app/recruitment/applications/submission/confirmation/observer.py` (`ConfirmationObserver`).

## Observation Discipline
- **Never Assumed on Redirect / Generic 200**: A redirect to `/careers`, `/jobs`, `/home`, or generic HTTP 200 lacking explicit submission acknowledgment is classified `OUTCOME_UNKNOWN` (requiring reconciliation), never `CONFIRMED_SUBMITTED`.
- **Pre-Submission Rejection Detection**: HTTP 400/422 or validation error messages classify as `VALIDATION_REJECTED_BEFORE_SUBMISSION`; job-closed indicators or HTTP 410 classify `DEFINITIVELY_NOT_SUBMITTED` and release reservations.
- **Identifier Integrity**: Only extracts identifiers labeled with confirmation/application/tracking/reference tags and explicitly rejects values matching `canonical_job_id` or `Job ID:` / `Req ID:` tokens.
- **IdentifierAbsent Preserved Honestly**: Valid confirmation messages lacking an ID still set `CONFIRMED_SUBMITTED` with `extracted_identifier = None` and `identifier_absent = True`, never fabricating IDs.
- **Redaction & Evidence Hashing**: Masks SSNs and emails in `redacted_text_preview` and computes SHA-256 `evidence_hash` alongside optional confirmation screenshots.
