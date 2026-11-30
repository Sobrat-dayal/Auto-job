"""Domain exceptions for Stage 32 Application Form Intelligence Engine."""

from __future__ import annotations


class FormIntelligenceError(Exception):
    """Base domain exception for Application Form Intelligence."""


class InspectionNotFoundError(FormIntelligenceError):
    """Raised when an inspection session or run is not found."""


class FormSnapshotNotFoundError(FormIntelligenceError):
    """Raised when a form snapshot is not found."""


class FormFieldNotFoundError(FormIntelligenceError):
    """Raised when a form field or mapping record is not found."""


class PortalNotFoundError(FormIntelligenceError):
    """Raised when a portal registry entry is not found."""


class OriginSecurityBlockedError(FormIntelligenceError):
    """Raised when navigation targets an unapproved, SSRF, loopback (non-fixture), or malicious origin."""


class PortalAccessRestrictedError(FormIntelligenceError):
    """Raised when a portal requires auth/MFA/CAPTCHA or blocks access."""


class AuthorizationBlockedError(FormIntelligenceError):
    """Raised when Stage 14 or Stage 25 policies forbid inspecting the target portal."""


class EmergencyStopBlockedError(FormIntelligenceError):
    """Raised when Stage 14 Emergency Stop is active."""


class UnsafeSideEffectBlockedError(FormIntelligenceError):
    """Raised when an operation attempts a mutating, autosave, consent, or submit action in Stage 32."""


class SubmissionProhibitedError(UnsafeSideEffectBlockedError):
    """Raised explicitly if any caller tries to submit or fill forms in Stage 32."""


class FormLocatorStaleError(FormIntelligenceError):
    """Raised when a field locator or visual bounding box has become stale due to layout/DOM change."""


class AIOutputValidationError(FormIntelligenceError):
    """Raised when an AI-suggested classification or mapping fails deterministic provenance/safety checks."""


class InspectionCancelledError(FormIntelligenceError):
    """Raised when an inspection was cancelled cleanly."""
