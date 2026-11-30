"""Event type definitions and constants for the AUTONOM event bus."""


class EventType:
    # System events
    SYSTEM_STARTED = "system.started"
    SYSTEM_STOPPING = "system.stopping"
    SERVICE_HEALTH_CHANGED = "service.health_changed"

    # Worker events
    WORKER_STARTED = "worker.started"
    WORKER_STOPPED = "worker.stopped"

    # Task lifecycle events
    TASK_CREATED = "task.created"
    TASK_QUEUED = "task.queued"
    TASK_STARTED = "task.started"
    TASK_PROGRESS = "task.progress"
    TASK_COMPLETED = "task.completed"
    TASK_FAILED = "task.failed"
    TASK_CANCELLED = "task.cancelled"

    # Stage 33 Application Completion events
    APPLICATION_COMPLETION_SESSION_CREATED = "application.completion.session_created"
    APPLICATION_COMPLETION_SESSION_STARTED = "application.completion.session_started"
    APPLICATION_COMPLETION_AUTHORIZATION_VALIDATED = "application.completion.authorization_validated"
    APPLICATION_COMPLETION_FORM_REVALIDATED = "application.completion.form_revalidated"
    APPLICATION_COMPLETION_FIELD_STARTED = "application.completion.field_started"
    APPLICATION_COMPLETION_FIELD_VERIFIED = "application.completion.field_verified"
    APPLICATION_COMPLETION_FIELD_FAILED = "application.completion.field_failed"
    APPLICATION_COMPLETION_ATTACHMENT_STARTED = "application.completion.attachment_started"
    APPLICATION_COMPLETION_ATTACHMENT_VERIFIED = "application.completion.attachment_verified"
    APPLICATION_COMPLETION_ATTACHMENT_FAILED = "application.completion.attachment_failed"
    APPLICATION_COMPLETION_CONDITIONAL_BRANCH_CHANGED = "application.completion.conditional_branch_changed"
    APPLICATION_COMPLETION_STEP_COMPLETED = "application.completion.step_completed"
    APPLICATION_COMPLETION_REVIEW_REQUIRED = "application.completion.review_required"
    APPLICATION_COMPLETION_VALIDATION_FAILED = "application.completion.validation_failed"
    APPLICATION_COMPLETION_CHECKPOINT_CREATED = "application.completion.checkpoint_created"
    APPLICATION_COMPLETION_RECOVERY_STARTED = "application.completion.recovery_started"
    APPLICATION_COMPLETION_RECOVERY_COMPLETED = "application.completion.recovery_completed"
    APPLICATION_COMPLETION_PRE_SUBMISSION_STARTED = "application.completion.pre_submission_started"
    APPLICATION_COMPLETION_PRE_SUBMISSION_READY = "application.completion.pre_submission_ready"
    APPLICATION_COMPLETION_SESSION_PAUSED = "application.completion.session_paused"
    APPLICATION_COMPLETION_SESSION_CANCELLED = "application.completion.session_cancelled"
    APPLICATION_COMPLETION_SESSION_FAILED = "application.completion.session_failed"
    APPLICATION_COMPLETION_EMERGENCY_STOP = "application.completion.emergency_stop"
