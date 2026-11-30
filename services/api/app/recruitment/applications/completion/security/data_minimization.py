"""Data Minimization, Redaction, and Fingerprinting Utilities (Stage 33)."""

from __future__ import annotations

import hashlib
from typing import Optional

from app.recruitment.applications.form_intelligence.security.redaction import data_redactor


class CompletionDataMinimization:
    """Ensures least-privilege value passing, log redaction, and SHA-256 verification digests."""

    SENSITIVE_PREVIEW_KEYWORDS = (
        "password",
        "secret",
        "token",
        "ssn",
        "social security",
        "disability",
        "veteran",
        "race",
        "ethnicity",
        "gender",
    )

    def fingerprint_value(self, raw_value: str) -> str:
        return hashlib.sha256(str(raw_value or "").strip().encode("utf-8")).hexdigest()

    def redact_for_storage(
        self,
        raw_value: Optional[str],
        *,
        is_sensitive: bool = False,
        field_label: str = "",
    ) -> Optional[str]:
        if raw_value is None:
            return None
        lbl_lower = field_label.lower()
        if is_sensitive or any(k in lbl_lower for k in self.SENSITIVE_PREVIEW_KEYWORDS):
            return "[REDACTED_SENSITIVE_VALUE]"
        return data_redactor.redact_text(str(raw_value))


completion_data_minimization = CompletionDataMinimization()
