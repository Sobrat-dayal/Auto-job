"""Typed domain exceptions for Stage 34 Application Submission Engine."""

from __future__ import annotations


class SubmissionError(Exception):
    """Base exception for Stage 34 submission engine."""

    def __init__(self, message: str, code: str = "submission_error", http_status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.http_status = http_status


class IntentNotFoundError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="submission_intent_not_found", http_status=404)


class AttemptNotFoundError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="submission_attempt_not_found", http_status=404)


class ApprovalNotFoundError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="submission_approval_not_found", http_status=404)


class ReconciliationNotFoundError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="reconciliation_case_not_found", http_status=404)


class SubmissionOwnershipError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="submission_ownership_violation", http_status=403)


class EmergencyStopSubmissionError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="emergency_stop_active", http_status=423)


class SubmissionAuthorizationError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="submission_authorization_blocked", http_status=403)


class PreflightFailedError(SubmissionError):
    def __init__(self, message: str, outcome: str = "failed") -> None:
        super().__init__(message, code=f"preflight_{outcome}", http_status=409)


class DuplicateSubmissionError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="duplicate_submission_blocked", http_status=409)


class ReservationConflictError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="submission_reservation_conflict", http_status=409)


class BudgetExhaustedError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="submission_budget_exhausted", http_status=429)


class ProviderRateLimitError(SubmissionError):
    def __init__(self, message: str, retry_after_seconds: int = 60) -> None:
        super().__init__(message, code="provider_rate_limited", http_status=429)
        self.retry_after_seconds = retry_after_seconds


class DestinationMismatchError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="destination_origin_mismatch", http_status=409)


class JobUnavailableError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="canonical_job_unavailable", http_status=409)


class UnsafeRetrySubmissionError(SubmissionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="unsafe_retry_blocked", http_status=409)
