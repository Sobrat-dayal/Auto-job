"""Typed exceptions for Stage 33 Application Form Completion Engine."""

from __future__ import annotations


class CompletionError(Exception):
    """Base exception for Stage 33 completion workflows."""


class SessionNotFoundError(CompletionError):
    """Raised when a completion session ID does not exist."""


class ReviewNotFoundError(CompletionError):
    """Raised when a review or sensitive approval ID does not exist."""


class AuthorizationBlockedError(CompletionError):
    """Raised when Stage 14 grant/approval, Stage 25 policy, or ownership checks block execution."""


class EmergencyStopBlockedError(CompletionError):
    """Raised when Stage 14 Emergency Stop is active (fail closed)."""


class SubmissionBoundaryViolationError(CompletionError):
    """Raised unconditionally whenever any component attempts final application submission."""


class OriginViolationError(CompletionError):
    """Raised when URL scheme, SSRF protection, host, or redirect validation fails."""


class SessionOwnershipError(CompletionError):
    """Raised on cross-profile access attempts or ownership mismatches."""


class DuplicateActiveSessionError(CompletionError):
    """Raised when another active worker lease owns the same intent or live session."""


class StaleFormStructureError(CompletionError):
    """Raised when live DOM/locators differ materially from Stage 32 snapshot."""


class UnsupportedFileTypeError(CompletionError):
    """Raised when a document file format is incompatible with the portal input."""


class DocumentIntegrityError(CompletionError):
    """Raised when an approved artifact is missing, empty, oversized, or fails SHA-256 verification."""


class UnsafeRetryBlockedError(CompletionError):
    """Raised when retrying an OutcomeUnknown external mutation without prior live reconciliation."""


class PortalAuthWallError(CompletionError):
    """Raised when CAPTCHA, MFA, login wall, or access restriction requires user takeover."""
