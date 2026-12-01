"""Atomic SQLite Submission Reservations, Worker Leases & Recovery Checkpoints (Stage 34)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionRecoveryCheckpointModel,
    ApplicationSubmissionReservationModel,
    ApplicationSubmissionWorkerLeaseModel,
)
from app.recruitment.applications.submission.errors import ReservationConflictError


class SubmissionReservationManager:
    """Acquires atomic SQLite unique locks & worker leases so competing agents never double-submit."""

    async def acquire_atomic_reservation(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        authorization_ref: str,
        worker_id: str = "application_agent",
        ttl_seconds: int = 300,
    ) -> ApplicationSubmissionReservationModel:
        now = datetime.now(UTC)

        # Clean up strictly expired, non-submitted reservations safely before checking uniqueness
        expired = (
            await session.execute(
                select(ApplicationSubmissionReservationModel).where(
                    ApplicationSubmissionReservationModel.duplicate_protection_key
                    == intent.duplicate_protection_key,
                    ApplicationSubmissionReservationModel.status == "active",
                    ApplicationSubmissionReservationModel.expires_at <= now,
                )
            )
        ).scalars().all()
        for row in expired:
            await session.delete(row)
        await session.flush()

        # Check active reservation conflict cleanly
        existing = (
            await session.execute(
                select(ApplicationSubmissionReservationModel).where(
                    ApplicationSubmissionReservationModel.duplicate_protection_key
                    == intent.duplicate_protection_key,
                    ApplicationSubmissionReservationModel.status == "active",
                )
            )
        ).scalar_one_or_none()
        if existing:
            raise ReservationConflictError(
                f"Concurrent submission blocked: active reservation '{existing.id}' already owns "
                f"key '{intent.duplicate_protection_key}' (worker '{existing.worker_id}')."
            )

        res = ApplicationSubmissionReservationModel(
            submission_intent_id=intent.id,
            applicant_profile_id=intent.applicant_profile_id,
            canonical_job_id=intent.canonical_job_id,
            recruitment_cycle_ref=intent.recruitment_cycle_ref,
            duplicate_protection_key=intent.duplicate_protection_key,
            worker_id=worker_id,
            lease_token=f"lease_{uuid4().hex[:12]}",
            authorization_ref=authorization_ref,
            status="active",
            expires_at=now + timedelta(seconds=ttl_seconds),
        )
        session.add(res)
        try:
            await session.flush()
        except IntegrityError as exc:
            await session.rollback()
            raise ReservationConflictError(
                f"Atomic SQLite constraint blocked concurrent submission reservation for '{intent.duplicate_protection_key}'."
            ) from exc

        intent.active_reservation_id = res.id
        await session.flush()
        return res

    async def release_or_finalize_reservation(
        self,
        session: AsyncSession,
        reservation_id: Optional[str],
        *,
        final_status: str = "released",
        attempt_id: Optional[str] = None,
    ) -> None:
        if not reservation_id:
            return
        res = (
            await session.execute(
                select(ApplicationSubmissionReservationModel).where(
                    ApplicationSubmissionReservationModel.id == reservation_id
                )
            )
        ).scalar_one_or_none()
        if not res:
            return
        if attempt_id:
            res.attempt_id = attempt_id
        # Retain non-reusable unique key when confirmed_submitted or outcome_unknown; release only when definitively not dispatched!
        if final_status == "released":
            await session.delete(res)
        else:
            res.status = final_status
            res.released_at = datetime.now(UTC)
        await session.flush()

    async def acquire_worker_lease(
        self,
        session: AsyncSession,
        *,
        submission_intent_id: str,
        owner_agent_id: str = "application_agent",
        attempt_id: Optional[str] = None,
        max_concurrent: int = 2,
        ttl_seconds: int = 180,
    ) -> ApplicationSubmissionWorkerLeaseModel:
        now = datetime.now(UTC)
        await session.execute(
            delete(ApplicationSubmissionWorkerLeaseModel).where(
                ApplicationSubmissionWorkerLeaseModel.expires_at <= now
            )
        )

        active_other = (
            await session.execute(
                select(func.count(ApplicationSubmissionWorkerLeaseModel.id)).where(
                    ApplicationSubmissionWorkerLeaseModel.is_active.is_(True),
                    ApplicationSubmissionWorkerLeaseModel.submission_intent_id != submission_intent_id,
                )
            )
        ).scalar() or 0
        if active_other >= max_concurrent:
            raise ReservationConflictError(
                f"Global concurrent submission limit reached ({active_other}/{max_concurrent} active)."
            )

        existing = (
            await session.execute(
                select(ApplicationSubmissionWorkerLeaseModel).where(
                    ApplicationSubmissionWorkerLeaseModel.submission_intent_id == submission_intent_id
                )
            )
        ).scalar_one_or_none()
        if existing and existing.is_active:
            raise ReservationConflictError(
                f"Submission intent '{submission_intent_id}' already locked by worker '{existing.owner_agent_id}'."
            )
        if existing:
            await session.delete(existing)
            await session.flush()

        lease = ApplicationSubmissionWorkerLeaseModel(
            submission_intent_id=submission_intent_id,
            attempt_id=attempt_id,
            owner_agent_id=owner_agent_id,
            is_active=True,
            acquired_at=now,
            expires_at=now + timedelta(seconds=ttl_seconds),
        )
        session.add(lease)
        try:
            await session.flush()
        except IntegrityError as exc:
            await session.rollback()
            raise ReservationConflictError(
                f"Competing worker acquired submission lease for '{submission_intent_id}'."
            ) from exc
        return lease

    async def release_worker_lease(
        self, session: AsyncSession, submission_intent_id: str
    ) -> None:
        await session.execute(
            delete(ApplicationSubmissionWorkerLeaseModel).where(
                ApplicationSubmissionWorkerLeaseModel.submission_intent_id == submission_intent_id
            )
        )
        await session.flush()

    async def save_checkpoint(
        self,
        session: AsyncSession,
        *,
        submission_intent_id: str,
        attempt_id: Optional[str],
        milestone_name: str,
        submission_state: str,
        dispatch_state: str,
        sequence_index: Optional[int] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> ApplicationSubmissionRecoveryCheckpointModel:
        if sequence_index is None:
            existing_cnt = (
                await session.execute(
                    select(func.count(ApplicationSubmissionRecoveryCheckpointModel.id)).where(
                        ApplicationSubmissionRecoveryCheckpointModel.submission_intent_id == submission_intent_id
                    )
                )
            ).scalar() or 0
            sequence_index = int(existing_cnt) + 1
        payload = {
            "submission_intent_id": submission_intent_id,
            "attempt_id": attempt_id,
            "milestone": milestone_name,
            "sequence_index": sequence_index,
            "submission_state": submission_state,
            "dispatch_state": dispatch_state,
        }
        shash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        chk = ApplicationSubmissionRecoveryCheckpointModel(
            submission_intent_id=submission_intent_id,
            attempt_id=attempt_id,
            milestone_name=milestone_name,
            sequence_index=sequence_index,
            submission_state=submission_state,
            dispatch_state=dispatch_state,
            state_hash=shash,
            metadata_json=metadata or {},
        )
        session.add(chk)
        await session.flush()
        return chk


submission_reservation_manager = SubmissionReservationManager()

