"""Strict Backend Submission Boundary Guard & Network Safeguards (Stage 33)."""

from __future__ import annotations

import logging
import re
from typing import Optional

from playwright.async_api import Page, Route

from app.recruitment.applications.completion.contracts import CompletionSideEffectType
from app.recruitment.applications.completion.errors import SubmissionBoundaryViolationError

logger = logging.getLogger("autonom.recruitment.applications.completion.security.submission_guard")


class SubmissionBoundaryGuard:
    """Enforces the non-negotiable Stage 33 invariant: NEVER execute final submission."""

    SUBMIT_TEXT_RE = re.compile(
        r"\b(submit(\s+my|\s+this|\s+your)?\s+application|submit|apply\s+now|finish\s+application|"
        r"complete\s+application|confirm\s*(and|&)\s*submit|send\s+application|finalize\s+application)\b",
        re.I,
    )
    AMBIGUOUS_NAV_RE = re.compile(
        r"\b(continue|proceed|next|save\s*(&|and)\s*continue|finish)\b",
        re.I,
    )
    SUBMIT_API_PATH_RE = re.compile(
        r"(/submit|/apply\b|/applications/confirm|/finalize-application)",
        re.I,
    )

    def assert_not_submission_control(
        self,
        *,
        control_text: str,
        button_type: Optional[str] = None,
        is_submission_control: bool = False,
        is_submission_boundary_step: bool = False,
        side_effect_type: Optional[CompletionSideEffectType] = None,
    ) -> None:
        if side_effect_type == CompletionSideEffectType.FINAL_SUBMISSION or is_submission_control:
            raise SubmissionBoundaryViolationError(
                f"SUBMISSION BOUNDARY GUARD: Blocked final submission control '{control_text}' in Stage 33."
            )
        txt = (control_text or "").strip()
        if self.SUBMIT_TEXT_RE.search(txt):
            raise SubmissionBoundaryViolationError(
                f"SUBMISSION BOUNDARY GUARD: Control text '{txt}' matches final submission semantics."
            )
        if (button_type or "").lower() == "submit" and is_submission_boundary_step:
            raise SubmissionBoundaryViolationError(
                f"SUBMISSION BOUNDARY GUARD: Refused submit button '{txt}' on terminal/review step."
            )

    def is_ambiguous_navigation(
        self,
        *,
        control_text: str,
        has_observed_next_step: bool,
        is_last_observed_step: bool,
        explicit_next_step_confirmed: bool,
        onclick_or_action: Optional[str] = None,
    ) -> tuple[bool, str]:
        """Determines whether a Continue/Proceed button carries ambiguous final submission risk."""
        txt = (control_text or "").strip()
        if self.SUBMIT_TEXT_RE.search(txt):
            return True, f"Button label '{txt}' explicitly indicates submission."
        if onclick_or_action and self.SUBMIT_API_PATH_RE.search(onclick_or_action):
            return True, f"Action target '{onclick_or_action}' appears to execute final submission."
        if self.AMBIGUOUS_NAV_RE.search(txt) and (is_last_observed_step or not explicit_next_step_confirmed):
            return (
                True,
                f"Button '{txt}' appears on an unconfirmed/terminal boundary and may finalize submission; user clarification required.",
            )
        if not has_observed_next_step and self.AMBIGUOUS_NAV_RE.search(txt) and not explicit_next_step_confirmed:
            return (
                True,
                f"Next destination after '{txt}' cannot be ruled non-submitting.",
            )
        return False, "Verified intermediate step navigation."

    async def install_browser_route_guard(self, page: Page, is_fixture_mode: bool = False) -> None:
        """Defense-in-depth Playwright network interceptor blocking unexpected external submission POSTs."""
        if getattr(page, "_stage33_route_guard_installed", False):
            return

        async def _abort_submit_route(route: Route) -> None:
            req = route.request
            if req.method.upper() in ("POST", "PUT", "PATCH") and self.SUBMIT_API_PATH_RE.search(req.url):
                logger.critical("Blocked suspected submission HTTP request in Stage 33: %s %s", req.method, req.url)
                await route.abort("blockedbyclient")
                return
            await route.continue_()

        try:
            await page.route("**/*", _abort_submit_route)
            setattr(page, "_stage33_route_guard_installed", True)
        except Exception as exc:
            logger.debug("Could not install browser route guard (non-fatal if closed/mocked): %s", exc)


submission_boundary_guard = SubmissionBoundaryGuard()
