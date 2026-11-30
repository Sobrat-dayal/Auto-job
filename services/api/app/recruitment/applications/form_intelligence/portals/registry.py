"""Application Portal Registry and provider identification (Stage 32)."""

from __future__ import annotations

import logging
from typing import Any, Optional
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApplicationPortalModel, ApplicationPortalVersionModel
from app.recruitment.applications.form_intelligence.contracts import (
    PortalAdapterDescriptor,
    PortalAuthState,
    PortalSupportCategory,
)

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.portals")


DEFAULT_PORTALS: list[dict[str, Any]] = [
    {
        "id": "portal_greenhouse",
        "provider_id": "greenhouse",
        "display_name": "Greenhouse Application Forms",
        "support_category": PortalSupportCategory.VERIFIED_SUPPORTED.value,
        "host_patterns": ["boards.greenhouse.io", "job-boards.greenhouse.io", "*.greenhouse.io"],
        "supported_observation_methods": ["structural", "accessibility", "visual", "hybrid"],
        "known_form_patterns": {
            "form_selectors": ["form#application_form", "form.application-form", "div#application"],
            "file_upload_types": ["resume", "cover_letter"],
            "typical_sections": ["Personal Info", "Resume/CV", "Custom Questions", "EEO Voluntary Disclosures"],
            "multistep_behavior": "Typically single-page with conditional custom questions.",
        },
        "auth_requirement": PortalAuthState.PUBLICLY_ACCESSIBLE.value,
        "navigation_limitations": ["Passive inspection default; security verification codes may block submission."],
        "supported_field_types": ["text_input", "email_input", "telephone_input", "select_dropdown", "checkbox", "radio_group", "textarea", "file_upload"],
        "unsupported_behaviors": ["CAPTCHA security code verification", "live external submission in Stage 32"],
        "tested_form_versions": ["gh_boards_v2_2026"],
    },
    {
        "id": "portal_lever",
        "provider_id": "lever",
        "display_name": "Lever Published Application Forms",
        "support_category": PortalSupportCategory.VERIFIED_SUPPORTED.value,
        "host_patterns": ["jobs.lever.co", "*.lever.co"],
        "supported_observation_methods": ["structural", "accessibility", "visual", "hybrid"],
        "known_form_patterns": {
            "form_selectors": ["form#application-form", "form.application-form"],
            "file_upload_types": ["resume"],
            "typical_sections": ["Submit your application", "Links", "Custom Questions", "U.S. Equal Employment Opportunity"],
            "multistep_behavior": "Single-page structured application form.",
        },
        "auth_requirement": PortalAuthState.PUBLICLY_ACCESSIBLE.value,
        "navigation_limitations": ["hCaptcha often protects live submission endpoint."],
        "supported_field_types": ["text_input", "email_input", "telephone_input", "url_input", "textarea", "select_dropdown", "checkbox", "radio_group", "file_upload"],
        "unsupported_behaviors": ["hCaptcha solving", "live submission"],
        "tested_form_versions": ["lever_postings_v1"],
    },
    {
        "id": "portal_ashby",
        "provider_id": "ashby",
        "display_name": "Ashby Public Application Forms",
        "support_category": PortalSupportCategory.VERIFIED_SUPPORTED.value,
        "host_patterns": ["jobs.ashbyhq.com", "*.ashbyhq.com"],
        "supported_observation_methods": ["structural", "accessibility", "visual", "hybrid"],
        "known_form_patterns": {
            "form_selectors": ["form", "div[class*='ashby-application-form']"],
            "file_upload_types": ["resume", "cover_letter"],
            "typical_sections": ["Basic Information", "Application Questions", "Demographics"],
            "multistep_behavior": "SPA React-controlled inputs and custom comboboxes.",
        },
        "auth_requirement": PortalAuthState.PUBLICLY_ACCESSIBLE.value,
        "navigation_limitations": ["React controlled custom combobox options may require aria-expanded inspection."],
        "supported_field_types": ["text_input", "email_input", "telephone_input", "combobox", "checkbox", "radio_group", "file_upload", "textarea"],
        "unsupported_behaviors": ["auto-submission", "cloud-script replay"],
        "tested_form_versions": ["ashby_spa_2026"],
    },
    {
        "id": "portal_workday",
        "provider_id": "workday",
        "display_name": "Workday Recruiting Portals",
        "support_category": PortalSupportCategory.REQUIRES_AUTHENTICATION.value,
        "host_patterns": ["*.myworkdayjobs.com", "*.wd1.myworkdayjobs.com", "*.wd5.myworkdayjobs.com"],
        "supported_observation_methods": ["structural", "accessibility", "visual", "hybrid"],
        "known_form_patterns": {
            "form_selectors": ["div[data-automation-id='applyFlowPage']", "form"],
            "multistep_behavior": "Multi-step wizard with server-side save on Next; later steps unknown until auth.",
        },
        "auth_requirement": PortalAuthState.AUTHENTICATION_REQUIRED.value,
        "navigation_limitations": [
            "Account login typically required prior to inspecting multi-step screens.",
            "Next button triggers server-side draft save; strictly blocked from automated clicking in Stage 32.",
        ],
        "supported_field_types": ["text_input", "combobox", "date_input", "checkbox", "radio_group", "file_upload"],
        "unsupported_behaviors": ["Automated account creation", "MFA bypass", "unapproved multi-step mutation"],
        "tested_form_versions": ["workday_cx_v1"],
    },
    {
        "id": "portal_icims",
        "provider_id": "icims",
        "display_name": "iCIMS Talent Cloud Portals",
        "support_category": PortalSupportCategory.RECOGNIZED_PROVIDER.value,
        "host_patterns": ["*.icims.com", "careers-*.icims.com"],
        "supported_observation_methods": ["structural", "accessibility", "visual", "hybrid"],
        "known_form_patterns": {
            "form_selectors": ["iframe#icims_content_iframe", "form"],
            "multistep_behavior": "Heavy reliance on embedded same-origin/cross-origin iframes.",
        },
        "auth_requirement": PortalAuthState.AUTHENTICATION_REQUIRED.value,
        "navigation_limitations": ["Iframe isolation constraints apply; email login typically initiates flow."],
        "supported_field_types": ["text_input", "select_dropdown", "file_upload", "checkbox"],
        "unsupported_behaviors": ["Cross-origin iframe bypass"],
        "tested_form_versions": ["icims_iframe_v1"],
    },
    {
        "id": "portal_smartrecruiters",
        "provider_id": "smartrecruiters",
        "display_name": "SmartRecruiters Career Portals",
        "support_category": PortalSupportCategory.RECOGNIZED_PROVIDER.value,
        "host_patterns": ["jobs.smartrecruiters.com", "*.smartrecruiters.com"],
        "supported_observation_methods": ["structural", "accessibility", "visual", "hybrid"],
        "known_form_patterns": {
            "form_selectors": ["form", "oc-application-form"],
            "multistep_behavior": "Uses web components / open Shadow DOM for sections.",
        },
        "auth_requirement": PortalAuthState.PUBLICLY_ACCESSIBLE.value,
        "navigation_limitations": ["Shadow DOM hosts may isolate styling and require AX/visual fallback."],
        "supported_field_types": ["text_input", "email_input", "file_upload", "custom_widget"],
        "unsupported_behaviors": ["Closed shadow root tampering"],
        "tested_form_versions": ["sr_oneclick_v1"],
    },
    {
        "id": "portal_generic_html",
        "provider_id": "generic_html",
        "display_name": "Generic Inspectable Web Form",
        "support_category": PortalSupportCategory.GENERIC_INSPECTABLE.value,
        "host_patterns": ["*"],
        "supported_observation_methods": ["structural", "accessibility", "visual", "hybrid"],
        "known_form_patterns": {"form_selectors": ["form"]},
        "auth_requirement": PortalAuthState.PUBLICLY_ACCESSIBLE.value,
        "navigation_limitations": ["No provider-specific guarantees; relies on semantic DOM, ARIA, and visual reconciliation."],
        "supported_field_types": ["text_input", "email_input", "telephone_input", "number_input", "date_input", "textarea", "select_dropdown", "checkbox", "radio_group", "file_upload"],
        "unsupported_behaviors": ["Automated CAPTCHA solving", "external submission"],
        "tested_form_versions": ["html5_standard"],
    },
]


class ApplicationPortalRegistry:
    """Manages recognized application portals and provider identification without false capability claims."""

    async def ensure_default_portals(self, session: AsyncSession) -> None:
        """Seeds built-in portal registry descriptors if absent."""
        for item in DEFAULT_PORTALS:
            stmt = select(ApplicationPortalModel).where(ApplicationPortalModel.id == item["id"])
            res = await session.execute(stmt)
            existing = res.scalar_one_or_none()
            if not existing:
                portal = ApplicationPortalModel(
                    id=item["id"],
                    provider_id=item["provider_id"],
                    display_name=item["display_name"],
                    support_category=item["support_category"],
                    host_patterns_json=item["host_patterns"],
                    supported_observation_methods_json=item["supported_observation_methods"],
                    known_form_patterns_json=item["known_form_patterns"],
                    auth_requirement=item["auth_requirement"],
                    navigation_limitations_json=item["navigation_limitations"],
                    supported_field_types_json=item["supported_field_types"],
                    unsupported_behaviors_json=item["unsupported_behaviors"],
                    tested_form_versions_json=item["tested_form_versions"],
                    is_enabled=True,
                    version=1,
                )
                session.add(portal)
                session.add(
                    ApplicationPortalVersionModel(
                        portal_id=item["id"],
                        version_number=1,
                        capabilities_snapshot_json={
                            "support_category": item["support_category"],
                            "methods": item["supported_observation_methods"],
                        },
                        change_notes="Initial built-in portal registry descriptor.",
                    )
                )
        await session.flush()

    def _match_host(self, host: str, pattern: str) -> bool:
        host = host.lower().strip()
        pattern = pattern.lower().strip()
        if pattern == "*":
            return False  # Only fallback
        if pattern.startswith("*."):
            suffix = pattern[2:]
            return host == suffix or host.endswith("." + suffix)
        return host == pattern

    async def identify_portal_for_url(
        self,
        session: AsyncSession,
        target_url: str,
        page_html_hint: Optional[str] = None,
    ) -> PortalAdapterDescriptor:
        """Identifies portal category honestly from target URL and structural hints."""
        await self.ensure_default_portals(session)
        parsed = urlparse(target_url.strip())
        host = (parsed.hostname or "").lower()

        stmt = select(ApplicationPortalModel).where(ApplicationPortalModel.is_enabled.is_(True))
        res = await session.execute(stmt)
        portals = list(res.scalars().all())

        # 1. Host pattern match (excluding wildcard generic)
        for p in portals:
            for pat in p.host_patterns_json or []:
                if self._match_host(host, pat):
                    return self.to_descriptor(p)

        # 2. Structural HTML hint if host is generic / custom career domain
        if page_html_hint:
            hint_lower = page_html_hint.lower()
            if "greenhouse" in hint_lower and ("application_form" in hint_lower or "boards.greenhouse" in hint_lower):
                gh = next((p for p in portals if p.provider_id == "greenhouse"), None)
                if gh:
                    desc = self.to_descriptor(gh)
                    # Host wasn't greenhouse.io, so classify honestly as recognized_provider
                    desc.support_category = PortalSupportCategory.RECOGNIZED_PROVIDER
                    return desc
            if "myworkdayjobs" in hint_lower or "workday" in hint_lower and "data-automation-id" in hint_lower:
                wd = next((p for p in portals if p.provider_id == "workday"), None)
                if wd:
                    return self.to_descriptor(wd)
            if "ashbyhq" in hint_lower:
                ash = next((p for p in portals if p.provider_id == "ashby"), None)
                if ash:
                    return self.to_descriptor(ash)

        # 3. Local fixture test fallback vs Generic HTML
        generic = next((p for p in portals if p.provider_id == "generic_html"), None)
        if generic:
            return self.to_descriptor(generic)

        return PortalAdapterDescriptor(
            id="portal_unknown",
            provider_id="unknown",
            display_name="Unknown Portal",
            support_category=PortalSupportCategory.UNKNOWN,
            supported_observation_methods=["structural", "visual"],
        )

    async def list_portals(self, session: AsyncSession) -> list[PortalAdapterDescriptor]:
        await self.ensure_default_portals(session)
        stmt = select(ApplicationPortalModel).order_by(ApplicationPortalModel.display_name.asc())
        res = await session.execute(stmt)
        return [self.to_descriptor(p) for p in res.scalars().all()]

    async def get_portal(self, session: AsyncSession, portal_id: str) -> Optional[PortalAdapterDescriptor]:
        await self.ensure_default_portals(session)
        stmt = select(ApplicationPortalModel).where(ApplicationPortalModel.id == portal_id)
        res = await session.execute(stmt)
        rec = res.scalar_one_or_none()
        return self.to_descriptor(rec) if rec else None

    @staticmethod
    def to_descriptor(model: ApplicationPortalModel) -> PortalAdapterDescriptor:
        return PortalAdapterDescriptor(
            id=model.id,
            provider_id=model.provider_id,
            display_name=model.display_name,
            support_category=PortalSupportCategory(model.support_category),
            host_patterns=model.host_patterns_json or [],
            supported_observation_methods=model.supported_observation_methods_json or [],
            known_form_patterns=model.known_form_patterns_json or {},
            auth_requirement=PortalAuthState(model.auth_requirement),
            navigation_limitations=model.navigation_limitations_json or [],
            supported_field_types=model.supported_field_types_json or [],
            unsupported_behaviors=model.unsupported_behaviors_json or [],
            tested_form_versions=model.tested_form_versions_json or [],
            is_enabled=model.is_enabled,
            version=model.version,
        )


portal_registry = ApplicationPortalRegistry()
