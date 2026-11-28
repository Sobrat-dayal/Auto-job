"""Durable checkpoint persistence and state restoration for preparation tasks."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationPreparationCheckpointModel,
    ApplicationPreparationTaskModel,
)

logger = logging.getLogger("autonom.recruitment.applications.preparation.execution.checkpoints")


class CheckpointManager:
    """Manages durable state checkpoints for crash recovery and resume."""

    async def save_checkpoint(
        self,
        session: AsyncSession,
        task_id: str,
        step_name: str,
        state: dict[str, Any],
    ) -> ApplicationPreparationCheckpointModel:
        cp = ApplicationPreparationCheckpointModel(
            task_id=task_id,
            step_name=step_name,
            state_snapshot_json=state,
        )
        session.add(cp)
        await session.flush()

        # Update task's last checkpoint id
        task_stmt = select(ApplicationPreparationTaskModel).where(ApplicationPreparationTaskModel.id == task_id)
        res = await session.execute(task_stmt)
        task = res.scalar_one_or_none()
        if task:
            task.last_checkpoint_id = cp.id
            task.current_step_id = step_name
            await session.flush()

        return cp

    async def get_latest_checkpoint(
        self, session: AsyncSession, task_id: str
    ) -> Optional[ApplicationPreparationCheckpointModel]:
        stmt = (
            select(ApplicationPreparationCheckpointModel)
            .where(ApplicationPreparationCheckpointModel.task_id == task_id)
            .order_by(ApplicationPreparationCheckpointModel.created_at.desc())
        )
        res = await session.execute(stmt)
        return res.scalars().first()


checkpoint_manager = CheckpointManager()
