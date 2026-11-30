"""Field detection, control type, label resolution, requiredness, and validation rule extraction (Stage 32)."""

from __future__ import annotations

import re
from typing import Any, Optional

from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FieldRequiredness,
    SemanticCategory,
)


class FieldClassifierEngine:
    """Classifies control types, labels, requiredness, validation constraints, and semantic categories."""

    PRIORITY_LABEL_ORDER = [
        "native_for",
        "wrapping_label",
        "aria_labelledby",
        "aria_label",
        "legend",
        "data_attribute",
        "title_attr",
        "placeholder",
        "visual_proximity",
    ]

    SEMANTIC_PATTERNS: list[tuple[SemanticCategory, re.Pattern[str]]] = [
        (SemanticCategory.FIRST_NAME, re.compile(r"\bfirst[\s_-]*name\b|\bgiven[\s_-]*name\b|\bfname\b", re.I)),
        (SemanticCategory.LAST_NAME, re.compile(r"\blast[\s_-]*name\b|\bfamily[\s_-]*name\b|\blname\b|\bsurname\b", re.I)),
        (SemanticCategory.MIDDLE_NAME, re.compile(r"\bmiddle[\s_-]*name\b", re.I)),
        (SemanticCategory.PREFERRED_NAME, re.compile(r"\bpreferred[\s_-]*name\b|\bnickname\b", re.I)),
        (SemanticCategory.FULL_NAME, re.compile(r"\bfull[\s_-]*name\b|\byour\s+name\b|^legal\s+name$|^name$", re.I)),
        (SemanticCategory.EMAIL, re.compile(r"\be[\s_-]*mail\b", re.I)),
        (SemanticCategory.PHONE, re.compile(r"\bphone\b|\btelephone\b|\bmobile\b|\bcell\b|\btel\b", re.I)),
        (SemanticCategory.COUNTRY, re.compile(r"\bcountry\b", re.I)),
        (SemanticCategory.STATE, re.compile(r"\bstate\b|\bprovince\b|\bregion\b", re.I)),
        (SemanticCategory.CITY, re.compile(r"\bcity\b|\btown\b", re.I)),
        (SemanticCategory.POSTAL_CODE, re.compile(r"\bpostal[\s_-]*code\b|\bzip[\s_-]*code\b|\bzip\b", re.I)),
        (SemanticCategory.ADDRESS, re.compile(r"\bstreet\b|\baddress\b", re.I)),
        (SemanticCategory.LINKEDIN_URL, re.compile(r"\blinkedin\b", re.I)),
        (SemanticCategory.GITHUB_URL, re.compile(r"\bgithub\b", re.I)),
        (SemanticCategory.PORTFOLIO_URL, re.compile(r"\bportfolio\b|\bpersonal\s+website\b|\bproject\s+url\b", re.I)),
        (SemanticCategory.WEBSITE_URL, re.compile(r"\bwebsite\b|\bhomepage\b", re.I)),
        (SemanticCategory.RESUME_UPLOAD, re.compile(r"\bresume\b|\bcurriculum\s+vitae\b|\bcv\b", re.I)),
        (SemanticCategory.COVER_LETTER_UPLOAD, re.compile(r"\bcover[\s_-]*letter\b", re.I)),
        (SemanticCategory.TRANSCRIPT_UPLOAD, re.compile(r"\btranscript\b", re.I)),
        (SemanticCategory.CERTIFICATION_UPLOAD, re.compile(r"\bcertificate\b|\bcertification\b", re.I)),
        (SemanticCategory.SPONSORSHIP, re.compile(r"\bsponsorship\b|\bvisa\b", re.I)),
        (SemanticCategory.WORK_AUTHORIZATION, re.compile(r"\bwork\s+authorization\b|\bauthorized\s+to\s+work\b|\beligible\s+to\s+work\b|\blegally\s+authorized\b", re.I)),
        (SemanticCategory.LEGAL_DECLARATION, re.compile(r"\bcertify\b|\battest\b|\bunder\s+penalty\b|\bdeclaration\b", re.I)),
        (SemanticCategory.CONSENT_ACKNOWLEDGEMENT, re.compile(r"\bconsent\b|\backnowledge\b|\bagree\s+to\s+(the\s+)?terms\b|\bprivacy\s+policy\b|\bbackground\s+check\b", re.I)),
        (SemanticCategory.VOLUNTARY_DEMOGRAPHIC, re.compile(r"\bdisability\b|\bveteran\b|\brace\b|\bethnicity\b|\bgender\b|\bvoluntary\s+self-identification\b", re.I)),
        (SemanticCategory.EDUCATION, re.compile(r"\beducation\b|\bdegree\b|\buniversity\b|\bcollege\b|\bschool\b|\bgraduation\b|\bmajor\b|\bfield\s+of\s+study\b", re.I)),
        (SemanticCategory.EMPLOYMENT_HISTORY, re.compile(r"\bemployer\b|\bcurrent\s+company\b|\bprevious\s+company\b|\bjob\s+title\b", re.I)),
        (SemanticCategory.AVAILABILITY, re.compile(r"\bstart\s+date\b|\bavailable\b|\bavailability\b|\bnotice\s+period\b", re.I)),
        (SemanticCategory.COMPENSATION, re.compile(r"\bsalary\b|\bcompensation\b|\bpay\s+expectation\b", re.I)),
        (SemanticCategory.RELOCATION, re.compile(r"\brelocat\w*\b", re.I)),
        (SemanticCategory.SKILLS, re.compile(r"\bskills?\b|\bproficien\w*\b|\bprogramming\s+language\b", re.I)),
    ]

    SUBMIT_TEXT_RE = re.compile(r"\b(submit|apply|send\s+application|complete\s+application|finish)\b", re.I)
    NAV_TEXT_RE = re.compile(r"\b(next|continue|previous|back|save\s*&\s*continue)\b", re.I)

    def detect_control_type(self, ctrl: dict[str, Any]) -> ControlType:
        tag = (ctrl.get("tag") or "").lower()
        t = (ctrl.get("type_attr") or "").lower()
        role = (ctrl.get("role") or "").lower()
        attrs = ctrl.get("attributes") or {}
        text = (ctrl.get("text") or "").strip()

        if ctrl.get("is_aggregated_radio_group") or role == "radiogroup":
            return ControlType.RADIO_GROUP

        if tag == "button" or (tag == "input" and t in ("submit", "button", "reset")) or role == "button":
            if t == "submit" or self.SUBMIT_TEXT_RE.search(text):
                return ControlType.SUBMISSION_CONTROL
            if self.NAV_TEXT_RE.search(text):
                return ControlType.NAVIGATION_BUTTON
            return ControlType.NAVIGATION_BUTTON

        if tag == "a":
            if self.SUBMIT_TEXT_RE.search(text):
                return ControlType.SUBMISSION_CONTROL
            return ControlType.NAVIGATION_BUTTON

        if tag == "textarea":
            return ControlType.TEXTAREA

        if tag == "select":
            return ControlType.MULTI_SELECT if ctrl.get("multiple") else ControlType.SELECT_DROPDOWN

        if role == "combobox" or attrs.get("aria-haspopup") == "listbox":
            if "search" in (ctrl.get("name_attr") or "").lower() or attrs.get("aria-autocomplete"):
                return ControlType.SEARCH_SELECTOR
            return ControlType.COMBOBOX

        if tag == "input":
            if t in ("", "text"):
                if "date" in (ctrl.get("name_attr") or "").lower() or "datepicker" in str(attrs.get("class", "")).lower():
                    return ControlType.DATE_INPUT
                return ControlType.TEXT_INPUT
            if t == "email":
                return ControlType.EMAIL_INPUT
            if t in ("tel", "phone"):
                return ControlType.TELEPHONE_INPUT
            if t == "number":
                return ControlType.NUMBER_INPUT
            if t == "url":
                return ControlType.URL_INPUT
            if t in ("date", "month", "datetime-local"):
                return ControlType.DATE_INPUT
            if t == "checkbox":
                return ControlType.CHECKBOX
            if t == "radio":
                return ControlType.RADIO_GROUP
            if t == "file":
                return ControlType.FILE_UPLOAD
            if t == "search":
                return ControlType.SEARCH_SELECTOR

        if "dropzone" in attrs or attrs.get("data-dropzone") is not None:
            return ControlType.CUSTOM_DROPZONE
        if role == "checkbox":
            return ControlType.CHECKBOX
        if role == "textbox":
            return ControlType.TEXT_INPUT
        if not ctrl.get("shadow_host_accessible", True) or attrs.get("data-custom-control") is not None:
            return ControlType.CUSTOM_WIDGET

        return ControlType.UNKNOWN

    def resolve_labels(
        self,
        ctrl: dict[str, Any],
        ax_evidence: Optional[dict[str, Any]] = None,
        visual_evidence: Optional[dict[str, Any]] = None,
    ) -> tuple[str, list[dict[str, Any]]]:
        """Resolves primary question label cleanly using priority cascade and records alternate labels."""
        raw_labels = list(ctrl.get("labels", []) or [])
        if ax_evidence and ax_evidence.get("accessible_name"):
            if not any(lbl.get("text") == ax_evidence["accessible_name"] for lbl in raw_labels):
                raw_labels.append({
                    "source": "aria_label",
                    "text": ax_evidence["accessible_name"],
                    "has_required_marker": "*" in ax_evidence["accessible_name"],
                })
        if visual_evidence and visual_evidence.get("visible_text"):
            if not any(lbl.get("text") == visual_evidence["visible_text"] for lbl in raw_labels):
                raw_labels.append({
                    "source": "visual_proximity",
                    "text": visual_evidence["visible_text"],
                    "has_required_marker": "*" in str(visual_evidence["visible_text"]),
                })

        # Sort candidates strictly by structural reliability
        def _rank(item: dict[str, Any]) -> int:
            src = item.get("source", "")
            return self.PRIORITY_LABEL_ORDER.index(src) if src in self.PRIORITY_LABEL_ORDER else 99

        raw_labels.sort(key=_rank)

        resolved: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_labels):
            txt = (item.get("text") or "").strip()
            if not txt:
                continue
            resolved.append({
                "resolution_source": item.get("source", "unknown"),
                "label_text": txt,
                "helper_text": ctrl.get("helper_text") if idx == 0 else None,
                "is_primary": idx == 0,
            })

        primary_text = resolved[0]["label_text"] if resolved else (
            ctrl.get("text") or ctrl.get("name_attr") or ctrl.get("id_attr") or ""
        )
        return primary_text.strip(), resolved

    def classify_requiredness(
        self,
        ctrl: dict[str, Any],
        ax_evidence: Optional[dict[str, Any]],
        labels: list[dict[str, Any]],
        is_conditional: bool,
    ) -> FieldRequiredness:
        if is_conditional and (ctrl.get("required_attr") or ctrl.get("aria_required")):
            return FieldRequiredness.CONDITIONALLY_REQUIRED
        if ctrl.get("required_attr") or ctrl.get("aria_required") or (ax_evidence and ax_evidence.get("required")):
            return FieldRequiredness.EXPLICITLY_REQUIRED

        # Inspect required indicator ONLY in authoritative resolved labels
        for lbl in labels:
            if lbl.get("resolution_source") in ("native_for", "wrapping_label", "aria_labelledby", "legend"):
                raw_lbl_txt = lbl.get("label_text", "")
                if raw_lbl_txt.rstrip().endswith("*") or "(required)" in raw_lbl_txt.lower():
                    return FieldRequiredness.REQUIRED_BY_OBSERVED_VALIDATION
                if "(optional)" in raw_lbl_txt.lower():
                    return FieldRequiredness.EXPLICITLY_OPTIONAL

        if ctrl.get("tag") in ("input", "select", "textarea"):
            return FieldRequiredness.EXPLICITLY_OPTIONAL
        return FieldRequiredness.UNKNOWN

    def extract_validation_rules(
        self, ctrl: dict[str, Any], control_type: ControlType, requiredness: FieldRequiredness
    ) -> list[dict[str, Any]]:
        rules: list[dict[str, Any]] = []
        if requiredness in (
            FieldRequiredness.EXPLICITLY_REQUIRED,
            FieldRequiredness.CONDITIONALLY_REQUIRED,
            FieldRequiredness.REQUIRED_BY_OBSERVED_VALIDATION,
        ):
            rules.append({"rule_type": "required", "rule_value": "true", "source_attribute": "required"})

        for attr_key, r_type in (
            ("minlength", "min_length"),
            ("maxlength", "max_length"),
            ("pattern", "pattern"),
            ("min", "min_value"),
            ("max", "max_value"),
            ("accept", "allowed_extensions"),
        ):
            val = ctrl.get(attr_key)
            if val is not None and str(val).strip() != "":
                rules.append({"rule_type": r_type, "rule_value": str(val), "source_attribute": attr_key})

        attrs = ctrl.get("attributes") or {}
        if attrs.get("data-max-size"):
            rules.append({"rule_type": "max_file_size", "rule_value": attrs["data-max-size"], "source_attribute": "data-max-size"})
        if control_type == ControlType.DATE_INPUT and attrs.get("placeholder"):
            rules.append({"rule_type": "date_format", "rule_value": attrs["placeholder"], "source_attribute": "placeholder"})

        return rules

    def classify_semantic_category(
        self,
        control_type: ControlType,
        primary_label: str,
        ctrl: dict[str, Any],
    ) -> SemanticCategory:
        if control_type == ControlType.SUBMISSION_CONTROL:
            return SemanticCategory.SUBMIT_ACTION
        if control_type == ControlType.NAVIGATION_BUTTON:
            return SemanticCategory.NAVIGATION_ACTION

        search_blob = " ".join(
            p
            for p in (
                primary_label,
                ctrl.get("name_attr") or "",
                ctrl.get("id_attr") or "",
                ctrl.get("autocomplete") or "",
            )
            if p
        )

        # HTML autocomplete standard tokens
        ac = (ctrl.get("autocomplete") or "").lower()
        if ac == "given-name":
            return SemanticCategory.FIRST_NAME
        if ac == "family-name":
            return SemanticCategory.LAST_NAME
        if ac == "email" or control_type == ControlType.EMAIL_INPUT:
            return SemanticCategory.EMAIL
        if ac == "tel" or control_type == ControlType.TELEPHONE_INPUT:
            return SemanticCategory.PHONE

        # File upload specifics
        if control_type in (ControlType.FILE_UPLOAD, ControlType.CUSTOM_DROPZONE):
            if re.search(r"cover", search_blob, re.I):
                return SemanticCategory.COVER_LETTER_UPLOAD
            if re.search(r"transcript", search_blob, re.I):
                return SemanticCategory.TRANSCRIPT_UPLOAD
            if re.search(r"certif", search_blob, re.I):
                return SemanticCategory.CERTIFICATION_UPLOAD
            if re.search(r"portfolio", search_blob, re.I):
                return SemanticCategory.PORTFOLIO_UPLOAD
            return SemanticCategory.RESUME_UPLOAD

        for cat, pat in self.SEMANTIC_PATTERNS:
            if pat.search(search_blob):
                return cat

        if control_type in (ControlType.TEXT_INPUT, ControlType.TEXTAREA, ControlType.SELECT_DROPDOWN, ControlType.RADIO_GROUP):
            if primary_label:
                return SemanticCategory.SCREENING_QUESTION

        return SemanticCategory.UNKNOWN


field_classifier_engine = FieldClassifierEngine()
