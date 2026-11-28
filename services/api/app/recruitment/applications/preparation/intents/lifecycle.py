"""Lifecycle state machine for Application Intents."""

from __future__ import annotations

from typing import Set
from app.recruitment.applications.preparation.contracts import ApplicationIntentStatus
from app.recruitment.applications.preparation.errors import ApplicationPreparationError, UnauthorizedActionError


class IntentLifecycleManager:
    """Manages deterministic transitions for Application Intent states."""

    ALLOWED_TRANSITIONS: dict[ApplicationIntentStatus, Set[ApplicationIntentStatus]] = {
        ApplicationIntentStatus.CREATED: {
            ApplicationIntentStatus.VALIDATING,
            ApplicationIntentStatus.CANCELLED,
            ApplicationIntentStatus.FAILED,
        },
        ApplicationIntentStatus.VALIDATING: {
            ApplicationIntentStatus.AWAITING_INFORMATION,
            ApplicationIntentStatus.PREPARING_MATERIALS,
            ApplicationIntentStatus.PREPARING_DOSSIER,
            ApplicationIntentStatus.NEEDS_REVIEW,
            ApplicationIntentStatus.FAILED,
            ApplicationIntentStatus.CANCELLED,
        },
        ApplicationIntentStatus.AWAITING_INFORMATION: {
            ApplicationIntentStatus.VALIDATING,
            ApplicationIntentStatus.PREPARING_MATERIALS,
            ApplicationIntentStatus.CANCELLED,
        },
        ApplicationIntentStatus.PREPARING_MATERIALS: {
            ApplicationIntentStatus.PREPARING_DOSSIER,
            ApplicationIntentStatus.NEEDS_REVIEW,
            ApplicationIntentStatus.FAILED,
            ApplicationIntentStatus.CANCELLED,
        },
        ApplicationIntentStatus.PREPARING_DOSSIER: {
            ApplicationIntentStatus.EVALUATING_READINESS,
            ApplicationIntentStatus.NEEDS_REVIEW,
            ApplicationIntentStatus.FAILED,
            ApplicationIntentStatus.CANCELLED,
        },
        ApplicationIntentStatus.EVALUATING_READINESS: {
            ApplicationIntentStatus.READY_FOR_PLANNING,
            ApplicationIntentStatus.NEEDS_REVIEW,
            ApplicationIntentStatus.STALE,
            ApplicationIntentStatus.FAILED,
            ApplicationIntentStatus.CANCELLED,
        },
        ApplicationIntentStatus.NEEDS_REVIEW: {
            ApplicationIntentStatus.VALIDATING,
            ApplicationIntentStatus.READY_FOR_PLANNING,
            ApplicationIntentStatus.CANCELLED,
        },
        ApplicationIntentStatus.READY_FOR_PLANNING: {
            ApplicationIntentStatus.PLANNING,
            ApplicationIntentStatus.STALE,
            ApplicationIntentStatus.CANCELLED,
        },
        ApplicationIntentStatus.PLANNING: {
            ApplicationIntentStatus.PLAN_READY,
            ApplicationIntentStatus.FAILED,
            ApplicationIntentStatus.CANCELLED,
        },
        ApplicationIntentStatus.PLAN_READY: {
            ApplicationIntentStatus.APPROVED_FOR_AUTHORIZED_PREPARATION,
            ApplicationIntentStatus.PREPARATION_COMPLETED,
            ApplicationIntentStatus.STALE,
            ApplicationIntentStatus.CANCELLED,
        },
        ApplicationIntentStatus.APPROVED_FOR_AUTHORIZED_PREPARATION: {
            ApplicationIntentStatus.PREPARATION_COMPLETED,
            ApplicationIntentStatus.WAITING_FOR_FUTURE_EXECUTION_CAPABILITY,
            ApplicationIntentStatus.FAILED,
            ApplicationIntentStatus.CANCELLED,
        },
        ApplicationIntentStatus.PREPARATION_COMPLETED: {
            ApplicationIntentStatus.WAITING_FOR_FUTURE_EXECUTION_CAPABILITY,
            ApplicationIntentStatus.STALE,
            ApplicationIntentStatus.ARCHIVED,
        },
        ApplicationIntentStatus.WAITING_FOR_FUTURE_EXECUTION_CAPABILITY: {
            ApplicationIntentStatus.STALE,
            ApplicationIntentStatus.SUSPENDED,
            ApplicationIntentStatus.ARCHIVED,
        },
        ApplicationIntentStatus.STALE: {
            ApplicationIntentStatus.VALIDATING,
            ApplicationIntentStatus.CANCELLED,
            ApplicationIntentStatus.ARCHIVED,
        },
        ApplicationIntentStatus.SUSPENDED: {
            ApplicationIntentStatus.VALIDATING,
            ApplicationIntentStatus.CANCELLED,
            ApplicationIntentStatus.ARCHIVED,
        },
        ApplicationIntentStatus.CANCELLED: {
            ApplicationIntentStatus.ARCHIVED,
        },
        ApplicationIntentStatus.FAILED: {
            ApplicationIntentStatus.VALIDATING,
            ApplicationIntentStatus.CANCELLED,
            ApplicationIntentStatus.ARCHIVED,
        },
        ApplicationIntentStatus.ARCHIVED: set(),
    }

    @classmethod
    def validate_transition(
        cls, current_status: ApplicationIntentStatus, target_status: ApplicationIntentStatus
    ) -> bool:
        # STAGE 31 SAFETY INVARIANT: External submission states do not exist and are rejected
        target_val = target_status.value if hasattr(target_status, "value") else str(target_status)
        if target_val.lower() in ("submitted", "submitting", "application_submitted", "external_submission_complete"):
            raise UnauthorizedActionError(
                f"Invalid state '{target_status}': Stage 31 strictly prohibits external submission states."
            )

        allowed = cls.ALLOWED_TRANSITIONS.get(current_status, set())
        if target_status not in allowed:
            raise ApplicationPreparationError(
                f"Illegal intent state transition from '{current_status.value}' to '{target_status.value}'"
            )
        return True


intent_lifecycle_manager = IntentLifecycleManager()
