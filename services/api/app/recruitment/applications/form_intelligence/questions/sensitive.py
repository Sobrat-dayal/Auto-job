"""Sensitive question, legal attestation, consent, and voluntary demographic disclosure detector (Stage 32)."""

from __future__ import annotations

import re

from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    SemanticCategory,
    SensitiveQuestionCategory,
)


class SensitiveQuestionClassifier:
    """Detects legally sensitive, demographic, work authorization, and consent controls.

    Enforces strict prohibition on inferred demographic/legal answers or automated consent.
    """

    SENSITIVE_RULES: list[tuple[SensitiveQuestionCategory, re.Pattern[str], bool, bool]] = [
        # (Category, Pattern, is_voluntary_disclosure, is_legal_attestation)
        (
            SensitiveQuestionCategory.SPONSORSHIP,
            re.compile(r"\bvisa\s+sponsorship\b|\brequire\s+sponsorship\b|\bh-?1b\b|\bimmigration\s+sponsorship\b", re.I),
            False,
            False,
        ),
        (
            SensitiveQuestionCategory.WORK_AUTHORIZATION,
            re.compile(r"\blegally\s+authorized\s+to\s+work\b|\bwork\s+authorization\b|\bauthorized\s+to\s+work\b|\beligible\s+to\s+work\b", re.I),
            False,
            False,
        ),
        (
            SensitiveQuestionCategory.CITIZENSHIP,
            re.compile(r"\bcitizen\b|\bcitizenship\b|\bpermanent\s+resident\b|\bgreen\s+card\b", re.I),
            False,
            False,
        ),
        (
            SensitiveQuestionCategory.DISABILITY_DISCLOSURE,
            re.compile(r"\bdisability\b|\bhandicap\b|\bphysical\s+or\s+mental\s+impairment\b", re.I),
            True,
            False,
        ),
        (
            SensitiveQuestionCategory.VETERAN_STATUS,
            re.compile(r"\bveteran\b|\bprotected\s+veteran\b|\barmed\s+forces\b|\bmilitary\s+service\b", re.I),
            True,
            False,
        ),
        (
            SensitiveQuestionCategory.DEMOGRAPHIC_SELF_ID,
            re.compile(r"\brace\b|\bethnicity\b|\bgender\b|\bpronouns\b|\bsexual\s+orientation\b|\bhispanic\s+or\s+latino\b|\bvoluntary\s+self-identification\b", re.I),
            True,
            False,
        ),
        (
            SensitiveQuestionCategory.CRIMINAL_HISTORY,
            re.compile(r"\bfelony\b|\bcriminal\s+(conviction|history|record)\b|\bmisdemeanor\b", re.I),
            False,
            False,
        ),
        (
            SensitiveQuestionCategory.BACKGROUND_CHECK_AUTH,
            re.compile(r"\bbackground\s+check\b|\bdrug\s+(test|screen)\b|\bconsumer\s+report\b", re.I),
            False,
            True,
        ),
        (
            SensitiveQuestionCategory.LEGAL_ATTESTATION,
            re.compile(r"\bi\s+certify\b|\bi\s+attest\b|\bunder\s+penalty\s+of\s+perjury\b|\baccurate\s+and\s+complete\b", re.I),
            False,
            True,
        ),
        (
            SensitiveQuestionCategory.CONSENT,
            re.compile(r"\bi\s+agree\s+to\b|\bi\s+consent\b|\bi\s+authorize\s+the\s+processing\b|\bprivacy\s+notice\b|\bterms\s+of\s+use\b", re.I),
            False,
            True,
        ),
    ]

    def inspect_sensitivity(
        self,
        question_text: str,
        control_type: ControlType,
        semantic_category: SemanticCategory,
    ) -> dict[str, object]:
        text = (question_text or "").strip()

        for cat, pat, is_voluntary, is_attestation in self.SENSITIVE_RULES:
            if pat.search(text):
                return {
                    "is_sensitive": True,
                    "sensitivity_category": cat,
                    "is_voluntary_disclosure": is_voluntary,
                    "is_legal_attestation": is_attestation,
                    "auto_fill_blocked": True,
                    "requires_explicit_approval": True,
                    "legal_notice_text": text if is_attestation else None,
                }

        if semantic_category in (
            SemanticCategory.WORK_AUTHORIZATION,
            SemanticCategory.SPONSORSHIP,
            SemanticCategory.LEGAL_DECLARATION,
            SemanticCategory.CONSENT_ACKNOWLEDGEMENT,
            SemanticCategory.VOLUNTARY_DEMOGRAPHIC,
        ):
            cat_map = {
                SemanticCategory.WORK_AUTHORIZATION: SensitiveQuestionCategory.WORK_AUTHORIZATION,
                SemanticCategory.SPONSORSHIP: SensitiveQuestionCategory.SPONSORSHIP,
                SemanticCategory.LEGAL_DECLARATION: SensitiveQuestionCategory.LEGAL_ATTESTATION,
                SemanticCategory.CONSENT_ACKNOWLEDGEMENT: SensitiveQuestionCategory.CONSENT,
                SemanticCategory.VOLUNTARY_DEMOGRAPHIC: SensitiveQuestionCategory.DEMOGRAPHIC_SELF_ID,
            }
            return {
                "is_sensitive": True,
                "sensitivity_category": cat_map[semantic_category],
                "is_voluntary_disclosure": semantic_category == SemanticCategory.VOLUNTARY_DEMOGRAPHIC,
                "is_legal_attestation": semantic_category in (
                    SemanticCategory.LEGAL_DECLARATION,
                    SemanticCategory.CONSENT_ACKNOWLEDGEMENT,
                ),
                "auto_fill_blocked": True,
                "requires_explicit_approval": True,
                "legal_notice_text": text if control_type == ControlType.CHECKBOX else None,
            }

        return {
            "is_sensitive": False,
            "sensitivity_category": None,
            "is_voluntary_disclosure": False,
            "is_legal_attestation": False,
            "auto_fill_blocked": False,
            "requires_explicit_approval": False,
            "legal_notice_text": None,
        }


sensitive_question_classifier = SensitiveQuestionClassifier()
