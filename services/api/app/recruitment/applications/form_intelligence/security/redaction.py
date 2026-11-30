"""Sensitive data and screenshot redaction utilities (Stage 32)."""

from __future__ import annotations

import re

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}\b")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


class SensitiveDataRedactor:
    """Redacts applicant PII and secret tokens before logging or minimal AI calls."""

    def redact_text(self, text: str) -> str:
        if not text:
            return ""
        out = EMAIL_RE.sub("[REDACTED_EMAIL]", text)
        out = SSN_RE.sub("[REDACTED_SSN]", out)
        out = PHONE_RE.sub("[REDACTED_PHONE]", out)
        return out

    def build_safe_preview(self, raw_value: str | None, is_sensitive: bool) -> str | None:
        if raw_value is None:
            return None
        if is_sensitive:
            return "[RESTRICTED — APPROVAL REQUIRED]"
        val = str(raw_value).strip()
        if "@" in val:
            parts = val.split("@", 1)
            return f"{parts[0][:2]}***@{parts[1]}"
        if len(val) > 64:
            return val[:60] + "..."
        return val


data_redactor = SensitiveDataRedactor()
