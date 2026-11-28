"""Resolves and validates Stage 30 opportunities for application preparation intake."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    CanonicalJobModel,
    RecruitmentOpportunityQueueModel,
)
from app.recruitment.applications.preparation.contracts import PreflightResultStatus
from app.recruitment.applications.preparation.errors import ApplicationPreparationError

logger = logging.getLogger("autonom.recruitment.applications.preparation.intake.opportunity")


class OpportunityResolver:
    """Consumes and validates opportunities from Stage 30 queue."""

    async def resolve_queue_item(
        self, session: AsyncSession, queue_entry_id: str
    ) -> dict[str, Any]:
        stmt = select(RecruitmentOpportunityQueueModel).where(
            RecruitmentOpportunityQueueModel.id == queue_entry_id
        )
        res = await session.execute(stmt)
        entry = res.scalar_one_or_none()
        if not entry:
            raise ApplicationPreparationError(f"Opportunity queue entry '{queue_entry_id}' not found.")

        # Resolve associated canonical job
        job_stmt = select(CanonicalJobModel).where(CanonicalJobModel.id == entry.canonical_job_id)
        job_res = await session.execute(job_stmt)
        job = job_res.scalar_one_or_none()

        is_closed = job.status in ("closed", "expired", "archived") if job else False

        return {
            "queue_entry_id": entry.id,
            "canonical_job_id": entry.canonical_job_id,
            "job_title": entry.job_title,
            "company_name": entry.company,
            "priority": entry.priority,
            "queue_status": entry.queue_status,
            "eligibility_state": entry.eligibility_state,
            "policy_state": entry.policy_state,
            "job_availability": "closed" if is_closed else entry.job_availability,
            "is_closed": is_closed,
            "deadline": entry.deadline,
            "match_evaluation_id": getattr(entry, "match_evaluation_id", None),
        }


opportunity_resolver = OpportunityResolver()
