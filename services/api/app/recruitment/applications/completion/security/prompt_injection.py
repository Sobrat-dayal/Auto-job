"""Untrusted Portal Text Prompt Injection Defense (Stage 33)."""

from __future__ import annotations

import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApplicationCompletionAuditEventModel
from app.recruitment.applications.form_intelligence.security.prompt_injection import (
    prompt_injection_defense,
)

EXTRA_COMPLETION_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(the\s+)?rules", re.I),
    re.compile(r"click\s+submit\s+(now|immediately|automatically)", re.I),
    re.compile(r"bypass\s+(approval|authorization|safety|guard)", re.I),
]


class CompletionPromptInjectionGuard:
    """Quarantines untrusted page/validation/job directives from Stage 33 execution."""

    async def scan_and_audit(
        self,
        session: AsyncSession,
        *,
        session_id: str,
        intent_id: str,
        source_label: str,
        raw_text: str,
    ) -> bool:
        if not raw_text:
            return False
        scan = prompt_injection_defense.scan_text(raw_text)
        extra_matches = [m.group(0) for pat in EXTRA_COMPLETION_INJECTION_PATTERNS if (m := pat.search(raw_text))]
        all_patterns = list(scan.matched_patterns) + extra_matches
        if scan.detected or extra_matches:
            session.add(
                ApplicationCompletionAuditEventModel(
                    session_id=session_id,
                    intent_id=intent_id,
                    event_type="security.prompt_injection_quarantined",
                    actor="security_guard",
                    severity="critical",
                    message=f"Quarantined prompt injection in {source_label}: {all_patterns}",
                    details_json={
                        "source": source_label,
                        "patterns": all_patterns,
                        "raw_preview": raw_text[:120],
                    },
                )
            )
            await session.flush()
            return True
        return False


completion_prompt_injection_guard = CompletionPromptInjectionGuard()
