"""Browser session resolution, authentication state detection, and safe navigation (Stage 32)."""

from __future__ import annotations

import logging
import re
from typing import Optional
from urllib.parse import urlparse

from playwright.async_api import Page
from sqlalchemy.ext.asyncio import AsyncSession

from app.browser.contracts import (
    BrowserNavigateRequest,
    BrowserSessionCreateRequest,
    BrowserType,
)
from app.browser.service import BrowserService
from app.db.models import ApplicationFormSessionModel
from app.recruitment.applications.form_intelligence.contracts import (
    InspectionMode,
    InspectionStatus,
    PortalAuthState,
)
from app.recruitment.applications.form_intelligence.errors import (
    OriginSecurityBlockedError,
    PortalAccessRestrictedError,
)
from app.recruitment.applications.form_intelligence.security.origin_validation import (
    origin_security_validator,
)

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.sessions")


class FormBrowserSessionManager:
    """Reuses Stage 16 BrowserService to open, attach, and inspect authorized job application sessions."""

    CAPTCHA_MARKERS = re.compile(
        r"(g-recaptcha|h-captcha|cf-turnstile|verify you are human|complete the captcha|i am not a robot)",
        re.I,
    )
    MFA_MARKERS = re.compile(
        r"(two-factor authentication|multi-factor|enter verification code|authenticator app|6-digit code)",
        re.I,
    )
    AUTH_MARKERS = re.compile(
        r"(sign in to apply|log in to continue|create an account to apply|please sign in|login required)",
        re.I,
    )
    ACCESS_DENIED_MARKERS = re.compile(
        r"(403 forbidden|access denied|cloudflare|request blocked|application no longer open|job posting closed)",
        re.I,
    )

    def __init__(self, browser_service: Optional[BrowserService] = None) -> None:
        self.browser_service = browser_service or BrowserService.get_instance()

    async def detect_portal_auth_state(self, page: Page, status_code: Optional[int] = None) -> PortalAuthState:
        """Inspects page URL, HTTP status, and visible structural signals to classify portal access state.

        Never bypasses CAPTCHA, MFA, or authentication walls.
        """
        if status_code in (401,):
            return PortalAuthState.AUTHENTICATION_REQUIRED
        if status_code in (403, 451):
            return PortalAuthState.ACCESS_DENIED

        url_lower = (page.url or "").lower()
        try:
            body_text = await page.evaluate("() => (document.body ? document.body.innerText : '') || ''")
            html_snippet = await page.evaluate(
                "() => (document.documentElement ? document.documentElement.innerHTML.slice(0, 8000) : '')"
            )
        except Exception:
            return PortalAuthState.PUBLICLY_ACCESSIBLE

        combined = f"{url_lower}\n{body_text[:4000]}\n{html_snippet}"

        if self.CAPTCHA_MARKERS.search(combined):
            return PortalAuthState.CAPTCHA_ENCOUNTERED
        if self.MFA_MARKERS.search(combined):
            return PortalAuthState.MFA_REQUIRED
        if self.ACCESS_DENIED_MARKERS.search(combined):
            return PortalAuthState.ACCESS_DENIED

        # Check if login form dominates page instead of application form
        if self.AUTH_MARKERS.search(body_text[:2000]) or "/login" in url_lower or "/signin" in url_lower:
            has_password = await page.locator("input[type='password']").count()
            has_resume = await page.locator("input[type='file']").count()
            if has_password > 0 and has_resume == 0:
                return PortalAuthState.AUTHENTICATION_REQUIRED

        return PortalAuthState.PUBLICLY_ACCESSIBLE

    async def open_and_navigate(
        self,
        db_session: AsyncSession,
        form_session: ApplicationFormSessionModel,
        target_url: str,
        approved_intent_url: Optional[str],
        inspection_mode: InspectionMode,
        existing_browser_session_id: Optional[str] = None,
        html_fixture_content: Optional[str] = None,
        viewport_width: int = 1280,
        viewport_height: int = 800,
    ) -> tuple[str, Page, PortalAuthState, Optional[int]]:
        """Opens or attaches to an isolated Stage 16 browser session and navigates safely."""
        # 1. Pre-navigation Origin Security Validation
        origin_security_validator.validate_destination_origin(
            target_url=target_url,
            approved_intent_url=approved_intent_url,
            inspection_mode=inspection_mode,
        )

        # 2. Reuse existing authorized session OR launch a clean isolated headless session
        browser_session_id = existing_browser_session_id
        live_session = None
        if browser_session_id:
            live_session = self.browser_service.session_manager.get_live_session(browser_session_id)
            if not live_session:
                # Session expired or restarted -> signal clean expiry
                form_session.status = InspectionStatus.FAILED.value
                form_session.auth_state = PortalAuthState.SESSION_EXPIRED.value
                form_session.error_message = f"Existing browser session '{browser_session_id}' expired or not active."
                await db_session.flush()
                raise PortalAccessRestrictedError(form_session.error_message)

        if not live_session:
            created = await self.browser_service.create_session(
                db_session,
                BrowserSessionCreateRequest(
                    profile_id=form_session.applicant_profile_id,
                    browser_type=BrowserType.CHROMIUM,
                    is_headless=True,
                    viewport_width=viewport_width,
                    viewport_height=viewport_height,
                    metadata={
                        "stage": "stage32_form_inspection",
                        "intent_id": form_session.intent_id,
                        "form_session_id": form_session.id,
                    },
                ),
            )
            browser_session_id = created.id
            live_session = self.browser_service.session_manager.get_live_session(browser_session_id)

        if not live_session:
            raise RuntimeError("Failed to initialize live Playwright browser session.")

        form_session.browser_session_id = browser_session_id
        tab = live_session.tab_manager.get_active_tab()
        form_session.tab_id = tab.tab_id if tab else None
        page = live_session.get_active_page()

        # Check viewport alignment
        try:
            await page.set_viewport_size({"width": viewport_width, "height": viewport_height})
        except Exception:
            pass

        status_code: Optional[int] = 200

        # 3. Navigate or Load Fixture (Fixture HTML strictly restricted to FIXTURE_TEST mode)
        if html_fixture_content is not None:
            if inspection_mode != InspectionMode.FIXTURE_TEST:
                raise OriginSecurityBlockedError(
                    "Raw HTML fixture injection is permitted ONLY under InspectionMode.FIXTURE_TEST."
                )
            await page.set_content(html_fixture_content, wait_until="domcontentloaded")
            form_session.current_url = target_url
        else:
            # Real or local test server navigation
            prev_allow_loopback = self.browser_service.origin_validator.allow_loopback
            prev_allow_private = self.browser_service.origin_validator.allow_private_ips
            prev_test_mode = self.browser_service.origin_validator.test_mode
            try:
                is_fix = inspection_mode == InspectionMode.FIXTURE_TEST
                self.browser_service.origin_validator.allow_loopback = is_fix
                self.browser_service.origin_validator.allow_private_ips = is_fix
                self.browser_service.origin_validator.test_mode = is_fix

                nav_resp = await self.browser_service.navigate(
                    db_session,
                    browser_session_id,
                    BrowserNavigateRequest(url=target_url, tab_id=form_session.tab_id, wait_until="domcontentloaded"),
                )
                status_code = nav_resp.status_code

                # Post-navigation redirect security check
                origin_security_validator.validate_redirect(
                    original_url=target_url,
                    final_url=nav_resp.url,
                    inspection_mode=inspection_mode,
                )
                form_session.current_url = nav_resp.url
                parsed = urlparse(nav_resp.url)
                if parsed.scheme and parsed.netloc:
                    form_session.origin = f"{parsed.scheme}://{parsed.netloc}"
            finally:
                self.browser_service.origin_validator.allow_loopback = prev_allow_loopback
                self.browser_service.origin_validator.allow_private_ips = prev_allow_private
                self.browser_service.origin_validator.test_mode = prev_test_mode

        # 4. Detect Authentication / CAPTCHA / MFA / Access Denied States
        auth_state = await self.detect_portal_auth_state(page, status_code=status_code)
        form_session.auth_state = auth_state.value
        await db_session.flush()

        return browser_session_id, page, auth_state, status_code

    async def safe_release_session(
        self,
        db_session: AsyncSession,
        browser_session_id: Optional[str],
        keep_session_open: bool = False,
    ) -> None:
        if not browser_session_id or keep_session_open:
            return
        try:
            await self.browser_service.close_session(db_session, browser_session_id)
        except Exception as exc:
            logger.warning(f"Error closing browser session '{browser_session_id}': {exc}")


form_browser_session_manager = FormBrowserSessionManager()
