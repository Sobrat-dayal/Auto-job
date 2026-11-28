"""Duplicate application risk detection and vacancy history analysis."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Application as ApplicationModel,
    JobDuplicateCandidateModel,
)

logger = logging.getLogger("autonom.recruitment.applications.preparation.intake.duplicate_risk")


class DuplicateRiskChecker:
    """Evaluates duplicate application risks across vacancies and historical records."""

    async def check_duplicate_risk(
        self,
        session: AsyncSession,
        applicant_profile_id: str,
        canonical_job_id: str,
    ) -> dict[str, Any]:
        # 1. Check if user already applied to this exact job in historical application store
        app_stmt = select(ApplicationModel).where(
            ApplicationModel.job_id == canonical_job_id,
            ApplicationModel.profile_id == applicant_profile_id,
        )
        app_res = await session.execute(app_stmt)
        existing_app = app_res.scalars().first()
        if existing_app:
            return {
                "has_risk": True,
                "risk_level": "high",
                "risk_type": "existing_application",
                "reason": f"An existing application record exists for this job with status '{existing_app.status}'.",
                "application_id": existing_app.id,
            }

        # 2. Check Stage 27 duplicate relationships
        dup_stmt = select(JobDuplicateCandidateModel).where(
            (JobDuplicateCandidateModel.left_job_id == canonical_job_id)
            | (JobDuplicateCandidateModel.right_job_id == canonical_job_id)
        )
        dup_res = await session.execute(dup_stmt)
        candidates = dup_res.scalars().all()

        possible_dups = []
        for cand in candidates:
            other_id = cand.right_job_id if cand.left_job_id == canonical_job_id else cand.left_job_id
            possible_dups.append(other_id)

        if possible_dups:
            return {
                "has_risk": True,
                "risk_level": "medium",
                "risk_type": "possible_duplicate_vacancy",
                "reason": f"Canonical job is linked to {len(possible_dups)} potential duplicate vacancies in Stage 27.",
                "related_job_ids": possible_dups,
            }

        return {
            "has_risk": False,
            "risk_level": "none",
            "risk_type": "no_known_risk",
            "reason": "No previous applications or unresolved duplicate clusters detected.",
        }


duplicate_risk_checker = DuplicateRiskChecker()
