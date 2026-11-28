# Application Document Manifest & Selection Engine (Stage 31)

## 1. Document Selection Process

The `DocumentSelectionEngine` evaluates available artifacts from Stage 23 (Resumes), Stage 24 (Cover Letters), and Stage 22 (GitHub Technical Evidence):

```mermaid
flowchart TD
    Reqs[Job Requirements & Role Family] --> SelectResume[Select Approved Matching Resume]
    Reqs --> SelectCover[Select/Generate Scoped Cover Letter]
    Reqs --> SelectPort[Select Public GitHub & Project Links]
    SelectResume --> Hash[SHA-256 Integrity Verification]
    SelectCover --> Hash
    SelectPort --> Hash
    Hash --> Manifest[Build Document Manifest]
    Manifest --> UploadAuthCheck[Enforce future_upload_authorized = False]
```

## 2. Integrity Fingerprinting

Every file on disk undergoes cryptographic SHA-256 validation via `DocumentIntegrityValidator`:
- Detects missing files immediately (`DocumentValidationStatus.MISSING`).
- Detects 0-byte or corrupted files (`DocumentValidationStatus.CORRUPT`).
- Validates file size limits (`MAX_FILE_SIZE_BYTES = 25 MB`).
- Invariant: `future_upload_authorized` is strictly enforced to `False` across all items.
