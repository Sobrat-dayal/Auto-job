"""Concurrency, resource reservations, and budget controller for Stage 31."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationIntentModel,
    ApplicationPreparationReservationModel,
    ApplicationPreparationSettingsModel,
)
from app.recruitment.applications.preparation.contracts import (
    ApplicationIntentStatus,
    ReservationResourceType,
    ReservationStatus,
)
from app.recruitment.applications.preparation.errors import ResourceLimitExceededError


class PreparationReservationManager:
    """Manages resource budgeting and concurrency reservations for application preparation."""

    async def get_or_create_settings(self, session: AsyncSession) -> ApplicationPreparationSettingsModel:
        stmt = select(ApplicationPreparationSettingsModel).where(ApplicationPreparationSettingsModel.id == "default")
        res = await session.execute(stmt)
        settings = res.scalar_one_or_none()
        if not settings:
            settings = ApplicationPreparationSettingsModel(id="default")
            session.add(settings)
            await session.flush()
        return settings

    async def check_and_reserve(
        self,
        session: AsyncSession,
        intent_id: str,
        resource_type: ReservationResourceType = ReservationResourceType.WORKER_SLOT,
        units: int = 1,
    ) -> ApplicationPreparationReservationModel:
        settings = await self.get_or_create_settings(session)

        # Check active preparations
        active_stmt = select(func.count(ApplicationIntentModel.id)).where(
            ApplicationIntentModel.status.in_([
                ApplicationIntentStatus.VALIDATING.value,
                ApplicationIntentStatus.PREPARING_MATERIALS.value,
                ApplicationIntentStatus.PREPARING_DOSSIER.value,
                ApplicationIntentStatus.PLANNING.value,
                ApplicationIntentStatus.APPROVED_FOR_AUTHORIZED_PREPARATION.value,
            ])
        )
        active_count = (await session.execute(active_stmt)).scalar() or 0
        if active_count >= settings.max_active_preparations:
            raise ResourceLimitExceededError(
                f"Active application preparation limit reached ({active_count}/{settings.max_active_preparations}). "
                "Wait for ongoing local preparation tasks to finish."
            )

        # Create reservation
        reservation = ApplicationPreparationReservationModel(
            intent_id=intent_id,
            resource_type=resource_type.value,
            units_reserved=units,
            status=ReservationStatus.ACTIVE.value,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
        session.add(reservation)
        await session.flush()
        return reservation

    async def release_reservation(self, session: AsyncSession, reservation_id: str) -> None:
        stmt = select(ApplicationPreparationReservationModel).where(
            ApplicationPreparationReservationModel.id == reservation_id
        )
        res = await session.execute(stmt)
        reservation = res.scalar_one_or_none()
        if reservation and reservation.status == ReservationStatus.ACTIVE.value:
            reservation.status = ReservationStatus.RELEASED.value
            await session.flush()


preparation_reservation_manager = PreparationReservationManager()
