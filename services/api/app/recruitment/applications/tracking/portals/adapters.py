"""Read-only portal/ATS status observation adapters honoring auth, MFA, CAPTCHA, and HTTP 429 limits."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Optional

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    RecruitmentApplicationTrackingRecordModel,
    TrackingSourceHealthModel,
)
from app.recruitment.applications.tracking.contracts import (
    EvidenceQuality,
    PortalObservationStatus,
    StatusProvenance,
)
from app.recruitment.applications.tracking.states.normalization import normalize_external_status_label


@dataclass
class PortalObservationResult:
    adapter_name: str
    observation_status: PortalObservationStatus
    observed_raw_label: Optional[str] = None
    mapped_employer_stage: Optional[str] = None
    mapped_outcome: Optional[str] = None
    provenance: str = StatusProvenance.EXTERNALLY_VERIFIED.value
    evidence_quality: str = EvidenceQuality.MEDIUM.value
    http_status_code: Optional[int] = None
    retry_after_seconds: Optional[int] = None
    evidence: dict[str, Any] = field(default_factory=dict)


class PortalStatusAdapter:
    """Strictly read-only portal observer (HTTP GET or explicit payload evaluation, zero form mutation)."""

    def _detect_boundary(self, status_code: int, text: str) -> Optional[PortalObservationStatus]:
        low = text.lower()
        if status_code == 429:
            return PortalObservationStatus.RATE_LIMITED_429
        if status_code in {401, 403} or "sign in" in low or "log in to view" in low or "authentication required" in low:
            return PortalObservationStatus.AUTH_REQUIRED
        if "multi-factor" in low or "two-factor" in low or "enter verification code" in low or "mfa required" in low:
            return PortalObservationStatus.MFA_REQUIRED
        if "captcha" in low or "verify you are human" in low or "cloudflare turnstile" in low:
            return PortalObservationStatus.CAPTCHA_REQUIRED
        return None

    def _extract_status_label_from_html(self, html: str) -> Optional[str]:
        patterns = [
            r'data-application-status=["\']([^"\']+)["\']',
            r'<span[^>]*class=["\'][^"\']*application-status[^"\']*["\'][^>]*>([^<]+)</span>',
            r'<div[^>]*id=["\']application-status["\'][^>]*>([^<]+)</div>',
            r'Status:\s*<strong[^>]*>([^<]+)</strong>',
        ]
        for pat in patterns:
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                return m.group(1).strip()
        return None

    async def _get_or_create_health(
        self, session: AsyncSession, adapter_name: str, portal_id: Optional[str]
    ) -> TrackingSourceHealthModel:
        row = (
            await session.execute(
                select(TrackingSourceHealthModel).where(TrackingSourceHealthModel.adapter_name == adapter_name)
            )
        ).scalar_one_or_none()
        if not row:
            row = TrackingSourceHealthModel(
                adapter_name=adapter_name,
                portal_id=portal_id,
                health_status="healthy",
                checks_total=0,
            )
            session.add(row)
            await session.flush()
        return row

    async def observe_record_status(
        self,
        session: AsyncSession,
        record: RecruitmentApplicationTrackingRecordModel,
        *,
        supplied_payload: Optional[dict[str, Any]] = None,
        respect_rate_limits: bool = True,
    ) -> PortalObservationResult:
        portal_id = (record.portal_id or "generic").lower()
        adapter_name = f"portal_adapter.{portal_id}"
        health = await self._get_or_create_health(session, adapter_name, portal_id)
        now = datetime.now(UTC)

        # Enforce stored cooldown if HTTP 429 triggered earlier
        if respect_rate_limits and health.rate_limit_until:
            rl = health.rate_limit_until
            if rl.tzinfo is None:
                rl = rl.replace(tzinfo=UTC)
            if rl > now:
                remaining = int((rl - now).total_seconds())
                return PortalObservationResult(
                    adapter_name=adapter_name,
                    observation_status=PortalObservationStatus.RATE_LIMITED_429,
                    provenance=StatusProvenance.UNKNOWN.value,
                    evidence_quality=EvidenceQuality.NONE.value,
                    http_status_code=429,
                    retry_after_seconds=max(1, remaining),
                    evidence={"cooldown_active": True, "rate_limit_until": rl.isoformat()},
                )

        health.checks_total += 1

        # 1. If a controlled payload/JSON observation is supplied (e.g. from test harness or ATS API mirror)
        if supplied_payload is not None:
            status_code = int(supplied_payload.get("http_status", 200))
            body_text = str(supplied_payload.get("html_body") or supplied_payload.get("message") or "")
            boundary = self._detect_boundary(status_code, body_text)
            if boundary == PortalObservationStatus.RATE_LIMITED_429:
                retry_after = int(supplied_payload.get("retry_after_seconds", 300))
                health.health_status = "rate_limited"
                health.last_failure_at = now
                health.consecutive_failures += 1
                health.rate_limit_until = now + timedelta(seconds=retry_after)
                health.last_error = f"HTTP 429 rate limited; cooldown {retry_after}s"
                await session.flush()
                return PortalObservationResult(
                    adapter_name=adapter_name,
                    observation_status=PortalObservationStatus.RATE_LIMITED_429,
                    provenance=StatusProvenance.UNKNOWN.value,
                    evidence_quality=EvidenceQuality.NONE.value,
                    http_status_code=429,
                    retry_after_seconds=retry_after,
                    evidence={"payload": supplied_payload},
                )
            if boundary:
                health.health_status = "blocked"
                health.last_failure_at = now
                health.last_error = f"Portal check blocked: {boundary.value}"
                await session.flush()
                return PortalObservationResult(
                    adapter_name=adapter_name,
                    observation_status=boundary,
                    provenance=StatusProvenance.UNKNOWN.value,
                    evidence_quality=EvidenceQuality.NONE.value,
                    http_status_code=status_code,
                    evidence={"boundary": boundary.value},
                )

            raw_label = supplied_payload.get("status_label") or self._extract_status_label_from_html(body_text)
            if not raw_label:
                return PortalObservationResult(
                    adapter_name=adapter_name,
                    observation_status=PortalObservationStatus.OBSERVED_UNCHANGED,
                    provenance=StatusProvenance.EXTERNALLY_VERIFIED.value,
                    evidence_quality=EvidenceQuality.MEDIUM.value,
                    http_status_code=status_code,
                    evidence={"raw_payload": supplied_payload},
                )

            mapped_stage, mapped_outcome = normalize_external_status_label(str(raw_label))
            health.health_status = "healthy"
            health.last_success_at = now
            health.consecutive_failures = 0
            await session.flush()
            obs_status = (
                PortalObservationStatus.OBSERVED_UPDATED
                if (mapped_stage and mapped_stage.value != record.employer_stage)
                or (mapped_outcome and mapped_outcome.value != record.application_outcome)
                else PortalObservationStatus.OBSERVED_UNCHANGED
            )
            return PortalObservationResult(
                adapter_name=adapter_name,
                observation_status=obs_status,
                observed_raw_label=str(raw_label),
                mapped_employer_stage=mapped_stage.value if mapped_stage else None,
                mapped_outcome=mapped_outcome.value if mapped_outcome else None,
                provenance=StatusProvenance.EXTERNALLY_VERIFIED.value,
                evidence_quality=EvidenceQuality.HIGH.value,
                http_status_code=status_code,
                evidence={"raw_label": raw_label, "adapter": adapter_name},
            )

        # 2. Live HTTP GET read-only check when status URL / portal_origin / job_listing_url is local/http
        status_url = (record.metadata_json or {}).get("status_check_url") or record.portal_origin or record.job_listing_url
        if not status_url or not str(status_url).startswith(("http://", "https://")):
            return PortalObservationResult(
                adapter_name=adapter_name,
                observation_status=PortalObservationStatus.UNSUPPORTED_PORTAL,
                provenance=StatusProvenance.UNKNOWN.value,
                evidence_quality=EvidenceQuality.NONE.value,
                evidence={"reason": "No readable HTTP status endpoint available on tracking record."},
            )

        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=False) as client:
                resp = await client.get(str(status_url), headers={"Accept": "application/json, text/html"})
        except Exception as exc:
            health.health_status = "degraded"
            health.last_failure_at = now
            health.consecutive_failures += 1
            health.last_error = str(exc)
            await session.flush()
            return PortalObservationResult(
                adapter_name=adapter_name,
                observation_status=PortalObservationStatus.PORTAL_ERROR,
                provenance=StatusProvenance.UNKNOWN.value,
                evidence_quality=EvidenceQuality.NONE.value,
                evidence={"error": str(exc)},
            )

        # Handle HTTP 429 explicitly
        if resp.status_code == 429:
            ra = resp.headers.get("Retry-After", "300")
            try:
                retry_sec = max(1, int(ra))
            except ValueError:
                retry_sec = 300
            health.health_status = "rate_limited"
            health.last_failure_at = now
            health.consecutive_failures += 1
            health.rate_limit_until = now + timedelta(seconds=retry_sec)
            health.last_error = f"HTTP 429 from {status_url}"
            await session.flush()
            return PortalObservationResult(
                adapter_name=adapter_name,
                observation_status=PortalObservationStatus.RATE_LIMITED_429,
                provenance=StatusProvenance.UNKNOWN.value,
                evidence_quality=EvidenceQuality.NONE.value,
                http_status_code=429,
                retry_after_seconds=retry_sec,
                evidence={"status_url": status_url},
            )

        body = resp.text or ""
        boundary = self._detect_boundary(resp.status_code, body)
        if boundary:
            health.health_status = "blocked"
            health.last_failure_at = now
            health.last_error = f"Boundary {boundary.value} encountered at {status_url}"
            await session.flush()
            return PortalObservationResult(
                adapter_name=adapter_name,
                observation_status=boundary,
                provenance=StatusProvenance.UNKNOWN.value,
                evidence_quality=EvidenceQuality.NONE.value,
                http_status_code=resp.status_code,
                evidence={"status_url": status_url, "boundary": boundary.value},
            )

        if resp.status_code >= 500:
            health.health_status = "degraded"
            health.last_failure_at = now
            health.consecutive_failures += 1
            health.last_error = f"HTTP {resp.status_code}"
            await session.flush()
            return PortalObservationResult(
                adapter_name=adapter_name,
                observation_status=PortalObservationStatus.PORTAL_ERROR,
                provenance=StatusProvenance.UNKNOWN.value,
                evidence_quality=EvidenceQuality.NONE.value,
                http_status_code=resp.status_code,
                evidence={"status_url": status_url},
            )

        raw_label: Optional[str] = None
        ctype = resp.headers.get("content-type", "")
        if "json" in ctype.lower():
            try:
                data = resp.json()
                if isinstance(data, dict):
                    raw_label = data.get("status_label") or data.get("status") or data.get("stage")
            except Exception:
                raw_label = None
        if not raw_label:
            raw_label = self._extract_status_label_from_html(body)

        if not raw_label:
            return PortalObservationResult(
                adapter_name=adapter_name,
                observation_status=PortalObservationStatus.OBSERVED_UNCHANGED,
                provenance=StatusProvenance.EXTERNALLY_VERIFIED.value,
                evidence_quality=EvidenceQuality.MEDIUM.value,
                http_status_code=resp.status_code,
                evidence={"status_url": status_url, "no_explicit_label_found": True},
            )

        mapped_stage, mapped_outcome = normalize_external_status_label(raw_label)
        health.health_status = "healthy"
        health.last_success_at = now
        health.consecutive_failures = 0
        await session.flush()

        changed = (mapped_stage and mapped_stage.value != record.employer_stage) or (
            mapped_outcome and mapped_outcome.value != record.application_outcome
        )
        return PortalObservationResult(
            adapter_name=adapter_name,
            observation_status=(
                PortalObservationStatus.OBSERVED_UPDATED if changed else PortalObservationStatus.OBSERVED_UNCHANGED
            ),
            observed_raw_label=raw_label,
            mapped_employer_stage=mapped_stage.value if mapped_stage else None,
            mapped_outcome=mapped_outcome.value if mapped_outcome else None,
            provenance=StatusProvenance.EXTERNALLY_VERIFIED.value,
            evidence_quality=EvidenceQuality.HIGH.value,
            http_status_code=resp.status_code,
            evidence={"status_url": status_url, "raw_label": raw_label},
        )


portal_status_adapter = PortalStatusAdapter()
