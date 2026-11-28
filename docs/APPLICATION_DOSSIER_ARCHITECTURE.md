# Application Dossier Architecture (Stage 31)

## 1. Overview

An **Application Dossier** is an immutable, versioned local preparation package assembled for a specific canonical job vacancy. It bundles:
- Applicant Snapshot Reference (with minimum data principle).
- Canonical Job Reference & Verified Destination.
- Document Manifest (Resumes, Cover Letters, Portfolios).
- Answer Manifest (Factual Screening Questions & Sensitive Decisions).
- Requirements Manifest (Mandatory & Preferred Criteria).

```mermaid
classDiagram
    class ApplicationDossierModel {
        +string id
        +string intent_id
        +int version_number
        +string status
        +dict applicant_snapshot_ref
        +dict canonical_job_ref
        +string destination_url
        +bool is_destination_verified
        +string selected_resume_id
        +string selected_cover_letter_id
    }
    class ApplicationDocumentManifestModel {
        +int total_documents
        +bool is_complete
        +bool has_missing_mandatory
    }
    class ApplicationAnswerManifestModel {
        +int total_answers
        +bool has_unresolved_sensitive
        +bool has_missing_facts
    }
    class ApplicationDossierRequirementModel {
        +string requirement_type
        +string title
        +bool is_mandatory
        +string fulfillment_status
    }
    ApplicationDossierModel --> ApplicationDocumentManifestModel : document_manifest
    ApplicationDossierModel --> ApplicationAnswerManifestModel : answer_manifest
    ApplicationDossierModel --> ApplicationDossierRequirementModel : requirements
```

## 2. Minimum Data Principle

In accordance with AUTONOM security guidelines, dossiers do NOT duplicate full private profile snapshots or credentials into the dossier table. Dossiers store references, cryptographic hashes, and scoped extracts sufficient to evaluate readiness and plan workflow steps.

## 3. Versioning & Stale Plan Detection

If underlying inputs change (such as an updated resume in Stage 23, an amended cover letter in Stage 24, or a changed job status in Stage 30):
1. The active dossier status is transitioned to `stale`.
2. A new dossier version record is persisted in `application_dossier_versions`.
3. Dependent workflow plans are invalidated and marked `stale`.
