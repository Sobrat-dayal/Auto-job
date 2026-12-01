"""Honest Provider Submission API & Capability Adapter (Stage 34)."""

from __future__ import annotations

from typing import Any, Optional

import httpx


class ProviderSubmissionAdapter:
    """Separates public job-listing APIs from official authorized submission APIs."""

    # Public job board listing connectors from Stage 26 do NOT grant official submission API access!
    PUBLIC_LISTINGS_ONLY_PORTALS = {"portal_greenhouse", "portal_lever", "portal_ashby", "portal_usajobs"}

    def supports_official_submission_api(
        self, portal_id: str, configured_endpoint: Optional[str] = None
    ) -> tuple[bool, str]:
        if configured_endpoint and (configured_endpoint.startswith("http://127.0.0.1") or configured_endpoint.startswith("https://")):
            return True, f"Explicitly configured authorized submission API endpoint: {configured_endpoint}"
        if portal_id in self.PUBLIC_LISTINGS_ONLY_PORTALS:
            return (
                False,
                f"Portal '{portal_id}' provides a public job listings API only; official submission API unsupported without employer partner credentials.",
            )
        return False, f"No official submission API adapter documented for portal '{portal_id}'; using browser UI execution."

    async def execute_official_api_submit(
        self,
        *,
        endpoint_url: str,
        payload: dict[str, Any],
        idempotency_key: Optional[str] = None,
        timeout_seconds: float = 10.0,
    ) -> dict[str, Any]:
        """Executes a documented REST submission call cleanly (honoring official Idempotency-Key when supported)."""
        headers = {"Content-Type": "application/json"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.post(endpoint_url, json=payload, headers=headers)
            data: Any = {}
            try:
                data = resp.json()
            except Exception:
                data = {"raw_text": resp.text[:1000]}
            return {
                "http_status": resp.status_code,
                "url": str(resp.url),
                "body": data,
                "text": resp.text,
                "headers": dict(resp.headers),
            }


provider_submission_adapter = ProviderSubmissionAdapter()
