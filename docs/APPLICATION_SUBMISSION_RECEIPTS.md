# AUTONOM — Stage 34 Submission Receipts & Evidence Provenance

Implemented in `services/api/app/recruitment/applications/submission/confirmation/receipt.py` (`ReceiptBuilder`).

## Verification Distinction
Every `ApplicationSubmissionReceiptModel` records:
- `verification_state`: Strictly separates `externally_verified` (direct portal confirmation page, official provider API response, or reconciled employer portal status) from `user_reported` (`is_user_reported = True` from manual takeover or manual reconciliation review).
- `document_versions_json`: Bound resume & cover letter versions, artifact IDs, and SHA-256 checksums.
- `confirmation_id` & `evidence_ref`: Real extracted confirmation reference or `None` when `IdentifierAbsent`.
- `stage35_handoff_json`: Structured `Stage35HandoffContract` (`contract_version = "34.1.0"`) linking upstream Stage 31–34 artifacts for future Stage 35 tracking.
