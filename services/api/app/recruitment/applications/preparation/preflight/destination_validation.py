"""Destination URL validation, redirect safety, and host verification."""

from __future__ import annotations

import logging
from urllib.parse import urlparse
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CanonicalEmployerModel, EmployerVerifiedDomainModel

logger = logging.getLogger("autonom.recruitment.applications.preparation.preflight.destination")


class DestinationValidator:
    """Validates application submission destinations for safety, scheme, and verified domains."""

    FORBIDDEN_SCHEMES = {"file", "ftp", "gopher", "data", "javascript", "blob"}
    LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}

    async def validate_destination(
        self,
        session: AsyncSession,
        url: Optional[str],
        employer_id: Optional[str] = None,
    ) -> dict[str, Any]:
        if not url:
            return {
                "is_valid": False,
                "is_verified": False,
                "status": "missing_destination",
                "message": "No application destination URL specified in canonical job record.",
            }

        parsed = urlparse(url)
        if not parsed.scheme or parsed.scheme.lower() not in ("http", "https"):
            return {
                "is_valid": False,
                "is_verified": False,
                "status": "invalid_scheme",
                "message": f"Disallowed URL scheme '{parsed.scheme}'. Only HTTP/HTTPS destinations are permitted.",
            }

        host = parsed.netloc.split(":")[0].lower()
        if host in self.LOCAL_HOSTS:
            return {
                "is_valid": False,
                "is_verified": False,
                "status": "local_destination_blocked",
                "message": "Destination cannot target local or loopback addresses.",
            }

        # Check if employer has verified domains in Stage 27
        is_domain_verified = False
        if employer_id:
            domain_stmt = select(EmployerVerifiedDomainModel).where(
                EmployerVerifiedDomainModel.employer_id == employer_id
            )
            res = await session.execute(domain_stmt)
            verified_domains = [d.domain.lower() for d in res.scalars().all()]
            is_domain_verified = any(host == vd or host.endswith(f".{vd}") for vd in verified_domains)

        # Standard known ATS domains are trusted (greenhouse, lever, ashby, usajobs, etc.)
        known_ats = ["greenhouse.io", "lever.co", "ashbyhq.com", "usajobs.gov", "myworkdayjobs.com", "smartrecruiters.com"]
        is_known_ats = any(host == ats or host.endswith(f".{ats}") for ats in known_ats)

        is_verified = parsed.scheme.lower() == "https" and (is_domain_verified or is_known_ats)

        return {
            "is_valid": True,
            "is_verified": is_verified,
            "host": host,
            "scheme": parsed.scheme.lower(),
            "status": "verified" if is_verified else "unverified_third_party",
            "message": "Destination URL passed safety and scheme checks.",
        }


destination_validator = DestinationValidator()
