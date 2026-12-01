"""Typed domain errors for Stage 35 Application Tracking & Outcome Intelligence."""

from __future__ import annotations


class TrackingError(Exception):
    """Base error for Stage 35 tracking engine."""

    status_code: int = 400
    error_code: str = "TRACKING_ERROR"

    def __init__(self, message: str, *, error_code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        if error_code:
            self.error_code = error_code
        if status_code:
            self.status_code = status_code


class TrackingNotFoundError(TrackingError):
    status_code = 404
    error_code = "TRACKING_NOT_FOUND"


class TrackingValidationError(TrackingError):
    status_code = 422
    error_code = "TRACKING_VALIDATION_ERROR"


class InvalidStateTransitionError(TrackingError):
    status_code = 409
    error_code = "INVALID_STATE_TRANSITION"


class DuplicateTrackingError(TrackingError):
    status_code = 409
    error_code = "DUPLICATE_TRACKING_RECORD"


class FollowUpProhibitedError(TrackingError):
    status_code = 409
    error_code = "FOLLOW_UP_PROHIBITED"


class PortalMonitoringBlockedError(TrackingError):
    status_code = 423
    error_code = "PORTAL_MONITORING_BLOCKED"


class TrackingOwnershipError(TrackingError):
    status_code = 403
    error_code = "TRACKING_OWNERSHIP_DENIED"


class EmergencyStopActiveError(TrackingError):
    status_code = 423
    error_code = "EMERGENCY_STOP_ACTIVE"
