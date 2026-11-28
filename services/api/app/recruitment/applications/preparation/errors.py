"""Exceptions for Stage 31 Application Preparation & Workflow."""

class ApplicationPreparationError(Exception):
    """Base exception for all application preparation domain errors."""
    pass


class IntentNotFoundError(ApplicationPreparationError):
    """Raised when an application intent is not found."""
    pass


class IntentAlreadyExistsError(ApplicationPreparationError):
    """Raised when an active intent already exists for the applicant and canonical job."""
    pass


class DuplicateIntentPreventedError(ApplicationPreparationError):
    """Raised when attempting to create a duplicate intent."""
    pass


class PreflightFailedError(ApplicationPreparationError):
    """Raised when application preflight fails with blocking policy or eligibility constraints."""
    pass


class DossierNotFoundError(ApplicationPreparationError):
    """Raised when an application dossier is not found."""
    pass


class ArtifactIntegrityError(ApplicationPreparationError):
    """Raised when document file hash mismatch or missing local artifact occurs."""
    pass


class PlanValidationError(ApplicationPreparationError):
    """Raised when workflow plan contains cycles or missing step dependencies."""
    pass


class UnauthorizedActionError(ApplicationPreparationError):
    """Raised when an action violates authorization grants or attempts external submission."""
    pass


class CapabilityUnavailableError(ApplicationPreparationError):
    """Raised when a future-stage capability (Stages 32-35) is requested prematurely."""
    pass


class ResourceLimitExceededError(ApplicationPreparationError):
    """Raised when preparation concurrency or budget limits are exceeded."""
    pass


class EmergencyStopActiveError(ApplicationPreparationError):
    """Raised when Emergency Stop is triggered and blocks preparation execution."""
    pass
