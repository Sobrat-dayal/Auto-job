"""Write-Ahead Controlled Final Submission Executor with Last-Moment Auth & Double-Click Guard (Stage 34)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

import httpx
from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from sqlalchemy.ext.asyncio import AsyncSession

from app.browser.contracts import (
    BrowserActionRequest,
    BrowserActionStatus,
    BrowserActionType,
    BrowserSessionCreateRequest,
    BrowserType,
)
from app.browser.interaction.locators import LocatorResolver
from app.browser.service import BrowserService
from app.core.config import settings
from app.db.models import (
    ApplicationCompletionSessionModel,
    ApplicationSubmissionAttemptEventModel,
    ApplicationSubmissionAttemptModel,
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionSideEffectModel,
)
from app.recruitment.applications.completion.security.prompt_injection import (
    EXTRA_COMPLETION_INJECTION_PATTERNS,
)
from app.recruitment.applications.form_intelligence.security.prompt_injection import (
    prompt_injection_defense,
)
from app.recruitment.applications.form_intelligence.sessions.manager import (
    form_browser_session_manager,
)
from app.recruitment.applications.submission.contracts import (
    DispatchState,
    SubmissionExecutionMethod,
)
from app.recruitment.applications.submission.errors import (
    DestinationMismatchError,
    ProviderRateLimitError,
    SubmissionAuthorizationError,
)
from app.recruitment.applications.submission.execution.adapter import (
    provider_submission_adapter,
)
from app.recruitment.applications.submission.permissions.gate import (
    submission_authorization_gate,
)

logger = logging.getLogger("autonom.recruitment.applications.submission.execution.executor")


class ControlledSubmissionExecutor:
    """Executes write-ahead durable attempts, last-moment auth checks, single-click dispatch, and outcome observation."""

    def __init__(self, browser_service: Optional[BrowserService] = None) -> None:
        self.browser_service = browser_service or BrowserService.get_instance()

    async def create_write_ahead_attempt(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        attempt_number: int,
        payload_fingerprint: str,
        grant_ref: str,
        browser_session_id: Optional[str],
        worker_lease_id: Optional[str],
        execution_method: SubmissionExecutionMethod,
        idempotency_key: Optional[str],
        provider_supports_idempotency: bool,
        retry_parent_attempt_id: Optional[str] = None,
    ) -> tuple[ApplicationSubmissionAttemptModel, ApplicationSubmissionSideEffectModel]:
        att = ApplicationSubmissionAttemptModel(
            submission_intent_id=intent.id,
            attempt_number=attempt_number,
            retry_parent_attempt_id=retry_parent_attempt_id,
            applicant_profile_id=intent.applicant_profile_id,
            canonical_job_id=intent.canonical_job_id,
            employer_name=intent.employer_name or "Employer",
            portal_id=intent.portal_id,
            destination_url=intent.approved_destination_url,
            browser_session_id=browser_session_id,
            form_version=intent.form_version,
            payload_fingerprint=payload_fingerprint,
            grant_ref=grant_ref,
            worker_lease_id=worker_lease_id,
            execution_method=execution_method.value,
            idempotency_key=idempotency_key,
            provider_supports_idempotency=provider_supports_idempotency,
            current_state="reserved",
            dispatch_state=DispatchState.NOT_DISPATCHED.value,
        )
        session.add(att)
        await session.flush()

        se = ApplicationSubmissionSideEffectModel(
            attempt_id=att.id,
            submission_intent_id=intent.id,
            action_type=f"submit_{execution_method.value}",
            classification="external_submission",
            target_url=intent.approved_destination_url,
            target_control_locator="final_submit_control",
            authorization_ref=grant_ref,
            payload_fingerprint=payload_fingerprint,
            outcome="attempted",
        )
        session.add(se)
        session.add(
            ApplicationSubmissionAttemptEventModel(
                attempt_id=att.id,
                submission_intent_id=intent.id,
                event_type="write_ahead_attempt_created",
                stage_label="write_ahead",
                details=f"Durably committed attempt #{attempt_number} before any external dispatch.",
            )
        )
        await session.flush()
        return att, se

    async def scan_page_for_prompt_injection(self, page: Page) -> list[str]:
        try:
            body_text = await page.evaluate("() => (document.body?.innerText || '').slice(0, 4000)")
        except Exception:
            return []
        res = prompt_injection_defense.scan_text(body_text)
        extra = [m.group(0) for p in EXTRA_COMPLETION_INJECTION_PATTERNS if (m := p.search(body_text))]
        return list(res.matched_patterns) + extra

    async def resolve_final_submit_locator(
        self,
        page: Page,
        preferred_selector: Optional[str] = None,
    ) -> Optional[str]:
        candidates = []
        if preferred_selector:
            candidates.append(preferred_selector)
        candidates.extend([
            "button[type='submit']",
            "input[type='submit']",
            "#final_submit",
            "#submit_btn",
            "#submit_application",
            "button:has-text('Submit Application')",
            "button:has-text('Submit')",
        ])
        for sel in candidates:
            try:
                loc = LocatorResolver.resolve(page, sel)
                cnt = await loc.count()
                if cnt == 1:
                    vis = await loc.first.is_visible()
                    if vis:
                        return sel
            except Exception:
                continue
        return None

    async def execute_controlled_submission(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        comp_sess: Optional[ApplicationCompletionSessionModel],
        attempt: ApplicationSubmissionAttemptModel,
        side_effect: ApplicationSubmissionSideEffectModel,
        actor_id: str,
        grant_refs: list[str],
        preferred_method: SubmissionExecutionMethod,
        provider_api_endpoint: Optional[str],
        target_submit_selector: Optional[str],
        override_html_fixture: Optional[str],
        simulate_timeout_after_dispatch: bool = False,
        simulate_timeout_before_dispatch: bool = False,
        simulate_crash_after_click: bool = False,
        simulate_rate_limit_http429: bool = False,
        capture_screenshot: bool = True,
    ) -> dict[str, Any]:
        """Executes single-dispatch submission ONLY after write-ahead commit and last-moment auth recheck."""
        # 1. Last-moment authorization, Emergency Stop, revoked grant & live policy recheck!
        auth_eval = await submission_authorization_gate.evaluate_submission_authority(
            session,
            intent=intent,
            actor_id=actor_id,
            grant_refs=grant_refs,
            require_legal_scope=False,
        )
        if not auth_eval["authorized"]:
            attempt.current_state = "failed_before_submission"
            side_effect.outcome = "blocked_at_last_moment"
            side_effect.finalized_at = datetime.now(UTC)
            await session.flush()
            raise SubmissionAuthorizationError(
                f"Last-moment authorization check failed before dispatch: {auth_eval['reason']}"
            )

        # Simulate timeout strictly BEFORE any external action is sent
        if simulate_timeout_before_dispatch:
            attempt.dispatch_state = DispatchState.NOT_DISPATCHED.value
            attempt.current_state = "definitively_not_submitted"
            side_effect.outcome = "failed_before_dispatch"
            side_effect.verification_evidence = "Simulated network/browser timeout before final request left client."
            side_effect.finalized_at = datetime.now(UTC)
            await session.flush()
            return {
                "dispatch_state": DispatchState.NOT_DISPATCHED,
                "timed_out_after_dispatch": False,
                "timed_out_before_dispatch": True,
                "crashed_after_click": False,
                "observed_url": intent.approved_destination_url,
                "http_status": None,
                "page_title": None,
                "page_text": "Timeout before submission request was sent.",
                "screenshot_path": None,
                "redirect_chain": [],
            }

        # 2. Official Provider API path if explicitly selected & supported
        if preferred_method == SubmissionExecutionMethod.OFFICIAL_PROVIDER_API and provider_api_endpoint:
            attempt.dispatch_state = DispatchState.DISPATCHED_AWAITING_OUTCOME.value
            attempt.dispatched_at = datetime.now(UTC)
            attempt.current_state = "awaiting_outcome"
            await session.commit()

            try:
                api_res = await provider_submission_adapter.execute_official_api_submit(
                    endpoint_url=provider_api_endpoint,
                    payload={
                        "applicant_profile_id": intent.applicant_profile_id,
                        "canonical_job_id": intent.canonical_job_id,
                        "dossier_version": intent.dossier_version,
                    },
                    idempotency_key=attempt.idempotency_key if attempt.provider_supports_idempotency else None,
                )
                if api_res["http_status"] == 429 or simulate_rate_limit_http429:
                    raise ProviderRateLimitError("Employer submission endpoint returned HTTP 429 rate limit.", retry_after_seconds=120)
                return {
                    "dispatch_state": DispatchState.RESPONSE_RECEIVED,
                    "timed_out_after_dispatch": False,
                    "timed_out_before_dispatch": False,
                    "crashed_after_click": False,
                    "observed_url": api_res["url"],
                    "http_status": api_res["http_status"],
                    "page_title": "API Response",
                    "page_text": str(api_res["text"]),
                    "api_body": api_res["body"],
                    "screenshot_path": None,
                    "redirect_chain": [api_res["url"]],
                }
            except ProviderRateLimitError:
                raise
            except httpx.TimeoutException:
                return {
                    "dispatch_state": DispatchState.DISPATCHED_AWAITING_OUTCOME,
                    "timed_out_after_dispatch": True,
                    "timed_out_before_dispatch": False,
                    "crashed_after_click": False,
                    "observed_url": provider_api_endpoint,
                    "http_status": None,
                    "page_title": None,
                    "page_text": "HTTP submission timed out after request dispatch; outcome uncertain.",
                    "screenshot_path": None,
                    "redirect_chain": [],
                }

        # 3. Browser UI / Accessibility Playwright Execution Path (Stage 16)
        b_sess_id = comp_sess.browser_session_id if comp_sess else None
        live = self.browser_service.session_manager.get_live_session(b_sess_id) if b_sess_id else None
        if not live:
            created = await self.browser_service.create_session(
                session,
                BrowserSessionCreateRequest(
                    profile_id=intent.applicant_profile_id,
                    browser_type=BrowserType.CHROMIUM,
                    is_headless=True,
                    metadata={"stage": "stage34_submission", "intent_id": intent.id},
                ),
            )
            b_sess_id = created.id
            attempt.browser_session_id = b_sess_id
            live = self.browser_service.session_manager.get_live_session(b_sess_id)
            if comp_sess:
                comp_sess.browser_session_id = b_sess_id

        page = live.get_active_page()
        if override_html_fixture is not None:
            await page.set_content(override_html_fixture)
        elif page.url == "about:blank" or not page.url.startswith("http"):
            await page.goto(intent.approved_destination_url, wait_until="domcontentloaded", timeout=15000)

        # Verify current live page origin and <form action> origin match intent origin
        live_url = page.url or intent.approved_destination_url
        if live_url.startswith("http"):
            p = urlparse(live_url)
            live_origin = f"{p.scheme}://{p.netloc}".lower()
            if live_origin != intent.portal_origin.lower():
                raise DestinationMismatchError(
                    f"Unexpected redirect to unapproved origin '{live_origin}' (expected '{intent.portal_origin}')."
                )
            try:
                form_actions = await page.evaluate(
                    "() => Array.from(document.querySelectorAll('form')).map(f => f.action || '')"
                )
                for act in form_actions or []:
                    if act and str(act).startswith("http"):
                        ap = urlparse(str(act))
                        act_origin = f"{ap.scheme}://{ap.netloc}".lower()
                        if act_origin != intent.portal_origin.lower():
                            raise DestinationMismatchError(
                                f"Form action points to unapproved origin '{act_origin}' (expected '{intent.portal_origin}')."
                            )
            except DestinationMismatchError:
                raise
            except Exception:
                pass

        # Check MFA / CAPTCHA wall without bypassing
        auth_state = await form_browser_session_manager.detect_portal_auth_state(page)
        if auth_state.value in ("captcha_blocked", "mfa_required", "login_required", "blocked_or_403"):
            return {
                "dispatch_state": DispatchState.NOT_DISPATCHED,
                "timed_out_after_dispatch": False,
                "timed_out_before_dispatch": False,
                "crashed_after_click": False,
                "auth_wall_state": auth_state.value,
                "observed_url": live_url,
                "http_status": 403 if auth_state.value == "blocked_or_403" else None,
                "page_title": await page.title(),
                "page_text": await page.evaluate("() => (document.body?.innerText || '').slice(0, 2000)"),
                "screenshot_path": None,
                "redirect_chain": [live_url],
            }

        # Scan untrusted page text for prompt injection
        injections = await self.scan_page_for_prompt_injection(page)

        submit_sel = await self.resolve_final_submit_locator(page, target_submit_selector)
        if not submit_sel:
            return {
                "dispatch_state": DispatchState.NOT_DISPATCHED,
                "timed_out_after_dispatch": False,
                "timed_out_before_dispatch": False,
                "crashed_after_click": False,
                "no_submit_control": True,
                "prompt_injections": injections,
                "observed_url": live_url,
                "http_status": None,
                "page_title": await page.title(),
                "page_text": "Valid final Submit control could not be uniquely verified.",
                "screenshot_path": None,
                "redirect_chain": [live_url],
            }

        # Update write-ahead ledger right BEFORE clicking Submit and commit!
        side_effect.target_control_locator = submit_sel
        attempt.dispatch_state = DispatchState.DISPATCHED_AWAITING_OUTCOME.value
        attempt.dispatched_at = datetime.now(UTC)
        attempt.current_state = "awaiting_outcome"
        session.add(
            ApplicationSubmissionAttemptEventModel(
                attempt_id=attempt.id,
                submission_intent_id=intent.id,
                event_type="final_submit_dispatching",
                stage_label="dispatch",
                details=f"Executing single authorized action via '{submit_sel}'.",
            )
        )
        await session.commit()

        # Execute SINGLE permitted click (never double-click!)
        http_status: Optional[int] = None
        redirect_chain: list[str] = [live_url]
        timed_out_after = False

        def _on_resp(resp):
            nonlocal http_status
            try:
                if resp.request.is_navigation_request() or resp.request.method in ("POST", "PUT", "GET"):
                    http_status = resp.status
            except Exception:
                pass

        page.on("response", _on_resp)
        try:
            resp = await self.browser_service.execute_action(
                session,
                b_sess_id or "",
                BrowserActionRequest(
                    action_type=BrowserActionType.CLICK,
                    target_locator=submit_sel,
                    parameters={},
                    timeout_ms=8000,
                ),
            )
            if resp.status != BrowserActionStatus.SUCCEEDED:
                timed_out_after = True

            # Allow brief settle for redirect/navigation/DOM acknowledgment without blind re-clicking
            try:
                await page.wait_for_load_state("domcontentloaded", timeout=3500)
            except PlaywrightTimeoutError:
                timed_out_after = True

            # Check simulated crash or network timeout AFTER click reached server
            if simulate_crash_after_click:
                await self.browser_service.close_session(session, b_sess_id or "")
                return {
                    "dispatch_state": DispatchState.DISPATCHED_AWAITING_OUTCOME,
                    "timed_out_after_dispatch": False,
                    "timed_out_before_dispatch": False,
                    "crashed_after_click": True,
                    "prompt_injections": injections,
                    "observed_url": live_url,
                    "http_status": http_status,
                    "page_title": None,
                    "page_text": "Browser process crashed immediately after final submit click.",
                    "screenshot_path": None,
                    "redirect_chain": redirect_chain,
                }

            if simulate_timeout_after_dispatch or timed_out_after:
                return {
                    "dispatch_state": DispatchState.DISPATCHED_AWAITING_OUTCOME,
                    "timed_out_after_dispatch": True,
                    "timed_out_before_dispatch": False,
                    "crashed_after_click": False,
                    "prompt_injections": injections,
                    "observed_url": page.url or live_url,
                    "http_status": http_status,
                    "page_title": await page.title(),
                    "page_text": "Request dispatched; network response timed out before confirmation could be verified.",
                    "screenshot_path": None,
                    "redirect_chain": redirect_chain,
                }

            final_url = page.url or live_url
            if final_url != live_url:
                redirect_chain.append(final_url)

            # Check unexpected rate-limit HTTP 429
            page_text = await page.evaluate("() => (document.body?.innerText || '').slice(0, 6000)")
            if simulate_rate_limit_http429 or http_status == 429 or "rate limit" in page_text.lower() or "too many requests" in page_text.lower():
                raise ProviderRateLimitError("Employer portal enforced rate limiting (HTTP 429).", retry_after_seconds=120)

            shot_path: Optional[str] = None
            if capture_screenshot:
                shot_dir = Path(settings.data_dir) / "artifacts" / "submission_confirmations"
                shot_dir.mkdir(parents=True, exist_ok=True)
                shot_file = shot_dir / f"{attempt.id}_post.png"
                try:
                    await page.screenshot(path=str(shot_file))
                    shot_path = str(shot_file)
                except Exception:
                    shot_path = None

            return {
                "dispatch_state": DispatchState.RESPONSE_RECEIVED,
                "timed_out_after_dispatch": False,
                "timed_out_before_dispatch": False,
                "crashed_after_click": False,
                "prompt_injections": injections,
                "observed_url": final_url,
                "http_status": http_status,
                "page_title": await page.title(),
                "page_text": page_text,
                "screenshot_path": shot_path,
                "redirect_chain": redirect_chain,
            }
        finally:
            try:
                page.remove_listener("response", _on_resp)
            except Exception:
                pass


controlled_submission_executor = ControlledSubmissionExecutor()

