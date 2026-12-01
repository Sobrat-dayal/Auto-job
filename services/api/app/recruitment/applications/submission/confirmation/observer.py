"""Authoritative Confirmation Observation, Identifier Extraction & Evidence Capture (Stage 34)."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from typing import Any, Optional
from urllib.parse import urlparse

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationSubmissionAttemptModel,
    ApplicationSubmissionConfirmationEvidenceModel,
    ApplicationSubmissionConfirmationIdentifierModel,
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionResponseObservationModel,
)
from app.recruitment.applications.submission.contracts import (
    DispatchState,
    EvidenceVerificationState,
    SubmissionOutcomeClassification,
)

_CONFIRMATION_PHRASES = (
    "thank you for applying",
    "thanks for applying",
    "application received",
    "application has been received",
    "we have received your application",
    "your application has been submitted",
    "your application was submitted",
    "application submitted successfully",
    "successfully submitted your application",
    "application confirmation",
    "thank you for submitting your application",
)

_VALIDATION_ERROR_PHRASES = (
    "please fix the errors",
    "please correct the errors",
    "field is required",
    "this field is required",
    "missing required field",
    "validation failed",
    "invalid phone",
    "invalid email",
    "please fill out all required",
    "error submitting form",
)

_JOB_CLOSED_PHRASES = (
    "no longer accepting applications",
    "position has been filled",
    "job has expired",
    "job posting has closed",
    "requisition is closed",
    "this job is no longer available",
    "closed for applications",
)

_AUTH_PHRASES = (
    "please sign in to continue",
    "log in to submit",
    "two-factor authentication",
    "verify you are human",
    "complete the captcha",
)

_CONF_ID_PATTERNS = [
    (
        re.compile(
            r"(?:confirmation|tracking|reference|receipt)\s*(?:id|number|no\.?|code|#)\s*[:=#-]?\s*([A-Z0-9][A-Z0-9\-_]{3,35})",
            re.IGNORECASE,
        ),
        "confirmation_id",
    ),
    (
        re.compile(
            r"application\s*(?:id|number|no\.?|ref(?:erence)?|#)\s*[:=#-]?\s*([A-Z0-9][A-Z0-9\-_]{3,35})",
            re.IGNORECASE,
        ),
        "application_confirmation_id",
    ),
]

_JOB_ID_PATTERNS = [
    re.compile(
        r"(?:job|requisition|req|posting)\s*(?:id|number|no\.?|#)\s*[:=#-]?\s*([A-Z0-9][A-Z0-9\-_]{2,35})",
        re.IGNORECASE,
    ),
]

_GENERIC_LANDING_PATHS = {"", "/", "/careers", "/careers/", "/jobs", "/jobs/", "/home"}


def _redact_preview(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    cleaned = re.sub(r"\b\d{3}-\d{2}-\d{4}\b", "[REDACTED-SSN]", text)
    cleaned = re.sub(
        r"\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b",
        r"\1***@\2",
        cleaned,
    )
    return cleaned[:2500]


class ConfirmationObserver:
    """Classifies post-submission responses strictly without assuming success on redirects/200s."""

    def _collect_job_posting_identifiers(
        self,
        intent: ApplicationSubmissionIntentModel,
        page_text: str,
    ) -> set[str]:
        excluded: set[str] = {intent.canonical_job_id.upper()}
        for pat in _JOB_ID_PATTERNS:
            for match in pat.finditer(page_text or ""):
                excluded.add(match.group(1).strip().upper())
        # Also include last path segment of approved destination if it looks like a numeric/req token
        try:
            path_segs = [s for s in urlparse(intent.approved_destination_url).path.split("/") if s]
            for seg in path_segs:
                if re.fullmatch(r"[A-Za-z0-9\-_]{4,32}", seg) and any(ch.isdigit() for ch in seg):
                    excluded.add(seg.upper())
        except Exception:
            pass
        return excluded

    def _extract_confirmation_id(
        self,
        *,
        intent: ApplicationSubmissionIntentModel,
        page_text: str,
        api_body: Optional[dict[str, Any]],
    ) -> tuple[Optional[str], str, bool]:
        """Returns (identifier_value, kind, verified_not_job_posting_id)."""
        excluded = self._collect_job_posting_identifiers(intent, page_text)
        if api_body:
            for key in ("confirmation_id", "application_id", "submission_id", "reference_number"):
                raw = api_body.get(key)
                if raw is not None and str(raw).strip():
                    val = str(raw).strip()
                    if val.upper() not in excluded:
                        return val, key, True

        for pat, kind in _CONF_ID_PATTERNS:
            for m in pat.finditer(page_text or ""):
                cand = m.group(1).strip().strip(".,;:")
                if cand and cand.upper() not in excluded:
                    return cand, kind, True
        return None, "none", True

    async def observe_and_classify(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        attempt: ApplicationSubmissionAttemptModel,
        obs: dict[str, Any],
        is_user_reported: bool = False,
    ) -> dict[str, Any]:
        """Records observation row, classifies outcome, and captures evidence if confirmed."""
        observed_url = str(obs.get("observed_url") or intent.approved_destination_url)
        redirect_chain = list(obs.get("redirect_chain") or [])
        http_status = obs.get("http_status")
        page_title = obs.get("page_title")
        page_text = str(obs.get("page_text") or "")
        api_body = obs.get("api_body") if isinstance(obs.get("api_body"), dict) else None
        screenshot_path = obs.get("screenshot_path")
        lowered = page_text.lower()

        dispatch_state = obs.get("dispatch_state", DispatchState.NOT_DISPATCHED)
        if hasattr(dispatch_state, "value"):
            dispatch_state = dispatch_state.value

        api_confirmed = False
        api_rejected = False
        api_msg = ""
        if api_body:
            api_status = str(api_body.get("status") or "").lower()
            if api_body.get("submitted") is True or api_status in ("submitted", "received", "confirmed"):
                api_confirmed = True
            elif api_status in ("rejected", "validation_error", "error") or api_body.get("errors"):
                api_rejected = True
            api_msg = str(api_body.get("message") or api_body.get("detail") or "")

        confirmation_phrase_hit = any(p in lowered for p in _CONFIRMATION_PHRASES) or any(
            p in api_msg.lower() for p in _CONFIRMATION_PHRASES
        )
        confirmation_signal = api_confirmed or confirmation_phrase_hit
        validation_error = api_rejected or (
            any(p in lowered for p in _VALIDATION_ERROR_PHRASES) and not confirmation_signal
        ) or (http_status in (400, 422) and not confirmation_signal)
        job_closed = any(p in lowered for p in _JOB_CLOSED_PHRASES) or http_status == 410
        auth_challenge = bool(obs.get("auth_wall_state") in ("captcha_blocked", "mfa_required", "login_required")) or (
            any(p in lowered for p in _AUTH_PHRASES) and not confirmation_signal
        )
        access_rejected = bool(obs.get("auth_wall_state") == "blocked_or_403") or (http_status in (401, 403))
        rate_limited = http_status == 429

        unexpected_origin = obs.get("unexpected_redirect_origin")
        try:
            obs_path = urlparse(observed_url).path.lower()
        except Exception:
            obs_path = ""
        is_generic_landing = (
            obs_path in _GENERIC_LANDING_PATHS
            or "browse open positions" in lowered
            or "search all jobs" in lowered
        )
        unconfirmed_redirect = bool(
            unexpected_origin
            or (
                dispatch_state == DispatchState.RESPONSE_RECEIVED.value
                and not confirmation_signal
                and not validation_error
                and not auth_challenge
                and not access_rejected
                and not job_closed
                and (is_generic_landing or len(redirect_chain) > 1 or http_status == 200)
            )
        )

        # Strict classification decision tree
        classification: SubmissionOutcomeClassification
        reason: str
        requires_reconciliation = False
        job_closed_mid_flow = False

        if obs.get("timed_out_before_dispatch"):
            classification = SubmissionOutcomeClassification.DEFINITIVELY_NOT_SUBMITTED
            reason = "Timed out before final submission request left client; no external submission occurred."
        elif obs.get("no_submit_control"):
            classification = SubmissionOutcomeClassification.DEFINITIVELY_NOT_SUBMITTED
            reason = "Final Submit control could not be uniquely verified prior to dispatch; no click occurred."
        elif obs.get("crashed_after_click"):
            classification = SubmissionOutcomeClassification.OUTCOME_UNKNOWN
            reason = "Worker or browser crashed immediately after final submit click; server receipt is unknown."
            requires_reconciliation = True
        elif obs.get("timed_out_after_dispatch"):
            classification = SubmissionOutcomeClassification.OUTCOME_UNKNOWN
            reason = "Request dispatched to portal and timed out awaiting confirmation; outcome is unknown."
            requires_reconciliation = True
        elif unexpected_origin:
            classification = SubmissionOutcomeClassification.OUTCOME_UNKNOWN
            reason = (
                f"Portal redirected to unapproved destination origin '{unexpected_origin}'; "
                "halted for safety and marked for reconciliation/review."
            )
            requires_reconciliation = True
        elif auth_challenge and dispatch_state == DispatchState.NOT_DISPATCHED.value:
            classification = SubmissionOutcomeClassification.AUTHENTICATION_REQUIRED
            reason = f"Portal presented an interactive gate ({obs.get('auth_wall_state') or 'auth/captcha'}) before submission."
        elif auth_challenge:
            classification = SubmissionOutcomeClassification.OUTCOME_UNKNOWN
            reason = "Authentication/CAPTCHA challenge appeared after submit dispatch; requires reconciliation and user login."
            requires_reconciliation = True
        elif access_rejected and dispatch_state == DispatchState.NOT_DISPATCHED.value:
            classification = SubmissionOutcomeClassification.ACCESS_REJECTED
            reason = "Employer portal denied access (401/403) before submission."
        elif access_rejected:
            classification = SubmissionOutcomeClassification.OUTCOME_UNKNOWN
            reason = "Access rejected/403 observed after submit click; outcome uncertain pending reconciliation."
            requires_reconciliation = True
        elif job_closed and not confirmation_signal:
            classification = SubmissionOutcomeClassification.DEFINITIVELY_NOT_SUBMITTED
            reason = "Employer job closed or became unavailable before confirmation."
            job_closed_mid_flow = True
        elif validation_error:
            classification = SubmissionOutcomeClassification.VALIDATION_REJECTED_BEFORE_SUBMISSION
            reason = "Portal rejected form with validation errors before submission was accepted."
        elif confirmation_signal:
            classification = SubmissionOutcomeClassification.CONFIRMED_SUBMITTED
            reason = "Employer portal returned explicit authoritative confirmation of application receipt."
        else:
            # Generic 200 or redirect with no positive confirmation or validation rejection
            classification = SubmissionOutcomeClassification.OUTCOME_UNKNOWN
            reason = (
                "Portal returned generic response or redirect without recognizable confirmation evidence or clear rejection; "
                "cannot mark ConfirmedSubmitted without verification."
            )
            requires_reconciliation = True

        redacted_preview = _redact_preview(page_text)
        obs_row = ApplicationSubmissionResponseObservationModel(
            attempt_id=attempt.id,
            observed_url=observed_url[:1024],
            redirect_chain_json=redirect_chain,
            http_status=http_status,
            page_title=(page_title[:256] if page_title else None),
            confirmation_signal_detected=confirmation_signal,
            validation_error_detected=validation_error,
            auth_challenge_detected=auth_challenge,
            access_rejected_detected=access_rejected,
            unconfirmed_redirect_detected=unconfirmed_redirect,
            rate_limit_detected=rate_limited,
            redacted_text_preview=redacted_preview,
            raw_metadata_json={
                "dispatch_state": dispatch_state,
                "unexpected_origin": unexpected_origin,
                "prompt_injections": obs.get("prompt_injections") or [],
            },
        )
        session.add(obs_row)
        await session.flush()

        evidence_row: Optional[ApplicationSubmissionConfirmationEvidenceModel] = None
        if classification == SubmissionOutcomeClassification.CONFIRMED_SUBMITTED:
            conf_id, id_kind, not_job_id = self._extract_confirmation_id(
                intent=intent,
                page_text=page_text,
                api_body=api_body,
            )
            auth_message = api_msg or (redacted_preview[:600] if redacted_preview else "Authoritative confirmation observed.")
            hash_input = f"{attempt.id}|{observed_url}|{auth_message}|{conf_id or 'IDENT_ABSENT'}".encode("utf-8")
            ev_hash = hashlib.sha256(hash_input).hexdigest()
            ver_state = (
                EvidenceVerificationState.USER_REPORTED.value
                if is_user_reported
                else EvidenceVerificationState.EXTERNALLY_VERIFIED.value
            )
            evidence_row = ApplicationSubmissionConfirmationEvidenceModel(
                attempt_id=attempt.id,
                submission_intent_id=intent.id,
                employer_name=intent.employer_name or "Employer",
                canonical_job_id=intent.canonical_job_id,
                portal_id=intent.portal_id,
                observed_url=observed_url[:1024],
                evidence_type=(
                    "user_reported"
                    if is_user_reported
                    else ("api_response" if api_body else "confirmation_page")
                ),
                authoritative_message=auth_message,
                extracted_identifier=conf_id,
                identifier_absent=(conf_id is None),
                screenshot_path=screenshot_path,
                evidence_hash=ev_hash,
                metadata_json={
                    "http_status": http_status,
                    "page_title": page_title,
                    "redacted": True,
                },
                verification_state=ver_state,
                observed_at=datetime.now(UTC),
            )
            session.add(evidence_row)
            await session.flush()

            if conf_id:
                session.add(
                    ApplicationSubmissionConfirmationIdentifierModel(
                        evidence_id=evidence_row.id,
                        attempt_id=attempt.id,
                        identifier_value=conf_id,
                        identifier_kind=id_kind,
                        source_label="portal_response",
                        verified_not_job_posting_id=not_job_id,
                    )
                )
                await session.flush()

        return {
            "observation": obs_row,
            "evidence": evidence_row,
            "classification": classification,
            "reason": reason,
            "requires_reconciliation": requires_reconciliation,
            "job_closed_mid_flow": job_closed_mid_flow,
            "unexpected_origin": unexpected_origin,
        }


confirmation_observer = ConfirmationObserver()
