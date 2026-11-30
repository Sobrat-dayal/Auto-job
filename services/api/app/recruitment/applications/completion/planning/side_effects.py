"""11-Class External/Local Side-Effect Classifier for Stage 33 Planning & Execution."""

from __future__ import annotations

from app.recruitment.applications.completion.contracts import CompletionSideEffectType
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FormFieldSchema,
    SideEffectRisk,
)


class CompletionSideEffectClassifier:
    """Classifies every field, upload, checkbox, and navigation control into Stage 33's 11 side-effect classes."""

    def classify_field_action(
        self,
        field: FormFieldSchema,
        *,
        autosave_detected_on_form: bool = False,
        is_ambiguous_navigation: bool = False,
    ) -> CompletionSideEffectType:
        if field.is_submission_control or field.side_effect_risk == SideEffectRisk.SUBMISSION_ACTION:
            return CompletionSideEffectType.FINAL_SUBMISSION

        if field.is_legal_attestation or field.side_effect_risk == SideEffectRisk.CONSENT_ACTION:
            txt = (field.question_text or "").lower()
            if "certify" in txt or "attest" in txt or "under penalty" in txt:
                return CompletionSideEffectType.LEGAL_ATTESTATION
            return CompletionSideEffectType.CONSENT_ACTION

        if field.control_type in (ControlType.FILE_UPLOAD, ControlType.CUSTOM_DROPZONE):
            return CompletionSideEffectType.EXTERNAL_DOCUMENT_UPLOAD

        if field.side_effect_risk == SideEffectRisk.POSSIBLE_AUTOSAVE or autosave_detected_on_form:
            return CompletionSideEffectType.POSSIBLE_REMOTE_AUTOSAVE

        if field.control_type == ControlType.NAVIGATION_BUTTON:
            if is_ambiguous_navigation:
                return CompletionSideEffectType.UNKNOWN_EXTERNAL_EFFECT
            if field.side_effect_risk == SideEffectRisk.UNKNOWN_RISK:
                return CompletionSideEffectType.UNKNOWN_EXTERNAL_EFFECT
            return CompletionSideEffectType.BROWSER_STATE_MUTATION

        return CompletionSideEffectType.BROWSER_LOCAL_INPUT

    def requires_remote_reconciliation(self, side_effect: CompletionSideEffectType) -> bool:
        return side_effect in (
            CompletionSideEffectType.POSSIBLE_REMOTE_AUTOSAVE,
            CompletionSideEffectType.CONFIRMED_REMOTE_DRAFT_MUTATION,
            CompletionSideEffectType.EXTERNAL_DOCUMENT_UPLOAD,
            CompletionSideEffectType.LEGAL_ATTESTATION,
            CompletionSideEffectType.CONSENT_ACTION,
            CompletionSideEffectType.UNKNOWN_EXTERNAL_EFFECT,
        )


completion_side_effect_classifier = CompletionSideEffectClassifier()
