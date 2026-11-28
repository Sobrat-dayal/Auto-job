"""Registry and persistence manager for Application Intents."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import (
    ApplicationIntentJobLinkModel,
    ApplicationIntentModel,
    ApplicationIntentStrategyLinkModel,
    ApplicationIntentVersionModel,
    ApplicationPreparationAuditEventModel,
    CanonicalJobModel,
)
from app.recruitment.applications.preparation.contracts import (
    ApplicationIntentStatus,
    IntentCreateRequest,
    IntentResponse,
    PreparationMode,
)
from app.recruitment.applications.preparation.errors import (
    IntentNotFoundError,
)
from app.recruitment.applications.preparation.intents.lifecycle import intent_lifecycle_manager

logger = logging.getLogger("autonom.recruitment.applications.preparation.intents.registry")


class IntentRegistry:
    """Provides transactional persistence and identity uniqueness for Application Intents."""

    async def get_by_id(
        self, session: AsyncSession, intent_id: str
    ) -> Optional[ApplicationIntentModel]:
        stmt = (
            select(ApplicationIntentModel)
            .where(ApplicationIntentModel.id == intent_id)
            .options(
                joinedload(ApplicationIntentModel.versions),
                joinedload(ApplicationIntentModel.strategy_links),
                joinedload(ApplicationIntentModel.tasks),
                joinedload(ApplicationIntentModel.dossiers),
                joinedload(ApplicationIntentModel.plans),
                joinedload(ApplicationIntentModel.approvals),
            )
        )
        res = await session.execute(stmt)
        return res.unique().scalar_one_or_none()

    async def find_active_intent(
        self, session: AsyncSession, applicant_profile_id: str, canonical_job_id: str
    ) -> Optional[ApplicationIntentModel]:
        stmt = (
            select(ApplicationIntentModel)
            .where(
                ApplicationIntentModel.applicant_profile_id == applicant_profile_id,
                ApplicationIntentModel.canonical_job_id == canonical_job_id,
                ApplicationIntentModel.status.not_in([
                    ApplicationIntentStatus.CANCELLED.value,
                    ApplicationIntentStatus.FAILED.value,
                    ApplicationIntentStatus.ARCHIVED.value,
                ]),
            )
            .options(
                joinedload(ApplicationIntentModel.strategy_links),
            )
        )
        res = await session.execute(stmt)
        return res.unique().scalar_one_or_none()

    async def create_or_reuse_intent(
        self, session: AsyncSession, owner_id: str, req: IntentCreateRequest
    ) -> tuple[ApplicationIntentModel, bool]:
        """Creates an intent or safely reuses an existing active intent for the same job.
        
        Enforces cross-strategy duplicate protection and idempotency.
        """
        # 1. Check existing active intent for this applicant & canonical job
        existing = await self.find_active_intent(
            session, req.applicant_profile_id, req.canonical_job_id
        )
        if existing:
            # Cross-strategy protection: if different career_strategy_id, add strategy link
            if req.career_strategy_id:
                link_exists = any(
                    sl.career_strategy_id == req.career_strategy_id
                    for sl in (existing.strategy_links or [])
                )
                if not link_exists:
                    new_link = ApplicationIntentStrategyLinkModel(
                        intent_id=existing.id,
                        career_strategy_id=req.career_strategy_id,
                        priority_score=1.0,
                    )
                    session.add(new_link)
                    await session.flush()
            return existing, False

        # 2. Verify canonical job exists and get its version
        job_stmt = select(CanonicalJobModel).where(CanonicalJobModel.id == req.canonical_job_id)
        job_res = await session.execute(job_stmt)
        job = job_res.scalar_one_or_none()
        job_version = f"v{job.version}" if job else "v1"

        idempotency_key = (
            req.idempotency_key
            or f"intent:{req.applicant_profile_id}:{req.canonical_job_id}"
        )

        # 3. Create fresh intent
        intent = ApplicationIntentModel(
            owner_id=owner_id,
            applicant_profile_id=req.applicant_profile_id,
            applicant_snapshot_version="v1",
            canonical_job_id=req.canonical_job_id,
            canonical_job_version=job_version,
            career_strategy_id=req.career_strategy_id,
            policy_version="v1",
            opportunity_queue_ref=req.opportunity_queue_ref,
            preparation_mode=req.preparation_mode.value,
            status=ApplicationIntentStatus.CREATED.value,
            idempotency_key=idempotency_key,
            version=1,
        )
        session.add(intent)
        await session.flush()

        # Add initial version
        version_rec = ApplicationIntentVersionModel(
            intent_id=intent.id,
            version_number=1,
            status=intent.status,
            snapshot_json={"mode": intent.preparation_mode, "job_id": intent.canonical_job_id},
            change_summary="Initial intent created",
            actor=owner_id,
        )
        session.add(version_rec)

        # Add primary job link
        job_link = ApplicationIntentJobLinkModel(
            intent_id=intent.id,
            canonical_job_id=req.canonical_job_id,
            relationship_type="primary",
        )
        session.add(job_link)

        # Add strategy link if provided
        if req.career_strategy_id:
            strat_link = ApplicationIntentStrategyLinkModel(
                intent_id=intent.id,
                career_strategy_id=req.career_strategy_id,
                priority_score=1.0,
            )
            session.add(strat_link)

        # Audit
        audit = ApplicationPreparationAuditEventModel(
            intent_id=intent.id,
            action="intent_created",
            actor=owner_id,
            details_json={"canonical_job_id": req.canonical_job_id, "mode": req.preparation_mode.value},
        )
        session.add(audit)
        await session.flush()

        return intent, True

    async def transition_status(
        self,
        session: AsyncSession,
        intent: ApplicationIntentModel,
        target_status: ApplicationIntentStatus,
        actor: str = "system",
        reason: Optional[str] = None,
    ) -> ApplicationIntentModel:
        current_status = ApplicationIntentStatus(intent.status)
        intent_lifecycle_manager.validate_transition(current_status, target_status)

        intent.status = target_status.value
        intent.version += 1
        if reason:
            if target_status == ApplicationIntentStatus.CANCELLED:
                intent.cancellation_reason = reason
            elif target_status == ApplicationIntentStatus.FAILED:
                intent.failure_reason = reason

        version_rec = ApplicationIntentVersionModel(
            intent_id=intent.id,
            version_number=intent.version,
            status=intent.status,
            snapshot_json={"status": intent.status, "reason": reason},
            change_summary=f"Transitioned from {current_status.value} to {target_status.value}",
            actor=actor,
        )
        session.add(version_rec)

        audit = ApplicationPreparationAuditEventModel(
            intent_id=intent.id,
            action="intent_status_changed",
            actor=actor,
            details_json={"from": current_status.value, "to": target_status.value, "reason": reason},
        )
        session.add(audit)
        await session.flush()
        return intent

    async def list_intents(
        self,
        session: AsyncSession,
        owner_id: Optional[str] = None,
        applicant_profile_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ApplicationIntentModel], int]:
        stmt = select(ApplicationIntentModel)
        if owner_id:
            stmt = stmt.where(ApplicationIntentModel.owner_id == owner_id)
        if applicant_profile_id:
            stmt = stmt.where(ApplicationIntentModel.applicant_profile_id == applicant_profile_id)
        if status:
            stmt = stmt.where(ApplicationIntentModel.status == status)

        stmt = stmt.order_by(ApplicationIntentModel.created_at.desc())
        res = await session.execute(stmt.offset(offset).limit(limit))
        items = list(res.scalars().all())

        count_stmt = select(ApplicationIntentModel)
        if owner_id:
            count_stmt = count_stmt.where(ApplicationIntentModel.owner_id == owner_id)
        if applicant_profile_id:
            count_stmt = count_stmt.where(ApplicationIntentModel.applicant_profile_id == applicant_profile_id)
        if status:
            count_stmt = count_stmt.where(ApplicationIntentModel.status == status)
        all_res = await session.execute(count_stmt)
        total = len(list(all_res.scalars().all()))

        return items, total

    def to_contract(self, model: ApplicationIntentModel) -> IntentResponse:
        return IntentResponse(
            id=model.id,
            owner_id=model.owner_id,
            applicant_profile_id=model.applicant_profile_id,
            applicant_snapshot_version=model.applicant_snapshot_version,
            canonical_job_id=model.canonical_job_id,
            canonical_job_version=model.canonical_job_version,
            career_strategy_id=model.career_strategy_id,
            policy_version=model.policy_version,
            opportunity_queue_ref=model.opportunity_queue_ref,
            job_intelligence_version=model.job_intelligence_version,
            match_evaluation_id=model.match_evaluation_id,
            recruitment_cycle_ref=model.recruitment_cycle_ref,
            preparation_mode=PreparationMode(model.preparation_mode),
            status=ApplicationIntentStatus(model.status),
            active_dossier_id=model.active_dossier_id,
            active_plan_id=model.active_plan_id,
            idempotency_key=model.idempotency_key,
            cancellation_reason=model.cancellation_reason,
            failure_reason=model.failure_reason,
            version=model.version,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


intent_registry = IntentRegistry()
