"""Contracts and Pydantic schemas for Stage 31 Application Preparation & Workflow."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


# =============================================================================
# Enums
# =============================================================================

class ApplicationIntentStatus(str, Enum):
    CREATED = "created"
    VALIDATING = "validating"
    AWAITING_INFORMATION = "awaiting_information"
    PREPARING_MATERIALS = "preparing_materials"
    PREPARING_DOSSIER = "preparing_dossier"
    EVALUATING_READINESS = "evaluating_readiness"
    NEEDS_REVIEW = "needs_review"
    READY_FOR_PLANNING = "ready_for_planning"
    PLANNING = "planning"
    PLAN_READY = "plan_ready"
    APPROVED_FOR_AUTHORIZED_PREPARATION = "approved_for_authorized_preparation"
    PREPARATION_COMPLETED = "preparation_completed"
    WAITING_FOR_FUTURE_EXECUTION_CAPABILITY = "waiting_for_future_execution_capability"
    STALE = "stale"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"
    FAILED = "failed"
    ARCHIVED = "archived"


class PreparationMode(str, Enum):
    AUTONOMOUS = "autonomous"
    SUPERVISED = "supervised"
    MANUAL = "manual"


class PreflightResultStatus(str, Enum):
    PASSED = "passed"
    PASSED_WITH_WARNINGS = "passed_with_warnings"
    REQUIRES_REVIEW = "requires_review"
    MISSING_INFORMATION = "missing_information"
    BLOCKED_BY_POLICY = "blocked_by_policy"
    BLOCKED_BY_AUTHORIZATION = "blocked_by_authorization"
    BLOCKED_BY_EXISTING_APPLICATION = "blocked_by_existing_application"
    JOB_UNAVAILABLE = "job_unavailable"
    SOURCE_UNCERTAIN = "source_uncertain"
    FAILED = "failed"


class DocumentType(str, Enum):
    RESUME = "resume"
    COVER_LETTER = "cover_letter"
    PORTFOLIO = "portfolio"
    TRANSCRIPT = "transcript"
    CERTIFICATION = "certification"
    OTHER = "other"


class PrivacyClassification(str, Enum):
    PUBLIC_PROFESSIONAL = "public_professional"
    APPLICANT_PRIVATE = "applicant_private"
    SENSITIVE = "sensitive"
    RESTRICTED = "restricted"


class DocumentApprovalState(str, Enum):
    APPROVED = "approved"
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    REJECTED = "rejected"


class DocumentValidationStatus(str, Enum):
    VALID = "valid"
    MISSING = "missing"
    CORRUPT = "corrupt"
    SIZE_EXCEEDED = "size_exceeded"


class AnswerReadinessState(str, Enum):
    APPROVED_REUSABLE = "approved_reusable"
    DRAFT_AVAILABLE = "draft_available"
    REQUIRES_REVIEW = "requires_review"
    MISSING_FACT = "missing_fact"
    CONFLICTED = "conflicted"
    RESTRICTED = "restricted"
    NOT_APPLICABLE = "not_applicable"
    UNKNOWN_QUESTION = "unknown_question"


class AnswerSensitivityCategory(str, Enum):
    WORK_AUTH = "work_auth"
    LEGAL_ATTESTATION = "legal_attestation"
    DISABILITY = "disability"
    VETERAN = "veteran"
    DEMOGRAPHIC = "demographic"
    BACKGROUND_CHECK = "background_check"


class DossierStatus(str, Enum):
    DRAFT = "draft"
    COMPLETE = "complete"
    APPROVED = "approved"
    STALE = "stale"
    EXPORTED = "exported"


class RequirementType(str, Enum):
    DOCUMENT = "document"
    SCREENING_QUESTION = "screening_question"
    QUALIFICATION = "qualification"
    WORK_AUTH = "work_auth"
    LEGAL_ATTESTATION = "legal_attestation"


class RequirementFulfillmentStatus(str, Enum):
    FULFILLED = "fulfilled"
    PENDING = "pending"
    MISSING = "missing"
    REVIEW_REQUIRED = "review_required"
    BLOCKED = "blocked"


class ReadinessState(str, Enum):
    READY_FOR_LOCAL_PREPARATION = "ready_for_local_preparation"
    PREPARATION_IN_PROGRESS = "preparation_in_progress"
    PREPARED = "prepared"
    PREPARED_WITH_OUTSTANDING_REVIEWS = "prepared_with_outstanding_reviews"
    NEEDS_INFORMATION = "needs_information"
    NEEDS_DOCUMENT_APPROVAL = "needs_document_approval"
    NEEDS_SENSITIVE_DECISION = "needs_sensitive_decision"
    NEEDS_AUTHORIZATION = "needs_authorization"
    BLOCKED_BY_POLICY = "blocked_by_policy"
    BLOCKED_BY_EXISTING_APPLICATION = "blocked_by_existing_application"
    JOB_CLOSED = "job_closed"
    SOURCE_UNCERTAIN = "source_uncertain"
    STALE = "stale"
    FAILED = "failed"


class ReadinessCategory(str, Enum):
    APPLICANT_DATA = "applicant_data"
    JOB_IDENTITY = "job_identity"
    JOB_AVAILABILITY = "job_availability"
    ELIGIBILITY = "eligibility"
    REQUIRED_DOCUMENTS = "required_documents"
    ANSWER_READINESS = "answer_readiness"
    SENSITIVE_DECISIONS = "sensitive_decisions"
    POLICY_COMPLIANCE = "policy_compliance"
    PREPARATION_AUTHORIZATION = "preparation_authorization"
    FUTURE_CAPABILITIES = "future_capabilities"


class ReadinessCheckStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    UNKNOWN = "unknown"


class WorkflowPlanStatus(str, Enum):
    DRAFT = "draft"
    VALIDATING = "validating"
    PLAN_READY = "plan_ready"
    LOCALLY_EXECUTING = "locally_executing"
    LOCAL_PREPARATION_COMPLETED = "local_preparation_completed"
    WAITING_FOR_FUTURE_CAPABILITY = "waiting_for_future_capability"
    PAUSED = "paused"
    STALE = "stale"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepCapabilityAvailability(str, Enum):
    IMPLEMENTED = "implemented"
    FUTURE_STAGE = "future_stage"
    UNAVAILABLE = "unavailable"
    DISABLED = "disabled"


class SideEffectClass(str, Enum):
    READ_ONLY = "read_only"
    LOCAL_COMPUTATION = "local_computation"
    LOCAL_ARTIFACT_WRITE = "local_artifact_write"
    LOCAL_STATE_MUTATION = "local_state_mutation"
    EXTERNAL_READ = "external_read"
    EXTERNAL_DRAFT_MUTATION = "external_draft_mutation"
    EXTERNAL_UPLOAD = "external_upload"
    EXTERNAL_SUBMISSION = "external_submission"
    EXTERNAL_COMMUNICATION = "external_communication"
    SENSITIVE_ATTESTATION = "sensitive_attestation"


class WorkflowStepStatus(str, Enum):
    PENDING = "pending"
    READY = "ready"
    EXECUTING = "executing"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"
    BLOCKED_ON_FUTURE_STAGE = "blocked_on_future_stage"


class ApprovalGateType(str, Enum):
    RESUME_APPROVAL = "resume_approval"
    COVER_LETTER_APPROVAL = "cover_letter_approval"
    FACT_CONFIRMATION = "fact_confirmation"
    MISSING_INFO = "missing_info"
    SENSITIVE_DECISION = "sensitive_decision"
    DESTINATION_VERIFICATION = "destination_verification"
    POLICY_EXCEPTION = "policy_exception"
    FUTURE_UPLOAD_GATE = "future_upload_gate"
    FUTURE_SUBMISSION_GATE = "future_submission_gate"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    EXPIRED = "expired"
    REVOKED = "revoked"


class ErrorCategory(str, Enum):
    TRANSIENT = "transient"
    PERMANENT = "permanent"
    AUTHORIZATION_REQUIRED = "authorization_required"
    INPUT_CHANGED = "input_changed"
    MISSING_ARTIFACT = "missing_artifact"
    POLICY_BLOCKED = "policy_blocked"
    RESOURCE_UNAVAILABLE = "resource_unavailable"
    FUTURE_CAPABILITY_UNAVAILABLE = "future_capability_unavailable"
    UNKNOWN_OUTCOME = "unknown_outcome"


class ReservationResourceType(str, Enum):
    WORKER_SLOT = "worker_slot"
    DOCUMENT_GENERATION = "document_generation"
    AI_TOKENS = "ai_tokens"
    STORAGE = "storage"


class ReservationStatus(str, Enum):
    ACTIVE = "active"
    RELEASED = "released"


# =============================================================================
# Request / Response Schemas
# =============================================================================

class IntentCreateRequest(BaseModel):
    applicant_profile_id: str
    canonical_job_id: str
    career_strategy_id: Optional[str] = None
    opportunity_queue_ref: Optional[str] = None
    preparation_mode: PreparationMode = PreparationMode.AUTONOMOUS
    idempotency_key: Optional[str] = None


class IntentUpdateRequest(BaseModel):
    preparation_mode: Optional[PreparationMode] = None
    career_strategy_id: Optional[str] = None
    cancellation_reason: Optional[str] = None


class IntentResponse(BaseModel):
    id: str
    owner_id: str
    applicant_profile_id: str
    applicant_snapshot_version: str
    canonical_job_id: str
    canonical_job_version: str
    career_strategy_id: Optional[str] = None
    policy_version: str
    opportunity_queue_ref: Optional[str] = None
    job_intelligence_version: Optional[str] = None
    match_evaluation_id: Optional[str] = None
    recruitment_cycle_ref: Optional[str] = None
    preparation_mode: PreparationMode
    status: ApplicationIntentStatus
    active_dossier_id: Optional[str] = None
    active_plan_id: Optional[str] = None
    idempotency_key: str
    cancellation_reason: Optional[str] = None
    failure_reason: Optional[str] = None
    version: int
    created_at: datetime
    updated_at: datetime


class PreflightCheckItem(BaseModel):
    check_name: str
    status: ReadinessCheckStatus
    category: ReadinessCategory
    message: str
    evidence_source: Optional[str] = None
    is_blocking: bool = False


class PreflightReport(BaseModel):
    id: str
    intent_id: str
    overall_result: PreflightResultStatus
    summary: str
    checks: list[PreflightCheckItem] = Field(default_factory=list)
    blocking_reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime


class DocumentManifestItem(BaseModel):
    id: str
    manifest_id: str
    document_type: DocumentType
    artifact_id: Optional[str] = None
    artifact_version: Optional[str] = None
    artifact_path: Optional[str] = None
    filename: str
    format: str
    content_hash: Optional[str] = None
    file_size_bytes: Optional[int] = None
    is_required: bool = True
    privacy_classification: PrivacyClassification = PrivacyClassification.APPLICANT_PRIVATE
    approval_state: DocumentApprovalState = DocumentApprovalState.APPROVED
    future_upload_authorized: bool = False  # STAGE 31 SAFETY INVARIANT
    validation_status: DocumentValidationStatus = DocumentValidationStatus.VALID
    validation_message: Optional[str] = None
    created_at: datetime


class DocumentManifestResponse(BaseModel):
    id: str
    dossier_id: str
    total_documents: int
    is_complete: bool
    has_missing_mandatory: bool
    items: list[DocumentManifestItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AnswerManifestItem(BaseModel):
    id: str
    manifest_id: str
    question_key: str
    question_text: str
    answer_text: Optional[str] = None
    answer_source: str = "profile"
    provenance_reference: Optional[str] = None
    readiness_state: AnswerReadinessState = AnswerReadinessState.APPROVED_REUSABLE
    is_sensitive: bool = False
    sensitivity_category: Optional[AnswerSensitivityCategory] = None
    approval_status: str = "approved"
    confidence_score: float = 1.0
    created_at: datetime


class AnswerManifestResponse(BaseModel):
    id: str
    dossier_id: str
    total_answers: int
    has_unresolved_sensitive: bool
    has_missing_facts: bool
    items: list[AnswerManifestItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class DossierRequirementItem(BaseModel):
    id: str
    dossier_id: str
    requirement_type: RequirementType
    title: str
    description: Optional[str] = None
    is_mandatory: bool = True
    fulfillment_status: RequirementFulfillmentStatus = RequirementFulfillmentStatus.PENDING
    evidence_reference: Optional[str] = None
    created_at: datetime


class DossierResponse(BaseModel):
    id: str
    intent_id: str
    version_number: int
    status: DossierStatus
    applicant_snapshot_ref: dict[str, Any] = Field(default_factory=dict)
    canonical_job_ref: dict[str, Any] = Field(default_factory=dict)
    destination_url: Optional[str] = None
    is_destination_verified: bool = False
    selected_resume_id: Optional[str] = None
    selected_resume_version: Optional[str] = None
    selected_resume_hash: Optional[str] = None
    selected_cover_letter_id: Optional[str] = None
    selected_cover_letter_version: Optional[str] = None
    portfolio_links: list[dict[str, Any]] = Field(default_factory=list)
    export_path: Optional[str] = None
    is_stale: bool = False
    stale_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ReadinessCheckItem(BaseModel):
    id: str
    category: ReadinessCategory
    status: ReadinessCheckStatus
    title: str
    message: str
    evidence_source: Optional[str] = None
    resolution_hint: Optional[str] = None


class ReadinessEvaluationResponse(BaseModel):
    id: str
    intent_id: str
    readiness_state: ReadinessState
    local_preparation_ready: bool
    dossier_complete: bool
    plan_valid: bool
    required_reviews_resolved: bool
    future_capabilities_available: bool  # ALWAYS FALSE in Stage 31
    future_action_authorized: bool       # ALWAYS FALSE in Stage 31
    submission_confirmed: bool           # SAFETY INVARIANT: MUST ALWAYS BE FALSE
    explanation_summary: str
    checks: list[ReadinessCheckItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class WorkflowStepDependencyResponse(BaseModel):
    id: str
    step_id: str
    depends_on_step_id: str
    dependency_type: str = "hard"


class WorkflowStepResponse(BaseModel):
    id: str
    plan_id: str
    step_key: str
    step_title: str
    capability_id: str
    capability_availability: StepCapabilityAvailability
    side_effect_class: SideEffectClass
    status: WorkflowStepStatus
    order_index: int
    requires_approval: bool
    approval_status: str
    timeout_seconds: int
    retry_count: int
    max_retries: int
    idempotency_key: str
    dependencies: list[str] = Field(default_factory=list)
    output_summary: dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class WorkflowPlanResponse(BaseModel):
    id: str
    intent_id: str
    dossier_id: str
    version_number: int
    plan_status: WorkflowPlanStatus
    total_steps: int
    completed_local_steps: int
    is_valid: bool
    validation_error: Optional[str] = None
    steps: list[WorkflowStepResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ApprovalRequirementResponse(BaseModel):
    id: str
    intent_id: str
    gate_type: ApprovalGateType
    title: str
    reason: str
    scope: dict[str, Any] = Field(default_factory=dict)
    status: ApprovalStatus
    decision_actor: Optional[str] = None
    decision_note: Optional[str] = None
    decided_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime


class ApprovalDecisionRequest(BaseModel):
    decision: ApprovalStatus  # approved or denied
    actor: str = "user"
    note: Optional[str] = None


class PreparationTaskResponse(BaseModel):
    id: str
    intent_id: str
    plan_id: Optional[str] = None
    task_type: str
    status: str
    current_step_id: Optional[str] = None
    worker_id: Optional[str] = None
    attempt_number: int
    progress_percent: int
    last_checkpoint_id: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None


class PreparationCheckpointResponse(BaseModel):
    id: str
    task_id: str
    step_name: str
    state_snapshot: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class PreparationOverviewStats(BaseModel):
    total_intents: int = 0
    active_intents: int = 0
    dossiers_in_progress: int = 0
    locally_prepared_dossiers: int = 0
    needs_information_count: int = 0
    needs_approval_count: int = 0
    plans_ready_count: int = 0
    waiting_for_future_stage_count: int = 0
    failed_tasks_count: int = 0
    recent_events: list[dict[str, Any]] = Field(default_factory=list)
    system_readiness: str = "operational"
    # Stage 31 Safety Invariant: submissions are ALWAYS 0
    external_submissions_attempted: int = 0
    external_submissions_confirmed: int = 0


class PreparationSettingsConfig(BaseModel):
    auto_prepare_eligible_jobs: bool = True
    max_active_preparations: int = 5
    max_daily_preparations: int = 25
    require_manual_resume_approval: bool = False
    require_manual_cover_letter_approval: bool = False
    auto_export_packages: bool = True
    updated_at: Optional[datetime] = None
