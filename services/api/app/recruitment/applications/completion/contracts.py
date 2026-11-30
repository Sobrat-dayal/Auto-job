"""Typed contracts, enums, and Pydantic v2 schemas for Stage 33 Application Form Completion Engine."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    PortalAuthState,
    SensitiveQuestionCategory,
)


def utc_now() -> datetime:
    return datetime.now(UTC)


# =============================================================================
# Stage 33 State Machines & Classification Enums
# =============================================================================


class CompletionSessionState(StrEnum):
    """22 distinct Stage 33 completion states — NEVER includes Submitted (Stage 34)."""

    CREATED = "created"
    VALIDATING_INPUTS = "validating_inputs"
    VALIDATING_AUTHORIZATION = "validating_authorization"
    OPENING_PORTAL = "opening_portal"
    REVALIDATING_FORM = "revalidating_form"
    READY_TO_FILL = "ready_to_fill"
    FILLING_FIELDS = "filling_fields"
    UPLOADING_APPROVED_DOCUMENTS = "uploading_approved_documents"
    VALIDATING_CURRENT_STEP = "validating_current_step"
    NAVIGATING_AUTHORIZED_STEPS = "navigating_authorized_steps"
    WAITING_FOR_INFORMATION = "waiting_for_information"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    WAITING_FOR_BROWSER_INTERACTION = "waiting_for_browser_interaction"
    WAITING_FOR_AUTHENTICATION = "waiting_for_authentication"
    PAUSED = "paused"
    RECOVERING = "recovering"
    FORM_COMPLETED = "form_completed"
    PRE_SUBMISSION_VERIFICATION = "pre_submission_verification"
    READY_FOR_SUBMISSION_HANDOFF = "ready_for_submission_handoff"
    PARTIALLY_COMPLETED = "partially_completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    STALE = "stale"


class CompletionSideEffectType(StrEnum):
    """Exact 11 external/local side-effect classifications for Stage 33 actions."""

    LOCAL_READ = "local_read"
    LOCAL_COMPUTATION = "local_computation"
    BROWSER_LOCAL_INPUT = "browser_local_input"
    BROWSER_STATE_MUTATION = "browser_state_mutation"
    POSSIBLE_REMOTE_AUTOSAVE = "possible_remote_autosave"
    CONFIRMED_REMOTE_DRAFT_MUTATION = "confirmed_remote_draft_mutation"
    EXTERNAL_DOCUMENT_UPLOAD = "external_document_upload"
    LEGAL_ATTESTATION = "legal_attestation"
    CONSENT_ACTION = "consent_action"
    FINAL_SUBMISSION = "final_submission"
    UNKNOWN_EXTERNAL_EFFECT = "unknown_external_effect"


class FieldActionStatus(StrEnum):
    PENDING = "pending"
    VALIDATING = "validating"
    READY = "ready"
    EXECUTING = "executing"
    VERIFICATION_PENDING = "verification_pending"
    VERIFIED = "verified"
    PARTIALLY_VERIFIED = "partially_verified"
    REQUIRES_REVIEW = "requires_review"
    BLOCKED = "blocked"
    FAILED = "failed"
    OUTCOME_UNKNOWN = "outcome_unknown"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class ExecutionMethod(StrEnum):
    DOM_STRUCTURAL = "dom_structural"
    ACCESSIBILITY = "accessibility"
    VALIDATED_SELECTOR = "validated_selector"
    HYBRID = "hybrid"
    VISUAL_FALLBACK = "visual_fallback"


class VerificationOutcomeState(StrEnum):
    VERIFIED_EXACT = "verified_exact"
    VERIFIED_NORMALIZED_EQUIVALENT = "verified_normalized_equivalent"
    VISUALLY_SUPPORTED = "visually_supported"
    PARTIALLY_VERIFIED = "partially_verified"
    VALIDATION_FAILED = "validation_failed"
    UNEXPECTED_VALUE = "unexpected_value"
    UNKNOWN = "unknown"
    NOT_VERIFIABLE = "not_verifiable"


class UploadOutcomeState(StrEnum):
    PENDING = "pending"
    FILE_SELECTED_LOCALLY = "file_selected_locally"
    UPLOAD_STARTED = "upload_started"
    UPLOAD_COMPLETED_WHERE_CONFIRMED = "upload_completed_where_confirmed"
    UPLOAD_PENDING = "upload_pending"
    UPLOAD_FAILED = "upload_failed"
    OUTCOME_UNKNOWN = "outcome_unknown"
    BLOCKED = "blocked"


class SideEffectOutcome(StrEnum):
    ATTEMPTED = "attempted"
    COMPLETED = "completed"
    FAILED = "failed"
    OUTCOME_UNKNOWN = "outcome_unknown"


class PreSubmissionReadinessState(StrEnum):
    READY_FOR_STAGE34_REVIEW = "ready_for_stage34_review"
    COMPLETED_WITH_OUTSTANDING_REVIEW = "completed_with_outstanding_review"
    MISSING_INFORMATION = "missing_information"
    SENSITIVE_APPROVAL_REQUIRED = "sensitive_approval_required"
    VALIDATION_ERRORS = "validation_errors"
    UPLOAD_INCOMPLETE = "upload_incomplete"
    FORM_STRUCTURE_CHANGED = "form_structure_changed"
    DESTINATION_CHANGED = "destination_changed"
    JOB_UNAVAILABLE = "job_unavailable"
    AUTHORIZATION_EXPIRED = "authorization_expired"
    FORM_NOT_FULLY_OBSERVED = "form_not_fully_observed"
    EXTERNAL_STATE_UNCERTAIN = "external_state_uncertain"
    NOT_READY = "not_ready"


# =============================================================================
# Request / Command Contracts
# =============================================================================


class CompletionSessionCreateRequest(BaseModel):
    intent_id: str
    form_snapshot_id: Optional[str] = None
    dossier_id: Optional[str] = None
    execution_mode: str = Field(default="hybrid", description="hybrid, structural, or visual_assisted")
    is_fixture_mode: bool = False
    html_fixture_content: Optional[str] = None
    target_url: Optional[str] = None
    existing_browser_session_id: Optional[str] = None
    grant_refs: list[str] = Field(default_factory=list)
    override_applicant_profile: Optional[dict[str, Any]] = None


class CompletionStartRequest(BaseModel):
    step_key: Optional[str] = None
    allow_intermediate_navigation: bool = True
    allow_draft_save: bool = False
    simulate_upload_timeout_attachment: bool = False
    use_visual_fallback_for_custom: bool = True


class CompletionPauseRequest(BaseModel):
    reason: str = "User requested pause"


class CompletionResumeRequest(BaseModel):
    user_takeover_completed: bool = False
    recheck_auth: bool = True
    reconcile_unknown_outcomes: bool = True


class CompletionCancelRequest(BaseModel):
    reason: str = "User requested cancellation"


class CompletionRevalidateRequest(BaseModel):
    html_fixture_content: Optional[str] = None
    trigger_stage32_reinspection: bool = True


class ReviewResolveRequest(BaseModel):
    decision: str = Field(description="approve, reject, provide_value, decline_to_state, convert_document")
    approved_value: Optional[str] = None
    notes: Optional[str] = None
    grant_scope_fields: list[str] = Field(default_factory=list)
    expires_hours: int = 24


# =============================================================================
# Response Contracts
# =============================================================================


class CompletionFieldAttemptSchema(BaseModel):
    id: str
    attempt_number: int
    execution_method: ExecutionMethod
    locator_used: Optional[str] = None
    outcome: str
    duration_ms: float
    error_detail: Optional[str] = None
    started_at: datetime
    completed_at: datetime


class CompletionFieldVerificationSchema(BaseModel):
    id: str
    verification_method: str
    verification_state: VerificationOutcomeState
    expected_fingerprint: Optional[str] = None
    observed_redacted_preview: Optional[str] = None
    still_attached: bool = True
    visible_errors: list[str] = Field(default_factory=list)
    screenshot_ref: Optional[str] = None
    explanation: str
    verified_at: datetime


class CompletionFieldActionSchema(BaseModel):
    id: str
    session_id: str
    plan_step_id: Optional[str] = None
    form_step_key: str
    field_id: str
    field_key: str
    field_label: str
    control_type: str
    semantic_category: str
    capability_id: str
    value_source_system: str
    value_source_ref: Optional[str] = None
    data_classification: str
    redacted_value_preview: Optional[str] = None
    selected_locator: Optional[str] = None
    execution_method: ExecutionMethod
    side_effect_type: CompletionSideEffectType
    authorization_grant_ref: Optional[str] = None
    status: FieldActionStatus
    verification_state: VerificationOutcomeState
    error_message: Optional[str] = None
    requires_review: bool = False
    review_reason: Optional[str] = None
    attempts: list[CompletionFieldAttemptSchema] = Field(default_factory=list)
    verifications: list[CompletionFieldVerificationSchema] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CompletionAttachmentVerificationSchema(BaseModel):
    id: str
    upload_state: UploadOutcomeState
    observed_filename: Optional[str] = None
    portal_confirmation_text: Optional[str] = None
    portal_token_or_ref: Optional[str] = None
    visible_errors: list[str] = Field(default_factory=list)
    screenshot_ref: Optional[str] = None
    verified_at: datetime


class DocumentAttachmentRecordSchema(BaseModel):
    id: str
    session_id: str
    intent_id: str
    applicant_profile_id: str
    field_id: str
    document_type: str
    artifact_id: str
    artifact_version: str
    filename: str
    file_format: str
    mime_type: str
    file_size_bytes: int
    expected_sha256: Optional[str] = None
    actual_sha256: Optional[str] = None
    upload_status: UploadOutcomeState
    authorization_grant_ref: Optional[str] = None
    error_message: Optional[str] = None
    verifications: list[CompletionAttachmentVerificationSchema] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ExecutionPlanStepSchema(BaseModel):
    id: str
    step_order: int
    step_key: str
    field_id: Optional[str] = None
    action_category: str
    capability_id: str
    expected_control_type: str
    required_input_type: str
    preferred_method: ExecutionMethod
    fallback_method: Optional[ExecutionMethod] = None
    side_effect_type: CompletionSideEffectType
    preconditions: list[str] = Field(default_factory=list)
    postconditions: list[str] = Field(default_factory=list)
    retry_policy: dict[str, Any] = Field(default_factory=dict)
    verification_method: str
    status: str


class ExecutionPlanSchema(BaseModel):
    id: str
    session_id: str
    intent_id: str
    form_snapshot_id: str
    form_version: int
    plan_version: int
    idempotency_key: str
    total_steps: int
    status: str
    submission_excluded: bool = True
    steps: list[ExecutionPlanStepSchema] = Field(default_factory=list)
    created_at: datetime


class SideEffectLedgerRecordSchema(BaseModel):
    id: str
    session_id: str
    intent_id: str
    form_step_key: str
    field_id: Optional[str] = None
    action_type: str
    side_effect_classification: CompletionSideEffectType
    authorization_ref: Optional[str] = None
    input_fingerprint: str
    outcome: SideEffectOutcome
    verification_evidence: Optional[str] = None
    retry_state: str
    started_at: datetime
    ended_at: Optional[datetime] = None


class ValidationErrorRecordSchema(BaseModel):
    id: str
    session_id: str
    step_key: str
    field_id: Optional[str] = None
    error_category: str
    raw_error_message: str
    source: str
    is_correctable: bool
    correction_attempted: bool
    is_resolved: bool
    created_at: datetime


class CompletionCheckpointSchema(BaseModel):
    id: str
    session_id: str
    milestone_name: str
    sequence_index: int
    plan_version: int
    current_step_key: str
    form_schema_version: int
    completed_action_ids: list[str] = Field(default_factory=list)
    field_verifications: dict[str, str] = Field(default_factory=dict)
    attachment_states: dict[str, str] = Field(default_factory=dict)
    outstanding_reviews: list[str] = Field(default_factory=list)
    side_effect_refs: list[str] = Field(default_factory=list)
    state_hash: str
    created_at: datetime


class ReviewQueueItemSchema(BaseModel):
    id: str
    session_id: str
    intent_id: str
    field_action_id: Optional[str] = None
    field_id: Optional[str] = None
    review_type: str
    title: str
    details: str
    priority: str
    status: str
    requested_value_preview: Optional[str] = None
    reviewer_actor: Optional[str] = None
    resolution_notes: Optional[str] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime


class PreSubmissionCheckItemSchema(BaseModel):
    check_number: int
    check_key: str
    title: str
    passed: bool
    severity: str = "blocking"
    evidence_summary: str


class Stage34HandoffContract(BaseModel):
    """Typed Stage 34 handoff contract — Stage 34 must independently revalidate all state."""

    contract_version: str = "33.1.0"
    intent_id: str
    completion_session_id: str
    canonical_job_id: str
    canonical_job_version: str
    employer_id: Optional[str] = None
    approved_application_destination: str
    browser_session_ref: Optional[str] = None
    dossier_id: Optional[str] = None
    dossier_version: int = 1
    applicant_snapshot_version: str = "v1"
    form_snapshot_id: str
    form_version: int = 1
    current_form_step: str
    field_execution_results: list[dict[str, Any]] = Field(default_factory=list)
    field_verification_evidence: list[dict[str, Any]] = Field(default_factory=list)
    document_attachment_records: list[dict[str, Any]] = Field(default_factory=list)
    upload_verification_states: dict[str, str] = Field(default_factory=dict)
    screening_answer_refs: list[str] = Field(default_factory=list)
    sensitive_approval_decisions: list[dict[str, Any]] = Field(default_factory=list)
    legal_attestation_status: str = "pending_explicit_approval"
    form_validation_results: list[dict[str, Any]] = Field(default_factory=list)
    remaining_errors: list[str] = Field(default_factory=list)
    unknown_external_outcomes: list[str] = Field(default_factory=list)
    current_policy_version: str = "v1"
    current_authorization_state: str = "validated"
    submission_boundary_control: str = "LOCKED_NO_SUBMISSION_IN_STAGE33"
    pre_submission_report_id: str
    checkpoint_ref: Optional[str] = None
    side_effect_ledger_refs: list[str] = Field(default_factory=list)
    readiness_state: PreSubmissionReadinessState
    submitted_in_stage33: bool = False
    submission_confirmed: bool = False
    requires_live_revalidation_in_stage34: bool = True


class PreSubmissionReportSchema(BaseModel):
    id: str
    session_id: str
    intent_id: str
    dossier_version: int
    form_version: int
    current_portal_url: str
    current_step_key: str
    readiness_state: PreSubmissionReadinessState
    fields_verified_count: int
    fields_incomplete_count: int
    uploads_verified_count: int
    uploads_incomplete_count: int
    validation_errors_count: int
    outstanding_reviews_count: int
    unknown_outcomes_count: int
    submission_boundary_locked: bool = True
    submission_executed: bool = False
    checks: list[PreSubmissionCheckItemSchema] = Field(default_factory=list)
    stage34_handoff_contract: Stage34HandoffContract
    created_at: datetime


class CompletionSessionSchema(BaseModel):
    id: str
    intent_id: str
    owner_id: str
    applicant_profile_id: str
    applicant_snapshot_version: str
    dossier_id: Optional[str] = None
    dossier_version: int
    canonical_job_id: str
    canonical_job_version: str
    employer_id: Optional[str] = None
    employer_name: Optional[str] = None
    job_title: Optional[str] = None
    form_snapshot_id: str
    form_version: int
    portal_id: str
    portal_origin: str
    approved_destination_url: str
    current_url: str
    policy_version: str
    authorization_grant_refs: list[str] = Field(default_factory=list)
    browser_session_id: Optional[str] = None
    tab_id: Optional[str] = None
    active_plan_id: Optional[str] = None
    active_plan_version: int = 1
    current_step_key: str
    execution_mode: str
    state: CompletionSessionState
    auth_state: PortalAuthState
    is_fixture_mode: bool = False
    last_verified_observation_id: Optional[str] = None
    last_checkpoint_id: Optional[str] = None
    fields_filled_count: int = 0
    fields_verified_count: int = 0
    attachments_verified_count: int = 0
    pending_reviews_count: int = 0
    validation_errors_count: int = 0
    submission_boundary_locked: bool = True
    submitted_in_stage33: bool = False
    submission_confirmed: bool = False
    ready_for_stage34_handoff: bool = False
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CompletionOverviewStats(BaseModel):
    status: str = "operational"
    active_sessions: int = 0
    total_sessions: int = 0
    sessions_filling: int = 0
    sessions_partially_completed: int = 0
    sessions_paused: int = 0
    sessions_failed: int = 0
    ready_for_stage34_handoff_count: int = 0
    fields_verified_total: int = 0
    files_attached_confirmed_count: int = 0
    validation_errors_total: int = 0
    pending_sensitive_approvals: int = 0
    pending_reviews_count: int = 0
    submissions_executed_count: int = 0  # INVARIANT: Always 0 in Stage 33


class CompletionSettingsConfig(BaseModel):
    prefer_deterministic_dom: bool = True
    enable_visual_fallback: bool = True
    max_concurrent_completions: int = 2
    capture_verification_screenshots: bool = True
    redact_sensitive_values: bool = True
    allow_authorized_autosave: bool = True
    strict_submission_boundary_locked: bool = True


# Keep re-exported names referenced cleanly
_EXPORTED_TYPES = (ControlType, SensitiveQuestionCategory)
