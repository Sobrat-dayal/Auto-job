# Stage 33 — Approved Document Upload & Attachment Verification

## 1. Attachment Pipeline (`DocumentAttachmentManager`)

Implemented in `services/api/app/recruitment/applications/completion/attachments/manager.py`, backed by Stage 16 `BrowserActionType.SET_INPUT_FILES`.

## 2. Pre-Upload Verification Gates

1. **Authorization Isolation**: File uploads **never** accept generic `application.form.fill.*` grants. They strictly require `application.form.attach.resume`, `application.form.attach.cover_letter`, or `application.form.attach.supporting_document` (matching `application.form.attach.*` category grants).
2. **Cross-Profile & Cross-Intent Guard**: `resolve_matching_document` validates `doc["applicant_profile_id"] == session_profile_id` and `doc["intent_id"] == intent_id`, raising `SessionOwnershipError` and blocking cross-profile document leakage.
3. **SHA-256 Integrity & Non-Spoofing Extension Check**: Delegates to Stage 31 `document_integrity_validator.validate_document` for file existence, non-zero magic bytes, and SHA-256 verification. Checks portal `allowed_extensions` rules (e.g., `.pdf`) and raises `UnsupportedFileTypeError` for `.docx` without renaming extensions.

## 3. Post-Upload DOM Verification & Timeout Reconciliation

- `execute_upload_with_verification` logs an `EXTERNAL_DOCUMENT_UPLOAD` `ApplicationCompletionSideEffectModel` entry before invoking Playwright.
- Verifies `el.files` and portal confirmation badges (`FILE_SELECTED_LOCALLY` vs `UPLOAD_COMPLETED_WHERE_CONFIRMED`).
- On network/multipart timeout, marks the attachment and side-effect ledger `OUTCOME_UNKNOWN`. Subsequent crash/pause recovery inspects live portal state first and **blocks blind duplicate retries** if server state cannot be confirmed.
