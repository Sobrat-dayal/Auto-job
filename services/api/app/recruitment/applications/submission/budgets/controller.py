"""Transactional Daily, Weekly, Per-Employer & Per-Platform Submission Budget Controller (Stage 34)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationSubmissionBudgetReservationModel,
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionSettingsModel,
)
from app.recruitment.applications.submission.contracts import (
    SubmissionBudgetSnapshotSchema,
)
from app.recruitment.applications.submission.errors import BudgetExhaustedError


class SubmissionBudgetController:
    """Enforces daily, weekly, per-employer & rate limits conservatively retaining OutcomeUnknown slots."""

    CONSUMING_STATES = ("reserved", "confirmed", "outcome_unknown")

    async def get_settings(self, session: AsyncSession) -> ApplicationSubmissionSettingsModel:
        rec = (
            await session.execute(
                select(ApplicationSubmissionSettingsModel).where(
                    ApplicationSubmissionSettingsModel.id == "default"
                )
            )
        ).scalar_one_or_none()
        if not rec:
            rec = ApplicationSubmissionSettingsModel(id="default")
            session.add(rec)
            await session.flush()
        return rec

    async def update_settings(
        self,
        session: AsyncSession,
        updates: dict[str, Any],
    ) -> ApplicationSubmissionSettingsModel:
        rec = await self.get_settings(session)
        for key, val in updates.items():
            if hasattr(rec, key):
                setattr(rec, key, val.value if hasattr(val, "value") else val)
        await session.flush()
        return rec

    async def get_snapshot(
        self,
        session: AsyncSession,
        applicant_profile_id: Optional[str] = None,
    ) -> SubmissionBudgetSnapshotSchema:
        cfg = await self.get_settings(session)
        now = datetime.now(UTC)
        day_ago = now - timedelta(hours=24)
        week_ago = now - timedelta(days=7)

        base_filter = [
            ApplicationSubmissionBudgetReservationModel.status.in_(self.CONSUMING_STATES),
        ]
        if applicant_profile_id:
            base_filter.append(
                ApplicationSubmissionBudgetReservationModel.applicant_profile_id == applicant_profile_id
            )

        rows = (
            await session.execute(
                select(ApplicationSubmissionBudgetReservationModel).where(*base_filter)
            )
        ).scalars().all()

        daily_reserved = 0
        daily_confirmed = 0
        weekly_confirmed = 0
        unknown_holding = 0
        emp_counts: dict[str, int] = {}
        plat_counts: dict[str, int] = {}

        for r in rows:
            ts = r.reserved_at.replace(tzinfo=UTC) if r.reserved_at.tzinfo is None else r.reserved_at
            in_day = ts >= day_ago
            in_week = ts >= week_ago

            if r.status == "reserved":
                if in_day:
                    daily_reserved += 1
            elif r.status == "confirmed":
                if in_day:
                    daily_confirmed += 1
                if in_week:
                    weekly_confirmed += 1
            elif r.status == "outcome_unknown":
                unknown_holding += 1
                if in_day:
                    daily_reserved += 1
                if in_week:
                    weekly_confirmed += 1

            if in_day:
                ek = r.employer_key.lower()
                pk = r.platform_key.lower()
                emp_counts[ek] = emp_counts.get(ek, 0) + 1
                plat_counts[pk] = plat_counts.get(pk, 0) + 1

        daily_used = daily_reserved + daily_confirmed
        return SubmissionBudgetSnapshotSchema(
            daily_limit=cfg.max_daily_submissions,
            daily_confirmed=daily_confirmed,
            daily_reserved=daily_reserved,
            daily_remaining=max(0, cfg.max_daily_submissions - daily_used),
            weekly_limit=cfg.max_weekly_submissions,
            weekly_confirmed=weekly_confirmed,
            weekly_remaining=max(0, cfg.max_weekly_submissions - weekly_confirmed),
            employer_limit=cfg.max_per_employer_period,
            platform_limit=cfg.max_per_platform_period,
            unknown_outcomes_holding_budget=unknown_holding,
            employer_counts=emp_counts,
            platform_counts=plat_counts,
            active_reservations_count=daily_reserved,
        )

    async def check_rate_limit_cooldown(
        self,
        session: AsyncSession,
        platform_key: str,
    ) -> Optional[datetime]:
        now = datetime.now(UTC)
        rows = (
            await session.execute(
                select(ApplicationSubmissionBudgetReservationModel).where(
                    ApplicationSubmissionBudgetReservationModel.platform_key == platform_key.lower(),
                    ApplicationSubmissionBudgetReservationModel.cooldown_until.is_not(None),
                )
            )
        ).scalars().all()
        for r in rows:
            if r.cooldown_until:
                cu = r.cooldown_until.replace(tzinfo=UTC) if r.cooldown_until.tzinfo is None else r.cooldown_until
                if cu > now:
                    return cu
        return None

    async def reserve_slot(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        raise_on_exhausted: bool = True,
    ) -> Optional[ApplicationSubmissionBudgetReservationModel]:
        cfg = await self.get_settings(session)
        emp_key = (intent.employer_name or intent.employer_id or "unknown_employer").strip().lower()
        plat_key = (intent.portal_id or "portal_generic_html").strip().lower()

        cooldown = await self.check_rate_limit_cooldown(session, plat_key)
        if cooldown:
            msg = f"Provider '{plat_key}' is in active rate-limit cooldown until {cooldown.isoformat()}."
            if raise_on_exhausted:
                raise BudgetExhaustedError(msg)
            return None

        snap = await self.get_snapshot(session, intent.applicant_profile_id)
        if snap.daily_remaining <= 0:
            msg = f"Daily submission budget exhausted ({cfg.max_daily_submissions}/day)."
            if raise_on_exhausted:
                raise BudgetExhaustedError(msg)
            return None
        if snap.weekly_remaining <= 0:
            msg = f"Weekly submission budget exhausted ({cfg.max_weekly_submissions}/week)."
            if raise_on_exhausted:
                raise BudgetExhaustedError(msg)
            return None
        if snap.employer_counts.get(emp_key, 0) >= cfg.max_per_employer_period:
            msg = f"Per-employer submission limit reached for '{intent.employer_name}' (max {cfg.max_per_employer_period})."
            if raise_on_exhausted:
                raise BudgetExhaustedError(msg)
            return None
        if snap.platform_counts.get(plat_key, 0) >= cfg.max_per_platform_period:
            msg = f"Per-platform submission limit reached for '{plat_key}' (max {cfg.max_per_platform_period})."
            if raise_on_exhausted:
                raise BudgetExhaustedError(msg)
            return None

        res = ApplicationSubmissionBudgetReservationModel(
            submission_intent_id=intent.id,
            applicant_profile_id=intent.applicant_profile_id,
            career_strategy_id=intent.career_strategy_id,
            employer_key=emp_key,
            platform_key=plat_key,
            status="reserved",
        )
        session.add(res)
        await session.flush()
        return res

    async def settle_slot(
        self,
        session: AsyncSession,
        reservation: Optional[ApplicationSubmissionBudgetReservationModel],
        *,
        status: str,
        attempt_id: Optional[str] = None,
        cooldown_seconds: Optional[int] = None,
    ) -> None:
        if not reservation:
            return
        if attempt_id:
            reservation.attempt_id = attempt_id
        # OutcomeUnknown MUST keep budget reserved rather than releasing!
        reservation.status = status
        reservation.settled_at = datetime.now(UTC)
        if cooldown_seconds and cooldown_seconds > 0:
            reservation.cooldown_until = datetime.now(UTC) + timedelta(seconds=cooldown_seconds)
        await session.flush()


submission_budget_controller = SubmissionBudgetController()

