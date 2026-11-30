# Applicant Information Mapping & Anti-Hallucination Engine

## 1. Core Mapping Architecture (`ApplicantFieldMapper` & `AIFormOutputValidator`)

Implemented in [applicant_fields.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/mapping/applicant_fields.py) and [ai_classifier.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/mapping/ai_classifier.py).

## 2. Authoritative Fact Sources (Zero Fabrication)

Mappings draw **strictly** from verified Stage 21/23/24/31 sources bound to the active `ApplicationIntentModel`:
- Verified Stage 21 Applicant Profile (with strict data minimization: a `"City"` input binds **only** `location.city`, never leaking street addresses).
- Stage 31 `ApplicationDossierModel` & Approved Document Manifest (`RESUME_UPLOAD`, `COVER_LETTER_UPLOAD`, portfolio links), emitting local SHA-256 artifact references (`MappingType.APPROVED_DOCUMENT_REFERENCE`) with `future_upload_prohibited_in_stage32 = True`.
- Stage 24/31 approved reusable screening answers.

## 3. Mapping Types & Confidence Levels

- `MappingType`: `DIRECT_APPLICANT_FACT`, `APPROVED_DOCUMENT_REFERENCE`, `CURATED_ANSWER_REFERENCE`, `DERIVED_OPTION_MATCH`, `MANUAL_INPUT_REQUIRED`, `SENSITIVE_ANSWER_REQUIRED`, `UNSUPPORTED`, `NOT_APPLICABLE`.
- `MappingConfidence`: `VERIFIED_EXACT`, `VALIDATED_EQUIVALENT` (e.g., matching `"Bachelor of Technology"` to ATS option `"Bachelor's Degree"` without fabrication), `DERIVED_REVIEW_REQUIRED`, `AMBIGUOUS`, `MISSING`, `CONFLICTING`, `SENSITIVE_REQUIRES_CONFIRMATION`.

## 4. Integrity Guards & Human Review

1. **Paid Experience Guard**: Never substitutes `academic_projects` for `paid professional employment`.
2. **Graduation Date Conflict Detector**: Flags conflicting degree completion dates across multiple education records (`ApplicationFormMappingConflictModel`).
3. **Missing Required Facts**: Unresolved required controls emit `ApplicationFormMissingInformationModel` and human review items.
4. **AI Output Contract Validation (`AIFormOutputValidator`)**: Validates any optional LLM classification response against `AIFormFieldClassificationContract`, rejecting unknown `field_id`s, ungrounded `suggested_mapping_key`s, or injected directives (`AIOutputValidationError`).
5. **Every Mapping**: Enforces `never_filled_verified = True` and persists immutable `ApplicationFormMappingVersionModel` history when reviewed (`review_mapping`).
