"""Durable Completion Session Registry and Versioning Engine (Stage 33)."""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationCompletionAuditEventModel,
    ApplicationCompletionSessionModel,
    ApplicationCompletionSessionVersionModel,
)
from app.recruitment.applications.completion.contracts import CompletionSessionState

logger = logging.getLogger("autonom.recruitment.applications.completion.sessions.registry")


class CompletionSessionRegistry:
    """Manages persistence and immutable state transitions of Stage 33 completion sessions."""

    async def get_by_id(
        self, session: AsyncSession, completion_session_id: str
    ) -> Optional[ApplicationCompletionSessionModel]:
        stmt = select(ApplicationCompletionSessionModel).where(
            ApplicationCompletionSessionModel.id == completion_session_id
        )
        res = await session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_sessions(
        self,
        session: AsyncSession,
        intent_id: Optional[str] = None,
        state: Optional[str] = None,
        limit: int = 100,
    ) -> list[ApplicationCompletionSessionModel]:
        stmt = select(ApplicationCompletionSessionModel)
        if intent_id:
            stmt = stmt.where(ApplicationCompletionSessionModel.intent_id == intent_id)
        if state:
            stmt = stmt.where(ApplicationCompletionSessionModel.state == state)
        stmt = stmt.order_by(desc(ApplicationCompletionSessionModel.updated_at)).limit(limit)
        res = await session.execute(stmt)
        return list(res.scalars().all())

    async def create_session(
        self,
        session: AsyncSession,
        *,
        intent_id: str,
        owner_id: str,
        applicant_profile_id: str,
        applicant_snapshot_version: str,
        dossier_id: Optional[str],
        dossier_version: int,
        canonical_job_id: str,
        canonical_job_version: str,
        employer_id: Optional[str],
        employer_name: Optional[str],
        job_title: Optional[str],
        form_inspection_id: Optional[str],
        form_snapshot_id: str,
        form_version: int,
        portal_id: str,
        portal_origin: str,
        approved_destination_url: str,
        policy_version: str,
        authorization_grant_refs: list[str],
        execution_mode: str,
        is_fixture_mode: bool,
        browser_session_id: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> ApplicationCompletionSessionModel:
        rec = ApplicationCompletionSessionModel(
            intent_id=intent_id,
            owner_id=owner_id,
            applicant_profile_id=applicant_profile_id,
            applicant_snapshot_version=applicant_snapshot_version,
            dossier_id=dossier_id,
            dossier_version=dossier_version,
            canonical_job_id=canonical_job_id,
            canonical_job_version=canonical_job_version,
            employer_id=employer_id,
            employer_name=employer_name,
            job_title=job_title,
            form_inspection_id=form_inspection_id,
            form_snapshot_id=form_snapshot_id,
            form_version=form_version,
            portal_id=portal_id,
            portal_origin=portal_origin,
            approved_destination_url=approved_destination_url,
            current_url=approved_destination_url,
            policy_version=policy_version,
            authorization_grant_refs_json=authorization_grant_refs,
            execution_mode=execution_mode,
            state=CompletionSessionState.CREATED.value,
            is_fixture_mode=is_fixture_mode,
            browser_session_id=browser_session_id,
            submission_boundary_locked=True,
            submitted_in_stage33=False,
            submission_confirmed=False,
            ready_for_stage34_handoff=False,
            metadata_json=metadata or {},
        )
        session.add(rec)
        await session.flush()

        ver = ApplicationCompletionSessionVersionModel(
            session_id=rec.id,
            version_number=1,
            state=rec.state,
            dossier_version=dossier_version,
            form_version=form_version,
            policy_version=policy_version,
            change_summary="Initial Stage 33 completion session created.",
            actor=owner_id,
        )
        session.add(ver)
        await session.flush()
        return rec

    async def transition_state(
        self,
        session: AsyncSession,
        rec: ApplicationCompletionSessionModel,
        new_state: CompletionSessionState,
        reason: str,
        actor: str = "system",
        error_message: Optional[str] = None,
    ) -> None:
        if new_state.value == "submitted":
            raise ValueError("SECURITY INVARIANT: Stage 33 cannot transition a completion session to Submitted.")

        rec.state = new_state.value
        if error_message is not None:
            rec.error_message = error_message
        rec.submitted_in_stage33 = False
        rec.submission_confirmed = False
        rec.submission_boundary_locked = True

        max_ver = (
            await session.execute(
                select(func.max(ApplicationCompletionSessionVersionModel.version_number)).where(
                    ApplicationCompletionSessionVersionModel.session_id == rec.id
                )
            )
        ).scalar() or 0
        session.add(
            ApplicationCompletionSessionVersionModel(
                session_id=rec.id,
                version_number=max_ver + 1,
                state=new_state.value,
                dossier_version=rec.dossier_version,
                form_version=rec.form_version,
                policy_version=rec.policy_version,
                change_summary=reason,
                actor=actor,
            )
        )
        session.add(
            ApplicationCompletionAuditEventModel(
                session_id=rec.id,
                intent_id=rec.intent_id,
                event_type=f"session.state.{new_state.value}",
                actor=actor,
                severity="warning" if new_state in (CompletionSessionState.FAILED, CompletionSessionState.PAUSED) else "info",
                message=reason,
                details_json={"state": new_state.value},
            )
        )
        await session.flush()


completion_session_registry = CompletionSessionRegistry()
