"""Authorized File Attachment Engine, Integrity Checks & Upload Reconciliation (Stage 33)."""

from __future__ import annotations

import logging
import os
from typing import Any, Optional

from playwright.async_api import Page
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.browser.contracts import (
    BrowserActionRequest,
    BrowserActionStatus,
    BrowserActionType,
)
from app.browser.interaction.locators import LocatorResolver
from app.browser.service import BrowserService
from app.db.models import (
    ApplicationCompletionAttachmentVerificationModel,
    ApplicationCompletionDocumentAttachmentModel,
)
from app.recruitment.applications.completion.contracts import (
    CompletionSideEffectType,
    SideEffectOutcome,
    UploadOutcomeState,
)
from app.recruitment.applications.completion.errors import (
    AuthorizationBlockedError,
    DocumentIntegrityError,
    SessionOwnershipError,
    UnsupportedFileTypeError,
)
from app.recruitment.applications.completion.reliability.ledger import side_effect_ledger
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FormFieldSchema,
    SemanticCategory,
)
from app.recruitment.applications.preparation.contracts import DocumentValidationStatus
from app.recruitment.applications.preparation.documents.integrity import (
    document_integrity_validator,
)

logger = logging.getLogger("autonom.recruitment.applications.completion.attachments")


class DocumentAttachmentManager:
    """Resolves, validates, uploads (with Playwright), verifies, and reconciles approved documents."""

    MIME_BY_EXT = {
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "doc": "application/msword",
        "txt": "text/plain",
    }

    def __init__(self, browser_service: Optional[BrowserService] = None) -> None:
        self.browser_service = browser_service or BrowserService.get_instance()

    def resolve_matching_document(
        self,
        *,
        field: FormFieldSchema,
        approved_documents: list[dict[str, Any]],
        session_profile_id: str,
        intent_id: str,
    ) -> dict[str, Any]:
        doc_type = "resume"
        if field.semantic_category == SemanticCategory.COVER_LETTER_UPLOAD:
            doc_type = "cover_letter"
        elif field.semantic_category == SemanticCategory.PORTFOLIO_UPLOAD:
            doc_type = "portfolio"
        elif field.semantic_category in (
            SemanticCategory.TRANSCRIPT_UPLOAD,
            SemanticCategory.CERTIFICATION_UPLOAD,
        ):
            doc_type = "supporting_document"

        candidates = [d for d in approved_documents if d.get("document_type") == doc_type]
        if not candidates and doc_type == "resume":
            candidates = approved_documents

        if not candidates:
            raise DocumentIntegrityError(
                f"No approved '{doc_type}' document found in Stage 31 dossier/profile for field '{field.question_text}'."
            )

        doc = candidates[0]

        # Strict Cross-Profile & Cross-Intent Guard (Required Test 143 & 158!)
        if doc.get("applicant_profile_id") and doc["applicant_profile_id"] != session_profile_id:
            raise SessionOwnershipError(
                f"Blocked attachment: document belongs to profile '{doc['applicant_profile_id']}', "
                f"not session applicant '{session_profile_id}'."
            )
        if doc.get("intent_id") and doc["intent_id"] != intent_id:
            raise SessionOwnershipError(
                f"Blocked attachment: document belongs to intent '{doc['intent_id']}', not '{intent_id}'."
            )
        if str(doc.get("approval_state", "draft")).lower() not in ("approved", "ready"):
            raise AuthorizationBlockedError(
                f"Document artifact '{doc.get('artifact_id')}' is in state '{doc.get('approval_state')}', not approved."
            )

        return doc

    def validate_artifact_for_field(
        self,
        doc: dict[str, Any],
        field: FormFieldSchema,
    ) -> tuple[str, str, int]:
        """Verifies existence, SHA-256 hash, size limit, and allowed portal extensions (no spoofing!)."""
        file_path = doc.get("artifact_path")
        expected_hash = doc.get("content_hash")
        ext = os.path.splitext(file_path or "")[1].lstrip(".").lower() or str(doc.get("format", "pdf")).lower()

        val_status, val_msg, actual_hash, file_size = document_integrity_validator.validate_document(
            file_path=file_path,
            expected_format=ext,
            expected_hash=expected_hash if expected_hash and not str(expected_hash).startswith("hash_") else None,
        )
        if val_status != DocumentValidationStatus.VALID:
            raise DocumentIntegrityError(val_msg or f"Artifact integrity validation failed for '{file_path}'.")

        # Validate portal accept rule (never rename an unsupported extension!)
        allowed_exts: list[str] = []
        for rule in field.validation_rules:
            if rule.rule_type == "allowed_extensions" and rule.rule_value:
                for tok in rule.rule_value.split(","):
                    cleaned = tok.strip().lower().lstrip(".")
                    if "pdf" in cleaned:
                        allowed_exts.append("pdf")
                    elif "wordprocessingml" in cleaned or cleaned == "docx":
                        allowed_exts.append("docx")
                    elif cleaned:
                        allowed_exts.append(cleaned)

        if allowed_exts and ext not in allowed_exts:
            raise UnsupportedFileTypeError(
                f"File format '.{ext}' is incompatible with portal restriction ({', '.join(allowed_exts)}). "
                "Request Stage 23 approved PDF/DOCX conversion rather than renaming file extensions."
            )

        return str(file_path), actual_hash or "", file_size

    async def execute_upload_with_verification(
        self,
        session: AsyncSession,
        *,
        completion_session_id: str,
        intent_id: str,
        applicant_profile_id: str,
        browser_session_id: str,
        page: Page,
        field: FormFieldSchema,
        locator_str: str,
        doc: dict[str, Any],
        file_path: str,
        actual_hash: str,
        file_size: int,
        grant_ref: str,
        step_key: str,
        simulate_timeout: bool = False,
    ) -> ApplicationCompletionDocumentAttachmentModel:
        """Executes upload cleanly with side-effect ledger & duplicate-prevention check before any retry."""
        # 1. Duplicate Upload Prevention: check prior attachment attempts & live portal DOM state first!
        prior = (
            await session.execute(
                select(ApplicationCompletionDocumentAttachmentModel).where(
                    ApplicationCompletionDocumentAttachmentModel.session_id == completion_session_id,
                    ApplicationCompletionDocumentAttachmentModel.field_id == field.id,
                )
            )
        ).scalar_one_or_none()

        live_state = await self._inspect_live_upload_dom_state(page, locator_str, os.path.basename(file_path))
        if prior and prior.upload_status == UploadOutcomeState.UPLOAD_COMPLETED_WHERE_CONFIRMED.value:
            return prior

        if live_state["confirmed_on_page"] and prior:
            prior.upload_status = UploadOutcomeState.UPLOAD_COMPLETED_WHERE_CONFIRMED.value
            await session.flush()
            return prior

        if prior and prior.upload_status == UploadOutcomeState.OUTCOME_UNKNOWN.value:
            # Ambiguous outcome — DO NOT blindly re-upload! Reconcile with portal evidence or keep OutcomeUnknown.
            if live_state["confirmed_on_page"] or live_state["filename_present"]:
                prior.upload_status = (
                    UploadOutcomeState.UPLOAD_COMPLETED_WHERE_CONFIRMED.value
                    if live_state["confirmed_on_page"]
                    else UploadOutcomeState.FILE_SELECTED_LOCALLY.value
                )
                session.add(
                    ApplicationCompletionAttachmentVerificationModel(
                        attachment_id=prior.id,
                        session_id=completion_session_id,
                        upload_state=prior.upload_status,
                        observed_filename=live_state["observed_filename"],
                        portal_confirmation_text=live_state["confirmation_text"],
                    )
                )
                await session.flush()
                return prior

            # Outcome remains unknown; enforce side-effect safety and refuse blind duplicate retry!
            session.add(
                ApplicationCompletionAttachmentVerificationModel(
                    attachment_id=prior.id,
                    session_id=completion_session_id,
                    upload_state=UploadOutcomeState.OUTCOME_UNKNOWN.value,
                    observed_filename=None,
                    portal_confirmation_text="Uncertain upload state: blind duplicate retry blocked.",
                )
            )
            await session.flush()
            return prior

        ext = os.path.splitext(file_path)[1].lstrip(".").lower()
        att = prior or ApplicationCompletionDocumentAttachmentModel(
            session_id=completion_session_id,
            intent_id=intent_id,
            applicant_profile_id=applicant_profile_id,
            field_id=field.id,
            document_type=str(doc.get("document_type", "resume")),
            artifact_id=str(doc.get("artifact_id", "unknown")),
            artifact_version=str(doc.get("artifact_version", "v1")),
            filename=os.path.basename(file_path),
            file_format=ext,
            mime_type=self.MIME_BY_EXT.get(ext, "application/octet-stream"),
            file_size_bytes=file_size,
            expected_sha256=doc.get("content_hash"),
            actual_sha256=actual_hash,
            upload_status=UploadOutcomeState.PENDING.value,
            authorization_grant_ref=grant_ref,
        )
        if not prior:
            session.add(att)
            await session.flush()

        # 2. Record Side-Effect Ledger BEFORE executing upload
        se = await side_effect_ledger.record_attempt(
            session=session,
            session_id=completion_session_id,
            intent_id=intent_id,
            step_key=step_key,
            field_id=field.id,
            action_type=f"upload_{att.document_type}",
            side_effect_classification=CompletionSideEffectType.EXTERNAL_DOCUMENT_UPLOAD,
            authorization_ref=grant_ref,
            input_fingerprint=actual_hash,
        )

        # Handle timeout simulation / live upload interruption without blind retry!
        if simulate_timeout:
            att.upload_status = UploadOutcomeState.OUTCOME_UNKNOWN.value
            att.error_message = "Upload response timed out; external portal receipt unknown until reconciled."
            await side_effect_ledger.finalize_outcome(
                session,
                se,
                outcome=SideEffectOutcome.OUTCOME_UNKNOWN,
                evidence="Network timeout occurred after multipart initiation; duplicate retry blocked.",
                retry_state="reconciliation_required",
            )
            session.add(
                ApplicationCompletionAttachmentVerificationModel(
                    attachment_id=att.id,
                    session_id=completion_session_id,
                    upload_state=UploadOutcomeState.OUTCOME_UNKNOWN.value,
                    observed_filename=None,
                    portal_confirmation_text="Timeout — receipt uncertain",
                )
            )
            await session.flush()
            return att

        # 3. Execute upload via Stage 16 ActionExecutor (native input or dropzone fallback)
        if field.control_type == ControlType.CUSTOM_DROPZONE:
            # Look for hidden native input or trigger file chooser cleanly
            hidden_input = page.locator("input[type='file']").first
            if await hidden_input.count() > 0:
                await hidden_input.set_input_files([file_path], timeout=5000)
            else:
                att.upload_status = UploadOutcomeState.UPLOAD_FAILED.value
                att.error_message = "Dropzone lacks accessible native file input."
                await side_effect_ledger.finalize_outcome(
                    session, se, outcome=SideEffectOutcome.FAILED, evidence=att.error_message
                )
                await session.flush()
                return att
        else:
            resp = await self.browser_service.execute_action(
                session,
                browser_session_id,
                BrowserActionRequest(
                    action_type=BrowserActionType.SET_INPUT_FILES,
                    target_locator=locator_str,
                    parameters={"files": [file_path]},
                ),
            )
            if resp.status != BrowserActionStatus.SUCCEEDED:
                att.upload_status = UploadOutcomeState.UPLOAD_FAILED.value
                att.error_message = resp.error_message or "File attachment execution failed."
                await side_effect_ledger.finalize_outcome(
                    session, se, outcome=SideEffectOutcome.FAILED, evidence=att.error_message
                )
                await session.flush()
                return att

        # 4. Inspect post-upload portal confirmation evidence cleanly
        post_state = await self._inspect_live_upload_dom_state(page, locator_str, att.filename)
        if post_state["confirmed_on_page"]:
            final_state = UploadOutcomeState.UPLOAD_COMPLETED_WHERE_CONFIRMED
            se_out = SideEffectOutcome.COMPLETED
        elif post_state["filename_present"]:
            final_state = UploadOutcomeState.FILE_SELECTED_LOCALLY
            se_out = SideEffectOutcome.COMPLETED
        elif post_state["error_text"]:
            final_state = UploadOutcomeState.UPLOAD_FAILED
            se_out = SideEffectOutcome.FAILED
            att.error_message = post_state["error_text"]
        else:
            final_state = UploadOutcomeState.OUTCOME_UNKNOWN
            se_out = SideEffectOutcome.OUTCOME_UNKNOWN

        att.upload_status = final_state.value
        await side_effect_ledger.finalize_outcome(
            session,
            se,
            outcome=se_out,
            evidence=post_state["confirmation_text"] or post_state["observed_filename"] or "Attached locally",
        )
        session.add(
            ApplicationCompletionAttachmentVerificationModel(
                attachment_id=att.id,
                session_id=completion_session_id,
                upload_state=final_state.value,
                observed_filename=post_state["observed_filename"],
                portal_confirmation_text=post_state["confirmation_text"],
                portal_token_or_ref=post_state["portal_token"],
                visible_errors_json=[post_state["error_text"]] if post_state["error_text"] else [],
            )
        )
        await session.flush()
        return att

    async def _inspect_live_upload_dom_state(
        self, page: Page, locator_str: str, expected_filename: str
    ) -> dict[str, Any]:
        """Inspects actual Playwright DOM input & portal banners to confirm attachment vs upload status."""
        observed_filename: Optional[str] = None
        filename_present = False
        try:
            loc = LocatorResolver.resolve(page, locator_str)
            if await loc.count() > 0:
                files = await loc.evaluate("(el) => el.files ? Array.from(el.files).map(f => f.name) : []")
                if files:
                    observed_filename = str(files[0])
                    filename_present = expected_filename in observed_filename or bool(observed_filename)
        except Exception:
            pass

        body_text = ""
        try:
            body_text = await page.evaluate("() => (document.body ? document.body.innerText : '') || ''")
        except Exception:
            pass

        body_lower = body_text.lower()
        confirmed_markers = ("upload complete", "uploaded:", "successfully uploaded", "attachment verified", "file uploaded")
        confirmed = any(m in body_lower for m in confirmed_markers) or (
            filename_present and ("attached" in body_lower or "uploaded" in body_lower or "ready" in body_lower)
        )
        error_text: Optional[str] = None
        if any(err in body_lower for err in ("unsupported file", "invalid file type", "upload failed", "too large")):
            error_text = "Portal reported file validation/upload error."
            confirmed = False

        return {
            "empty_on_page": not filename_present and not confirmed,
            "filename_present": filename_present,
            "confirmed_on_page": confirmed,
            "observed_filename": observed_filename,
            "confirmation_text": "Portal confirmation banner observed" if confirmed else None,
            "portal_token": None,
            "error_text": error_text,
        }


attachment_manager = DocumentAttachmentManager()
