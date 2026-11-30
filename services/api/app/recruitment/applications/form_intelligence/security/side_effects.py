"""Side-effect risk classification and no-fill / no-submit guardrails (Stage 32)."""

from __future__ import annotations

import re
from typing import Optional

from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    InspectionMode,
    SideEffectRisk,
)
from app.recruitment.applications.form_intelligence.errors import (
    SubmissionProhibitedError,
    UnsafeSideEffectBlockedError,
)


class SideEffectRiskClassifier:
    """Classifies browser controls and prevents mutating/submission interactions during Stage 32."""

    SUBMISSION_PATTERNS = re.compile(
        r"\b(submit\s+application|submit|apply\s+now|apply|send\s+application|complete\s+application|finish\s+application|confirm\s+submission)\b",
        re.I,
    )
    CONSENT_PATTERNS = re.compile(
        r"\b(i\s+certify|i\s+agree|i\s+consent|i\s+authorize|terms\s+and\s+conditions|privacy\s+policy|attest|under\s+penalty)\b",
        re.I,
    )
    NEXT_PATTERNS = re.compile(
        r"\b(next|continue|save\s*&\s*continue|save\s+and\s+continue|proceed|step\s+\d+)\b",
        re.I,
    )
    AUTOSAVE_PROVIDERS = {"workday", "icims", "taleo", "successfactors"}

    def classify_control_risk(
        self,
        tag: str,
        control_type: ControlType,
        label_text: str,
        button_type: Optional[str] = None,
        provider_id: Optional[str] = None,
        has_autosave_signal: bool = False,
        raw_attributes: Optional[dict[str, str]] = None,
    ) -> SideEffectRisk:
        text = (label_text or "").strip()
        attrs = raw_attributes or {}

        # Explicit submit controls
        if control_type == ControlType.SUBMISSION_CONTROL or button_type == "submit":
            if self.SUBMISSION_PATTERNS.search(text) or button_type == "submit":
                return SideEffectRisk.SUBMISSION_ACTION

        if tag in ("button", "a") or control_type == ControlType.NAVIGATION_BUTTON:
            if self.SUBMISSION_PATTERNS.search(text):
                return SideEffectRisk.SUBMISSION_ACTION
            if "save" in text.lower() or "autosave" in text.lower() or has_autosave_signal:
                return SideEffectRisk.POSSIBLE_AUTOSAVE
            if self.NEXT_PATTERNS.search(text):
                if (provider_id or "").lower() in self.AUTOSAVE_PROVIDERS:
                    return SideEffectRisk.POSSIBLE_AUTOSAVE
                return SideEffectRisk.UNKNOWN_RISK
            if any(w in text.lower() for w in ("previous", "back")):
                return SideEffectRisk.NAVIGATION_ONLY_SUPPORTED

        # Consent checkboxes / legal attestations
        if control_type == ControlType.CHECKBOX and self.CONSENT_PATTERNS.search(text):
            return SideEffectRisk.CONSENT_ACTION

        # File upload / draft mutation signals
        if control_type in (ControlType.FILE_UPLOAD, ControlType.CUSTOM_DROPZONE):
            return SideEffectRisk.EXTERNAL_STATE_MUTATION

        # Autosave attributes on form/input controls
        if (
            has_autosave_signal
            or attrs.get("data-autosave") in ("true", "1")
            or attrs.get("onchange", "").lower().find("save") >= 0
            or attrs.get("onchange", "").lower().find("fetch") >= 0
        ):
            return SideEffectRisk.POSSIBLE_AUTOSAVE

        if control_type in (
            ControlType.TEXT_INPUT,
            ControlType.EMAIL_INPUT,
            ControlType.TELEPHONE_INPUT,
            ControlType.NUMBER_INPUT,
            ControlType.DATE_INPUT,
            ControlType.TEXTAREA,
            ControlType.SELECT_DROPDOWN,
            ControlType.COMBOBOX,
            ControlType.RADIO_GROUP,
            ControlType.CHECKBOX,
        ):
            return SideEffectRisk.PURE_OBSERVATION

        return SideEffectRisk.UNKNOWN_RISK

    def enforce_interaction_allowed(
        self,
        action_name: str,
        risk: SideEffectRisk,
        inspection_mode: InspectionMode,
        explore_fixtures_permitted: bool = False,
    ) -> None:
        """Strictly guards against unauthorized form modification, uploads, consent, or submission."""
        if risk == SideEffectRisk.SUBMISSION_ACTION:
            raise SubmissionProhibitedError(
                f"Stage 32 strictly prohibits submission interaction '{action_name}'."
            )
        if risk == SideEffectRisk.CONSENT_ACTION:
            raise UnsafeSideEffectBlockedError(
                f"Stage 32 strictly prohibits accepting consent or legal attestation '{action_name}'."
            )
        if risk == SideEffectRisk.EXTERNAL_STATE_MUTATION:
            raise UnsafeSideEffectBlockedError(
                f"Stage 32 prohibits mutating external state or uploading files ('{action_name}')."
            )

        if risk in (SideEffectRisk.POSSIBLE_AUTOSAVE, SideEffectRisk.UNKNOWN_RISK):
            if inspection_mode == InspectionMode.FIXTURE_TEST and explore_fixtures_permitted:
                return
            raise UnsafeSideEffectBlockedError(
                f"Control '{action_name}' classified as '{risk.value}'. Execution blocked on live portal in Stage 32."
            )


side_effect_guard = SideEffectRiskClassifier()
