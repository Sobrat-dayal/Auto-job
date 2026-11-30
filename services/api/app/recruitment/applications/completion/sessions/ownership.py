"""Cross-Profile Ownership Isolation and Per-Intent Concurrency Leases (Stage 33)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Optional

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApplicationCompletionWorkerLeaseModel
from app.recruitment.applications.completion.errors import (
    DuplicateActiveSessionError,
    SessionOwnershipError,
)

logger = logging.getLogger("autonom.recruitment.applications.completion.sessions.ownership")


class CompletionOwnershipManager:
    """Enforces applicant/profile ownership isolation and exclusive worker leases per intent."""

    def assert_actor_owns_intent(self, intent_owner_id: Optional[str], actor_id: str) -> None:
        if actor_id in ("system", "admin", "supervisor"):
            return
        if not intent_owner_id:
            return
        allowed = {intent_owner_id}
        if intent_owner_id == "default_user":
            allowed.add("autonom-desktop-local")
        if actor_id not in allowed:
            raise SessionOwnershipError(
                f"Cross-profile isolation violation: actor '{actor_id}' cannot access intent owned by '{intent_owner_id}'."
            )

    def assert_no_cross_profile_leakage(
        self,
        session_profile_id: str,
        artifact_or_answer_profile_id: Optional[str],
        context_label: str,
    ) -> None:
        if artifact_or_answer_profile_id and artifact_or_answer_profile_id != session_profile_id:
            raise SessionOwnershipError(
                f"Cross-profile leakage prevented in {context_label}: artifact belongs to "
                f"'{artifact_or_answer_profile_id}', not session applicant '{session_profile_id}'."
            )

    async def acquire_lease(
        self,
        session: AsyncSession,
        intent_id: str,
        session_id: str,
        owner_agent_id: str = "application_agent",
        browser_session_id: Optional[str] = None,
        max_concurrent: int = 4,
        ttl_seconds: int = 300,
    ) -> ApplicationCompletionWorkerLeaseModel:
        now = datetime.now(UTC)

        # Clean up expired leases automatically
        await session.execute(
            delete(ApplicationCompletionWorkerLeaseModel).where(
                ApplicationCompletionWorkerLeaseModel.expires_at <= now
            )
        )

        # Check active global concurrency limit
        active_count = (
            await session.execute(
                select(func.count(ApplicationCompletionWorkerLeaseModel.id)).where(
                    ApplicationCompletionWorkerLeaseModel.is_active.is_(True),
                    ApplicationCompletionWorkerLeaseModel.intent_id != intent_id,
                )
            )
        ).scalar() or 0
        if active_count >= max_concurrent:
            raise DuplicateActiveSessionError(
                f"Global completion concurrency limit reached ({active_count}/{max_concurrent} active sessions)."
            )

        # Check per-intent exclusive lease
        existing = (
            await session.execute(
                select(ApplicationCompletionWorkerLeaseModel).where(
                    ApplicationCompletionWorkerLeaseModel.intent_id == intent_id
                )
            )
        ).scalar_one_or_none()
        if existing and existing.is_active:
            if existing.session_id == session_id:
                existing.expires_at = now + timedelta(seconds=ttl_seconds)
                existing.owner_agent_id = owner_agent_id
                if browser_session_id:
                    existing.browser_session_id = browser_session_id
                await session.flush()
                return existing
            raise DuplicateActiveSessionError(
                f"Application intent '{intent_id}' already has an active completion lease owned by "
                f"session '{existing.session_id}' ({existing.owner_agent_id})."
            )

        if existing:
            await session.delete(existing)
            await session.flush()

        lease = ApplicationCompletionWorkerLeaseModel(
            intent_id=intent_id,
            session_id=session_id,
            owner_agent_id=owner_agent_id,
            browser_session_id=browser_session_id,
            is_active=True,
            acquired_at=now,
            expires_at=now + timedelta(seconds=ttl_seconds),
        )
        session.add(lease)
        await session.flush()
        return lease

    async def release_lease(self, session: AsyncSession, intent_id: str, session_id: str) -> None:
        await session.execute(
            delete(ApplicationCompletionWorkerLeaseModel).where(
                ApplicationCompletionWorkerLeaseModel.intent_id == intent_id,
                ApplicationCompletionWorkerLeaseModel.session_id == session_id,
            )
        )
        await session.flush()


completion_ownership_manager = CompletionOwnershipManager()
