"""Recruitment policy binding and hard constraint validation from Stage 25."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.recruitment.policy.service import recruitment_policy_service

logger = logging.getLogger("autonom.recruitment.applications.preparation.intake.policy")


class PolicyResolver:
    """Enforces career policies, employer blocklists, and standing rules from Stage 25."""

    async def check_policy(
        self,
        session: AsyncSession,
        company_name: str,
        job_data: dict[str, Any],
        strategy_id: Optional[str] = None,
    ) -> tuple[bool, Optional[str]]:
        """Validates job against Stage 25 hard policies.
        
        Returns (is_allowed, block_reason).
        """
        # 1. Check Stage 25 policy service
        try:
            profile = recruitment_policy_service.get_career_profile("default_profile")
            if profile and profile.employer_policies:
                blocked = [
                    e.lower() for e in profile.employer_policies.blocked_employers
                ]
                if company_name.lower() in blocked:
                    return False, f"Employer '{company_name}' is on the user's hard blocklist."

                if profile.employer_policies.strict_allowlist_mode:
                    allowed = [
                        e.lower() for e in profile.employer_policies.allowlisted_employers
                    ]
                    if company_name.lower() not in allowed:
                        return False, f"Employer '{company_name}' is not in strict allowlist."
        except Exception as ex:
            logger.debug(f"Stage 25 policy service check skipped: {ex}")

        # 2. Check strategy active rules if strategy_id given
        if strategy_id:
            try:
                strategy = recruitment_policy_service.get_strategy(strategy_id)
                if strategy and hasattr(strategy, "blocked_employers") and strategy.blocked_employers:
                    if any(company_name.lower() == b.lower() for b in strategy.blocked_employers):
                        return False, f"Employer '{company_name}' is blocked by strategy '{strategy.title}'."
            except Exception as ex:
                logger.debug(f"Strategy policy check skipped: {ex}")

        return True, None


policy_resolver = PolicyResolver()
