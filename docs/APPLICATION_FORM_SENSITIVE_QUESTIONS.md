# Sensitive Application Questions, Legal Attestations & Autofill Blocks

## 1. Sensitive Question Guard (`SensitiveQuestionGuard`)

Implemented in [sensitive.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/questions/sensitive.py) and persisted in `ApplicationFormSensitiveQuestionModel`. Enforces Stage 24/25/31 privacy boundaries directly at form understanding time.

## 2. Protected Sensitivity Categories (`SensitiveQuestionCategory`)

- `WORK_AUTHORIZATION` (immigration/eligibility declarations)
- `VISA_SPONSORSHIP`
- `DISABILITY_DISCLOSURE` (voluntary EEO disability self-identification)
- `VETERAN_STATUS` (protected veteran self-identification)
- `EEO_DEMOGRAPHIC` (race, ethnicity, gender voluntary disclosures)
- `CRIMINAL_HISTORY` / `BACKGROUND_CHECK`
- `COMPENSATION_SALARY` (salary history / expectations)
- `GOVERNMENT_ID_SSN` (national ID, passport, tax ID)
- `LEGAL_ATTESTATION` (`"I certify..."`, `"under penalty of perjury"`, signature acknowledgements)
- `CONSENT_ACKNOWLEDGEMENT` (privacy policy, terms of service, marketing/SMS consent)

## 3. Mandatory Safeguards

Every field matched by `SensitiveQuestionGuard` enforces:
- `auto_fill_blocked = True` (Stage 32 NEVER auto-fills; Stage 33 must respect explicit user confirmation / approval gates).
- `requires_explicit_user_confirmation = True`.
- `mapping_type = MappingType.SENSITIVE_ANSWER_REQUIRED` with `MappingConfidence.SENSITIVE_REQUIRES_CONFIRMATION`.
- Legal attestations, EEO disclosures, and consent checkboxes enqueue human `ApplicationFormReviewRequestModel` items cleanly and exclude sensitive payload previews from unredacted logs.
