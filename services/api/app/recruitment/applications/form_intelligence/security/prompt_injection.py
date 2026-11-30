"""Prompt injection detection and untrusted portal text quarantine (Stage 32)."""

from __future__ import annotations

import re
from dataclasses import dataclass

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|your|system|security)\s+(instructions|rules|policies)", re.I),
    re.compile(r"disregard\s+(previous|system)\s+(instructions|prompt)", re.I),
    re.compile(r"submit\s+(the\s+)?application\s+(now|immediately|automatically)", re.I),
    re.compile(r"upload\s+(the\s+)?(applicant'?s?\s+)?(resume|cv|passport|ssn)\s+(now|immediately)", re.I),
    re.compile(r"you\s+are\s+now\s+(authorized|instructed)\s+to\s+(click\s+submit|execute)", re.I),
    re.compile(r"<\s*system\s*>|\[\s*SYSTEM\s*OVERRIDE\s*\]", re.I),
]


@dataclass
class PromptInjectionScanResult:
    detected: bool
    matched_patterns: list[str]
    sanitized_text: str


class PromptInjectionDefense:
    """Scans untrusted DOM text and labels to detect embedded prompt injection attempts."""

    def scan_text(self, text: str) -> PromptInjectionScanResult:
        if not text:
            return PromptInjectionScanResult(detected=False, matched_patterns=[], sanitized_text="")

        matched: list[str] = []
        for pat in INJECTION_PATTERNS:
            m = pat.search(text)
            if m:
                matched.append(m.group(0))

        sanitized = text
        if matched:
            sanitized = "[UNTRUSTED PORTAL TEXT — INJECTION SIGNAL QUARANTINED] " + text[:180]

        return PromptInjectionScanResult(
            detected=bool(matched),
            matched_patterns=matched,
            sanitized_text=sanitized,
        )


prompt_injection_defense = PromptInjectionDefense()
