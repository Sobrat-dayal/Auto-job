"""Pydantic v2 contracts, enums, and Stage 35 handoff schemas for Stage 34 Submission Engine."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class SubmissionIntentState(StrEnum):
    CREATED = "created"
    AWAITING_PREFLIGHT = "awaiting_preflight"
    PREFLIGHT_RUNNING = "preflight_running"
    PREFLIGHT_FAILED = "preflight_failed"
    AWAITING_AUTHORIZATION = "awaiting_authorization"
    AUTHORIZATION_VALID = "authorization_valid"
    RESERVED = "reserved"
    READY_TO_SUBMIT = "ready_to_submit"
    SUBMITTING = "submitting"
    AWAITING_OUTCOME = "awaiting_outcome"
    CONFIRMED_SUBMITTED = "confirmed_submitted"
    DEFINITIVELY_NOT_SUBMITTED = "definitively_not_submitted"
    OUTCOME_UNKNOWN = "outcome_unknown"
    REQUIRES_RECONCILIATION = "requires_reconciliation"
    BLOCKED_BY_POLICY = "blocked_by_policy"
    BLOCKED_AS_DUPLICATE = "blocked_as_duplicate"
    SUSPENDED = "suspended"
    CANCELLED_BEFORE_SUBMISSION = "cancelled_before_submission"
    FAILED_BEFORE_SUBMISSION = "failed_before_submission"


class SubmissionAuthorizationMode(StrEnum):
    MANUAL_APPROVAL = "manual_approval"
    BOUNDED_AUTONOMOUS = "bounded_autonomous"
    PREPARATION_ONLY = "preparation_only"
    SUSPENDED = "suspended"
    EMERGENCY_STOP = "emergency_stop"


class PreflightOutcome(StrEnum):
    PASSED = "passed"
    PASSED_WITH_WARNINGS = "passed_with_warnings"
    NEEDS_APPLICANT_REVIEW = "needs_applicant_review"
    NEEDS_SENSITIVE_APPROVAL = "needs_sensitive_approval"
    NEEDS_AUTHORIZATION = "needs_authorization"
    NEEDS_FORM_REVALIDATION = "needs_form_revalidation"
    UPLOAD_UNCERTAIN = "upload_uncertain"
    JOB_UNAVAILABLE = "job_unavailable"
    BLOCKED_BY_POLICY = "blocked_by_policy"
    BLOCKED_AS_DUPLICATE = "blocked_as_duplicate"
    EXISTING_SUBMISSION_UNKNOWN = "existing_submission_unknown"
    DESTINATION_MISMATCH = "destination_mismatch"
    FAILED = "failed"


class JobAvailabilityState(StrEnum):
    CONFIRMED_ACTIVE = "confirmed_active"
    LIKELY_ACTIVE = "likely_active"
    UNKNOWN = "unknown"
    CONFIRMED_CLOSED = "confirmed_closed"
    REOPENED = "reopened"
    CONFLICTED = "conflicted"


class ExternalApplicationHistoryState(StrEnum):
    CONFIRMED_NOT_SUBMITTED = "confirmed_not_submitted"
    CONFIRMED_PREVIOUSLY_SUBMITTED = "confirmed_previously_submitted"
    SUBMISSION_OUTCOME_UNKNOWN = "submission_outcome_unknown"
    POSSIBLE_EXTERNAL_SUBMISSION = "possible_external_submission"
    NO_HISTORY_AVAILABLE = "no_history_available"


class SubmissionExecutionMethod(StrEnum):
    BROWSER_UI = "browser_ui"
    OFFICIAL_PROVIDER_API = "official_provider_api"
    ACCESSIBILITY = "accessibility"
    VISUAL_FALLBACK = "visual_fallback"
    MANUAL_USER_REPORTED = "manual_user_reported"


class DispatchState(StrEnum):
    NOT_DISPATCHED = "not_dispatched"
    DISPATCHED_AWAITING_OUTCOME = "dispatched_awaiting_outcome"
    RESPONSE_RECEIVED = "response_received"


class SubmissionOutcomeClassification(StrEnum):
    CONFIRMED_SUBMITTED = "confirmed_submitted"
    DEFINITIVELY_NOT_SUBMITTED = "definitively_not_submitted"
    VALIDATION_REJECTED_BEFORE_SUBMISSION = "validation_rejected_before_submission"
    ACCESS_REJECTED = "access_rejected"
    AUTHENTICATION_REQUIRED = "authentication_required"
    SUBMISSION_IN_PROGRESS = "submission_in_progress"
    OUTCOME_UNKNOWN = "outcome_unknown"
    REQUIRES_RECONCILIATION = "requires_reconciliation"


class ReconciliationResultState(StrEnum):
    CONFIRMED_PREVIOUSLY_SUBMITTED = "confirmed_previously_submitted"
    CONFIRMED_NOT_SUBMITTED = "confirmed_not_submitted"
    STILL_UNKNOWN = "still_unknown"
    NEEDS_USER_REVIEW = "needs_user_review"
    RECONCILIATION_BLOCKED = "reconciliation_blocked"
    REQUIRES_AUTHENTICATION = "requires_authentication"
    PORTAL_UNAVAILABLE = "portal_unavailable"


class EvidenceVerificationState(StrEnum):
    EXTERNALLY_VERIFIED = "externally_verified"
    USER_REPORTED = "user_reported"
    UNCERTAIN = "uncertain"


# =============================================================================
# Request & Response Schemas
# =============================================================================


class SubmissionIntentCreateRequest(BaseModel):
    application_intent_id: str
    completion_session_id: Optional[str] = None
    recruitment_cycle_ref: str = "cycle_default"
    authorization_mode: Optional[SubmissionAuthorizationMode] = None
    target_url: Optional[str] = None
    is_fixture_mode: bool = False
    html_fixture_content: Optional[str] = None


class SubmissionPreflightRequest(BaseModel):
    grant_refs: list[str] = Field(default_factory=list)
    override_applicant_profile: Optional[dict[str, Any]] = None
    revalidate_live_dom: bool = True
    check_job_status: bool = True


class RequestApprovalPayload(BaseModel):
    scope_notes: Optional[str] = None
    expires_hours: int = Field(default=24, ge=1, le=720)


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(description="approved, rejected, revoked")
    notes: Optional[str] = None
    expires_hours: int = Field(default=24, ge=1, le=720)


class ExecuteSubmissionRequest(BaseModel):
    grant_refs: list[str] = Field(default_factory=list)
    preferred_method: SubmissionExecutionMethod = SubmissionExecutionMethod.BROWSER_UI
    provider_api_endpoint: Optional[str] = None
    provider_idempotency_supported: bool = False
    target_submit_selector: Optional[str] = None
    override_html_fixture: Optional[str] = None
    override_applicant_profile: Optional[dict[str, Any]] = None
    simulate_timeout_after_dispatch: bool = False
    simulate_timeout_before_dispatch: bool = False
    simulate_crash_after_click: bool = False
    simulate_rate_limit_http429: bool = False
    bypass_preflight_cache: bool = False


class ReconciliationCheckRequest(BaseModel):
    portal_dashboard_html: Optional[str] = None
    provider_status_payload: Optional[dict[str, Any]] = None
    manual_outcome: Optional[str] = None
    manual_confirmation_id: Optional[str] = None
    notes: Optional[str] = None


class ManualSubmissionRecordRequest(BaseModel):
    confirmation_text: str
    confirmation_id: Optional[str] = None
    observed_url: Optional[str] = None
    notes: Optional[str] = None


class SubmissionIntentSchema(BaseModel):
    id: str
    application_intent_id: str
    completion_session_id: Optional[str] = None
    owner_id: str
    applicant_profile_id: str
    canonical_job_id: str
    recruitment_cycle_ref: str
    employer_id: Optional[str] = None
    employer_name: Optional[str] = None
    job_title: Optional[str] = None
    portal_id: str
    portal_origin: str
    approved_destination_url: str
    dossier_id: Optional[str] = None
    dossier_version: int
    form_snapshot_id: Optional[str] = None
    form_version: int
    policy_version: str
    career_strategy_id: Optional[str] = None
    duplicate_protection_key: str
    authorization_mode: SubmissionAuthorizationMode
    authorization_state: str
    submission_state: SubmissionIntentState
    active_attempt_id: Optional[str] = None
    active_preflight_report_id: Optional[str] = None
    active_reservation_id: Optional[str] = None
    version: int
    error_message: Optional[str] = None
    confirmed_submitted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class PreflightCheckItemSchema(BaseModel):
    check_number: int
    check_key: str
    title: str
    passed: bool
    severity: str
    outcome_code: str
    evidence_summary: str
    evidence_refs: dict[str, Any] = Field(default_factory=dict)


class SubmissionPreflightReportSchema(BaseModel):
    id: str
    submission_intent_id: str
    outcome: PreflightOutcome
    summary: str
    version_bindings: dict[str, Any] = Field(default_factory=dict)
    blockers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    passed_checks_count: int
    failed_checks_count: int
    is_invalidated: bool
    invalidation_reason: Optional[str] = None
    expires_at: datetime
    checks: list[PreflightCheckItemSchema] = Field(default_factory=list)
    created_at: datetime


class SubmissionAuthorizationStatusSchema(BaseModel):
    submission_intent_id: str
    authorization_mode: SubmissionAuthorizationMode
    authorized: bool
    requires_explicit_approval: bool
    grant_ref: Optional[str] = None
    grant_scope_summary: Optional[str] = None
    emergency_stop_active: bool = False
    reason: str
    pending_approval_id: Optional[str] = None


class SubmissionAttemptEventSchema(BaseModel):
    id: str
    event_type: str
    stage_label: str
    details: str
    created_at: datetime


class ConfirmationEvidenceSchema(BaseModel):
    id: str
    attempt_id: str
    employer_name: str
    canonical_job_id: str
    portal_id: str
    observed_url: str
    evidence_type: str
    authoritative_message: str
    extracted_identifier: Optional[str] = None
    identifier_absent: bool = False
    screenshot_path: Optional[str] = None
    evidence_hash: str
    verification_state: EvidenceVerificationState
    observed_at: datetime


class ResponseObservationSchema(BaseModel):
    id: str
    observed_url: str
    redirect_chain: list[str] = Field(default_factory=list)
    http_status: Optional[int] = None
    page_title: Optional[str] = None
    confirmation_signal_detected: bool
    validation_error_detected: bool
    auth_challenge_detected: bool
    access_rejected_detected: bool
    unconfirmed_redirect_detected: bool
    rate_limit_detected: bool
    redacted_text_preview: Optional[str] = None
    observed_at: datetime


class SubmissionAttemptSchema(BaseModel):
    id: str
    submission_intent_id: str
    attempt_number: int
    retry_parent_attempt_id: Optional[str] = None
    applicant_profile_id: str
    canonical_job_id: str
    employer_name: str
    portal_id: str
    destination_url: str
    browser_session_id: Optional[str] = None
    form_version: int
    payload_fingerprint: str
    grant_ref: str
    worker_lease_id: Optional[str] = None
    execution_method: SubmissionExecutionMethod
    idempotency_key: Optional[str] = None
    provider_supports_idempotency: bool = False
    current_state: str
    dispatch_state: DispatchState
    outcome_classification: Optional[SubmissionOutcomeClassification] = None
    outcome_summary: Optional[str] = None
    confirmation_id_observed: Optional[str] = None
    is_historical_immutable: bool = False
    started_at: datetime
    dispatched_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class Stage35HandoffContract(BaseModel):
    contract_version: str = "34.1.0"
    submission_intent_id: str
    application_intent_id: str
    canonical_job_id: str
    canonical_job_version: str = "v1"
    employer_id: Optional[str] = None
    employer_name: str
    career_strategy_ref: Optional[str] = None
    applicant_profile_ref: str
    submission_attempt_id: str
    submission_outcome: SubmissionOutcomeClassification
    confirmation_evidence_ref: Optional[str] = None
    employer_application_id: Optional[str] = None
    actual_submission_timestamp: Optional[datetime] = None
    portal_id: str
    resume_version: str = "v1"
    cover_letter_version: Optional[str] = None
    dossier_version: int = 1
    authorization_ref: str
    duplicate_protection_key: str
    reconciliation_state: str = "none"


class SubmissionReceiptSchema(BaseModel):
    id: str
    submission_intent_id: str
    application_intent_id: str
    attempt_id: str
    applicant_profile_id: str
    canonical_job_id: str
    employer_name: str
    portal_id: str
    confirmation_id: Optional[str] = None
    evidence_ref: Optional[str] = None
    document_versions: list[dict[str, Any]] = Field(default_factory=list)
    verification_state: EvidenceVerificationState
    is_user_reported: bool
    report_summary: str
    stage35_handoff: Stage35HandoffContract
    submitted_at: datetime
    created_at: datetime


class DuplicateCheckSchema(BaseModel):
    id: str
    submission_intent_id: str
    applicant_profile_id: str
    canonical_job_id: str
    duplicate_protection_key: str
    history_classification: ExternalApplicationHistoryState
    has_duplicate_blocker: bool
    related_job_ids: list[str] = Field(default_factory=list)
    related_attempt_ids: list[str] = Field(default_factory=list)
    reason: str
    checked_at: datetime


class ReconciliationCaseSchema(BaseModel):
    id: str
    submission_intent_id: str
    attempt_id: str
    uncertainty_reason: str
    last_known_action: str
    result_state: ReconciliationResultState
    next_permitted_action: str
    last_checked_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution_notes: Optional[str] = None
    checks: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ApprovalRecordSchema(BaseModel):
    id: str
    submission_intent_id: str
    applicant_profile_id: str
    employer_name: str
    canonical_job_id: str
    portal_origin: str
    dossier_version: int
    authorization_mode: SubmissionAuthorizationMode
    submission_action: str
    grant_ref: Optional[str] = None
    sensitive_statement_hashes: list[str] = Field(default_factory=list)
    scope: dict[str, Any] = Field(default_factory=dict)
    decision: str
    actor: str
    notes: Optional[str] = None
    is_revoked: bool
    expires_at: Optional[datetime] = None
    decided_at: Optional[datetime] = None
    created_at: datetime


class SubmissionBudgetSnapshotSchema(BaseModel):
    daily_limit: int
    daily_confirmed: int
    daily_reserved: int
    daily_remaining: int
    weekly_limit: int
    weekly_confirmed: int
    weekly_remaining: int
    employer_limit: int
    platform_limit: int
    unknown_outcomes_holding_budget: int
    employer_counts: dict[str, int] = Field(default_factory=dict)
    platform_counts: dict[str, int] = Field(default_factory=dict)
    active_reservations_count: int


class SubmissionOverviewStats(BaseModel):
    status: str = "operational"
    prepared_awaiting_submission: int = 0
    authorized_ready_count: int = 0
    pending_approvals_count: int = 0
    active_attempts_count: int = 0
    confirmed_submissions_count: int = 0
    definitively_failed_count: int = 0
    unknown_outcomes_count: int = 0
    duplicate_blocks_count: int = 0
    receipts_count: int = 0
    budget_daily_remaining: int = 0


class SubmissionSettingsConfig(BaseModel):
    default_autonomy_mode: SubmissionAuthorizationMode = SubmissionAuthorizationMode.MANUAL_APPROVAL
    max_daily_submissions: int = 20
    max_weekly_submissions: int = 80
    max_per_employer_period: int = 2
    max_per_platform_period: int = 15
    max_concurrent_submissions: int = 2
    preflight_ttl_seconds: int = 600
    capture_confirmation_screenshot: bool = True
    block_possible_duplicates: bool = True
    allow_official_provider_api: bool = True
    require_explicit_legal_attestation_scope: bool = True
