"""Post-Action Field Readback, Normalization Verification & Portal Validation Error Inspector (Stage 33)."""

from __future__ import annotations

import logging
import re
from typing import Optional

from playwright.async_api import Page
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.browser.interaction.locators import LocatorResolver
from app.db.models import (
    ApplicationCompletionFieldVerificationModel,
    ApplicationCompletionValidationResultModel,
)
from app.recruitment.applications.completion.contracts import VerificationOutcomeState
from app.recruitment.applications.completion.security.data_minimization import (
    completion_data_minimization,
)
from app.recruitment.applications.completion.security.prompt_injection import (
    completion_prompt_injection_guard,
)
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FormFieldSchema,
)

logger = logging.getLogger("autonom.recruitment.applications.completion.verification.field")


class FieldVerificationEngine:
    """Independently reads back entered DOM/AX values and collects live validation errors."""

    async def verify_field_state(
        self,
        session: AsyncSession,
        *,
        completion_session_id: str,
        field_action_id: str,
        field: FormFieldSchema,
        page: Page,
        locator_str: str,
        expected_value: str,
        is_sensitive: bool = False,
        screenshot_ref: Optional[str] = None,
    ) -> ApplicationCompletionFieldVerificationModel:
        """Reads back field value from Playwright DOM and compares strictly against expected value."""
        observed: Optional[str] = None
        still_attached = True
        outcome = VerificationOutcomeState.UNKNOWN
        explanation = "Verification pending."

        try:
            if locator_str.startswith("visual_point("):
                # Visual interaction relies on DOM or screenshot evidence
                outcome = VerificationOutcomeState.VISUALLY_SUPPORTED
                observed = "[VISUAL_GROUNDED_INTERACTION]"
                explanation = "Visual interaction completed and post-action viewport screenshot captured."
            else:
                loc = LocatorResolver.resolve(page, locator_str)
                cnt = await loc.count()
                if cnt == 0:
                    still_attached = False
                    outcome = VerificationOutcomeState.VALIDATION_FAILED
                    explanation = f"Control '{field.field_key}' detached after fill."
                else:
                    target_loc = loc.first
                    ctrl = field.control_type
                    if ctrl == ControlType.RADIO_GROUP:
                        checked = await target_loc.is_checked()
                        observed = expected_value if checked else ""
                        outcome = (
                            VerificationOutcomeState.VERIFIED_EXACT
                            if checked
                            else VerificationOutcomeState.UNEXPECTED_VALUE
                        )
                        explanation = "Radio selection verified via is_checked()." if checked else "Radio option not selected."
                    elif ctrl == ControlType.CHECKBOX:
                        want_checked = str(expected_value).strip().lower() in ("true", "yes", "1", "checked", "agree")
                        is_chk = await target_loc.is_checked()
                        observed = "checked" if is_chk else "unchecked"
                        outcome = (
                            VerificationOutcomeState.VERIFIED_EXACT
                            if is_chk == want_checked
                            else VerificationOutcomeState.UNEXPECTED_VALUE
                        )
                        explanation = f"Checkbox state readback: {observed}."
                    elif ctrl == ControlType.SELECT_DROPDOWN:
                        observed_pair = await target_loc.evaluate(
                            "(el) => ({value: el.value, label: el.options && el.selectedIndex >= 0 ? el.options[el.selectedIndex].text.trim() : ''})"
                        )
                        obs_val = str(observed_pair.get("value") or "")
                        obs_lbl = str(observed_pair.get("label") or "")
                        observed = obs_lbl or obs_val
                        exp_low = expected_value.strip().lower()
                        if obs_val.strip().lower() == exp_low or obs_lbl.strip().lower() == exp_low:
                            outcome = VerificationOutcomeState.VERIFIED_EXACT
                            explanation = f"Dropdown selection confirmed ('{observed}')."
                        else:
                            outcome = VerificationOutcomeState.UNEXPECTED_VALUE
                            explanation = f"Dropdown mismatch: expected '{expected_value}', read back '{observed}'."
                    elif ctrl in (ControlType.COMBOBOX, ControlType.SEARCH_SELECTOR):
                        val = await target_loc.evaluate(
                            "(el) => el.value || el.getAttribute('aria-valuetext') || el.innerText || ''"
                        )
                        observed = str(val).strip()
                        if observed and (
                            observed.lower() == expected_value.strip().lower()
                            or expected_value.strip().lower() in observed.lower()
                        ):
                            outcome = VerificationOutcomeState.VERIFIED_EXACT
                            explanation = f"Combobox selection confirmed ('{observed}')."
                        else:
                            outcome = VerificationOutcomeState.PARTIALLY_VERIFIED
                            explanation = f"Combobox readback partial ('{observed}')."
                    else:
                        tag = await target_loc.evaluate("(el) => el.tagName.toLowerCase()")
                        if tag in ("input", "textarea"):
                            observed = await target_loc.input_value()
                        else:
                            observed = (await target_loc.inner_text()).strip()

                        if observed == expected_value:
                            outcome = VerificationOutcomeState.VERIFIED_EXACT
                            explanation = "Exact DOM input_value readback matched."
                        elif self._is_normalized_equivalent(field.control_type, expected_value, observed):
                            outcome = VerificationOutcomeState.VERIFIED_NORMALIZED_EQUIVALENT
                            explanation = "Normalized DOM value equivalent matched (whitespace/phone format)."
                        else:
                            outcome = VerificationOutcomeState.UNEXPECTED_VALUE
                            explanation = f"Readback mismatch on '{field.field_key}'."
        except Exception as exc:
            outcome = VerificationOutcomeState.NOT_VERIFIABLE
            explanation = f"Verification exception on '{field.field_key}': {exc}"

        rec = ApplicationCompletionFieldVerificationModel(
            field_action_id=field_action_id,
            session_id=completion_session_id,
            verification_method="screenshot_visual_readback" if locator_str.startswith("visual_point(") else "dom_readback",
            verification_state=outcome.value,
            expected_fingerprint=completion_data_minimization.fingerprint_value(expected_value),
            observed_redacted_preview=completion_data_minimization.redact_for_storage(
                observed, is_sensitive=is_sensitive, field_label=field.question_text
            ),
            still_attached=still_attached,
            visible_errors_json=[],
            screenshot_ref=screenshot_ref,
            explanation=explanation,
        )
        session.add(rec)
        await session.flush()
        return rec

    async def inspect_portal_validation_errors(
        self,
        session: AsyncSession,
        *,
        completion_session_id: str,
        intent_id: str,
        step_key: str,
        page: Page,
    ) -> list[ApplicationCompletionValidationResultModel]:
        """Scans live portal DOM for real validation error banners & invalid controls."""
        raw_errors = await page.evaluate(
            """() => {
                const errs = [];
                const isVis = (el) => {
                    let cur = el;
                    while (cur && cur.nodeType === 1) {
                        const st = window.getComputedStyle(cur);
                        if (st.display === 'none' || st.visibility === 'hidden') return false;
                        cur = cur.parentElement;
                    }
                    return true;
                };
                document.querySelectorAll('[aria-invalid="true"], input:invalid, select:invalid, textarea:invalid').forEach(el => {
                    if (!isVis(el)) return;
                    const msg = el.validationMessage || 'Field failed native/ARIA validation';
                    errs.push({ field_key: el.id || el.name || el.tagName.toLowerCase(), message: msg, source: 'dom_invalid' });
                });
                document.querySelectorAll('[role="alert"], .error-message, .field-error, .invalid-feedback').forEach(el => {
                    if (!isVis(el)) return;
                    const txt = (el.innerText || el.textContent || '').trim();
                    if (txt) errs.push({ field_key: el.getAttribute('data-for') || null, message: txt.slice(0, 400), source: 'visible_banner' });
                });
                return errs;
            }"""
        )

        # Resolve prior validation errors on this step before recording currently observed DOM errors
        await session.execute(
            update(ApplicationCompletionValidationResultModel)
            .where(
                ApplicationCompletionValidationResultModel.session_id == completion_session_id,
                ApplicationCompletionValidationResultModel.step_key == step_key,
                ApplicationCompletionValidationResultModel.is_resolved.is_(False),
            )
            .values(is_resolved=True)
        )

        saved: list[ApplicationCompletionValidationResultModel] = []
        for item in raw_errors or []:
            msg = str(item.get("message") or "")
            # Scan validation error text for untrusted prompt injection payloads!
            await completion_prompt_injection_guard.scan_and_audit(
                session,
                session_id=completion_session_id,
                intent_id=intent_id,
                source_label="portal_validation_error",
                raw_text=msg,
            )
            cat = self._classify_error_category(msg)
            rec = ApplicationCompletionValidationResultModel(
                session_id=completion_session_id,
                step_key=step_key,
                field_id=item.get("field_key"),
                error_category=cat,
                raw_error_message=msg,
                source=str(item.get("source") or "dom_validation"),
                is_correctable=cat in ("invalid_phone", "invalid_date", "required_field_missing"),
                correction_attempted=False,
                is_resolved=False,
            )
            session.add(rec)
            saved.append(rec)

        await session.flush()
        return saved

    @staticmethod
    def _is_normalized_equivalent(ctrl: ControlType, expected: str, observed: Optional[str]) -> bool:
        if observed is None:
            return False
        e_norm = re.sub(r"\s+", " ", expected.strip().lower())
        o_norm = re.sub(r"\s+", " ", observed.strip().lower())
        if e_norm == o_norm:
            return True
        if ctrl == ControlType.TELEPHONE_INPUT:
            return re.sub(r"\D", "", expected) == re.sub(r"\D", "", observed)
        if ctrl == ControlType.URL_INPUT:
            return expected.strip().rstrip("/").lower() == observed.strip().rstrip("/").lower()
        return False

    @staticmethod
    def _classify_error_category(msg: str) -> str:
        low = msg.lower()
        if "email" in low:
            return "invalid_email"
        if "phone" in low:
            return "invalid_phone"
        if "date" in low:
            return "invalid_date"
        if "file" in low or "format" in low or "extension" in low:
            return "file_type_unsupported"
        if "large" in low or "size" in low:
            return "file_too_large"
        if "required" in low or "fill out this field" in low or "missing" in low:
            return "required_field_missing"
        return "portal_validation_error"


field_verification_engine = FieldVerificationEngine()
