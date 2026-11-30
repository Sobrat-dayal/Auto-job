"""Origin validation and navigation safety guards (Stage 32)."""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import urlparse

from app.browser.security.origins import OriginSecurityResult, OriginValidator
from app.recruitment.applications.form_intelligence.contracts import InspectionMode
from app.recruitment.applications.form_intelligence.errors import OriginSecurityBlockedError

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.security.origin")


class FormOriginSecurityValidator:
    """Validates application destination origins, redirects, and employer host scoping."""

    def validate_destination_origin(
        self,
        target_url: str,
        approved_intent_url: Optional[str],
        inspection_mode: InspectionMode,
        allowed_employer_domains: Optional[set[str]] = None,
    ) -> OriginSecurityResult:
        """Validates URL safety and origin authorization.

        Strictly blocks loopback, private subnets, SSRF metadata IPs, and data:/file: schemes
        on real portals. Local synthetic HTML fixtures are allowed ONLY under InspectionMode.FIXTURE_TEST.
        """
        is_fixture = inspection_mode == InspectionMode.FIXTURE_TEST
        validator = OriginValidator(
            allow_loopback=is_fixture,
            allow_private_ips=is_fixture,
            allowed_domains=allowed_employer_domains or set(),
            test_mode=is_fixture,
        )

        # In real modes, force allow_loopback=False and test_mode=False regardless of global test env!
        if not is_fixture:
            validator.allow_loopback = False
            validator.allow_private_ips = False
            validator.test_mode = False

        result = validator.validate_url(target_url)
        if not result.is_allowed:
            raise OriginSecurityBlockedError(
                f"Origin validation rejected '{target_url}': {result.rejection_reason}"
            )

        # Verify that target_url origin matches approved_intent_url or known ATS domain when supplied
        if approved_intent_url and not is_fixture and target_url != "about:blank":
            parsed_target = urlparse(target_url)
            parsed_approved = urlparse(approved_intent_url)
            target_host = (parsed_target.hostname or "").lower()
            approved_host = (parsed_approved.hostname or "").lower()

            # Allow same host, parent/subdomain match, or recognized ATS redirect
            known_ats_suffixes = (
                "greenhouse.io",
                "lever.co",
                "ashbyhq.com",
                "myworkdayjobs.com",
                "icims.com",
                "smartrecruiters.com",
                "usajobs.gov",
            )
            host_matches = (
                target_host == approved_host
                or target_host.endswith("." + approved_host)
                or approved_host.endswith("." + target_host)
                or any(target_host.endswith(suffix) for suffix in known_ats_suffixes)
            )
            if approved_host and not host_matches:
                raise OriginSecurityBlockedError(
                    f"Destination host '{target_host}' does not match approved application origin '{approved_host}'."
                )

        return result

    def validate_redirect(
        self,
        original_url: str,
        final_url: str,
        inspection_mode: InspectionMode,
    ) -> OriginSecurityResult:
        """Checks post-navigation URL to ensure a portal did not redirect to internal networks or unapproved domains."""
        return self.validate_destination_origin(
            target_url=final_url,
            approved_intent_url=original_url,
            inspection_mode=inspection_mode,
        )


origin_security_validator = FormOriginSecurityValidator()
