"""Portal Origin Security Validation & Redirect Guard for Stage 33."""

from __future__ import annotations

from typing import Optional
from urllib.parse import urlparse

from app.recruitment.applications.completion.errors import OriginViolationError
from app.recruitment.applications.form_intelligence.contracts import InspectionMode
from app.recruitment.applications.form_intelligence.errors import OriginSecurityBlockedError
from app.recruitment.applications.form_intelligence.security.origin_validation import (
    origin_security_validator,
)


class CompletionOriginValidator:
    """Enforces Stage 32 OriginSecurityValidator plus exact origin matching for live mutations."""

    def extract_origin(self, url: str) -> str:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return url
        return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"

    def validate_target_destination(
        self,
        target_url: str,
        approved_intent_url: Optional[str],
        is_fixture_mode: bool = False,
    ) -> str:
        mode = InspectionMode.FIXTURE_TEST if is_fixture_mode else InspectionMode.HYBRID
        try:
            origin_security_validator.validate_destination_origin(
                target_url=target_url,
                approved_intent_url=approved_intent_url,
                inspection_mode=mode,
            )
        except OriginSecurityBlockedError as exc:
            raise OriginViolationError(str(exc)) from exc
        return self.extract_origin(target_url)

    def validate_live_page_origin(
        self,
        expected_origin: str,
        current_url: str,
        is_fixture_mode: bool = False,
    ) -> None:
        if is_fixture_mode and (current_url.startswith("about:blank") or current_url.startswith("data:")):
            return
        mode = InspectionMode.FIXTURE_TEST if is_fixture_mode else InspectionMode.HYBRID
        try:
            origin_security_validator.validate_redirect(
                original_url=expected_origin,
                final_url=current_url,
                inspection_mode=mode,
            )
        except OriginSecurityBlockedError as exc:
            raise OriginViolationError(f"Live page navigated away from approved origin: {exc}") from exc


completion_origin_validator = CompletionOriginValidator()
