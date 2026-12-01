"""Pydantic v2 contracts, enums, and future Stage 36–40 boundary schemas for Stage 35 Tracking."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class OperationalState(StrEnum):
    OPPORTUNITY_IDENTIFIED = "opportunity_identified"
    APPLICATION_PREPARED = "application_prepared"
    FORM_COMPLETION_IN_PROGRESS = "form_completion_in_progress"
    READY_FOR_SUBMISSION = "ready_for_submission"
    SUBMISSION_IN_PROGRESS = "submission_in_progress"
    SUBMITTED_CONFIRMED = "submitted_confirmed"
    SUBMISSION_OUTCOME_UNKNOWN = "submission_outcome_unknown"
    SUBMISSION_FAILED = "submission_failed"
    REQUIRES_MANUAL_RECONCILIATION = "requires_manual_reconciliation"
    ARCHIVED_HISTORICAL = "archived_historical"


class EmployerRecruitmentStage(StrEnum):
    NOT_YET_KNOWN = "not_yet_known"
    APPLICATION_RECEIVED = "application_received"
    UNDER_REVIEW = "under_review"
    SCREENING_SCHEDULED = "screening_scheduled"
    ASSESSMENT_INVITED = "assessment_invited"
    ASSESSMENT_COMPLETED = "assessment_completed"
    INTERVIEW_INVITED = "interview_invited"
    INTERVIEW_IN_PROGRESS = "interview_in_progress"
    INTERVIEW_COMPLETED = "interview_completed"
    FINAL_ROUND = "final_round"
    OFFER_EXTENDED = "offer_extended"
    CLOSED_REJECTED = "closed_rejected"
    CLOSED_WITHDRAWN = "closed_withdrawn"
    CLOSED_EXPIRED = "closed_expired"
    CLOSED_JOB_REMOVED = "closed_job_removed"


class ApplicationOutcome(StrEnum):
    UNDECIDED = "undecided"
    OFFER_RECEIVED = "offer_received"
    OFFER_ACCEPTED = "offer_accepted"
    OFFER_DECLINED = "offer_declined"
    HIRED_CONFIRMED = "hired_confirmed"
    REJECTED = "rejected"
    WITHDRAWN_BY_APPLICANT = "withdrawn_by_applicant"
    EXPIRED_NO_OUTCOME = "expired_no_outcome"
    DUPLICATE_SUPERSEDED = "duplicate_superseded"


class StatusProvenance(StrEnum):
    EXTERNALLY_VERIFIED = "externally_verified"
    SOURCE_BACKED = "source_backed"
    USER_REPORTED = "user_reported"
    USER_CONFIRMED = "user_confirmed"
    CONFLICTED = "conflicted"
    UNKNOWN = "unknown"
    CORRECTION_APPLIED = "correction_applied"


class EvidenceQuality(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class JobPostingStatus(StrEnum):
    ACTIVE = "active"
    CLOSED = "closed"
    REOPENED = "reopened"
    EXPIRED = "expired"
    UNKNOWN = "unknown"


class TrackingOrigin(StrEnum):
    AUTONOMOUS_SUBMISSION = "autonomous_submission"
    MANUAL_USER_ENTRY = "manual_user_entry"
    IMPORTED_RECORD = "imported_record"
    RECONCILED_UNKNOWN = "reconciled_unknown"


class PortalObservationStatus(StrEnum):
    OBSERVED_UNCHANGED = "observed_unchanged"
    OBSERVED_UPDATED = "observed_updated"
    AUTH_REQUIRED = "auth_required"
    MFA_REQUIRED = "mfa_required"
    CAPTCHA_REQUIRED = "captcha_required"
    RATE_LIMITED_429 = "rate_limited_429"
    PORTAL_ERROR = "portal_error"
    ADAPTER_UNAVAILABLE = "adapter_unavailable"
    UNSUPPORTED_PORTAL = "unsupported_portal"


class AttentionCategory(StrEnum):
    SUBMISSION_OUTCOME_UNKNOWN = "submission_outcome_unknown"
    REQUIRES_MANUAL_RECONCILIATION = "requires_manual_reconciliation"
    STATUS_CONFLICT = "status_conflict"
    ASSESSMENT_DUE = "assessment_due"
    OFFER_EXPIRING = "offer_expiring"
    STALE_APPLICATION = "stale_application"
    DUPLICATE_REVIEW = "duplicate_review"
    PORTAL_BLOCKED = "portal_blocked"
    DATA_QUALITY_ISSUE = "data_quality_issue"


class FollowUpEligibilityState(StrEnum):
    ELIGIBLE_USER_REVIEW_REQUIRED = "eligible_user_review_required"
    ELIGIBLE_READY = "eligible_ready"
    INELIGIBLE_ALREADY_REJECTED = "ineligible_already_rejected"
    INELIGIBLE_WITHDRAWN = "ineligible_withdrawn"
    INELIGIBLE_OFFER_ACCEPTED_OR_HIRED = "ineligible_offer_accepted_or_hired"
    INELIGIBLE_DO_NOT_CONTACT = "ineligible_do_not_contact"
    INELIGIBLE_COOLDOWN_ACTIVE = "ineligible_cooldown_active"
    INELIGIBLE_OUTCOME_UNKNOWN = "ineligible_outcome_unknown"
    COMPLETED = "completed"
    SNOOZED = "snoozed"


# ---------------------------------------------------------------------------
# Request Contracts
# ---------------------------------------------------------------------------


class ManualTrackingRecordCreateRequest(BaseModel):
    applicant_profile_id: str = "default_user"
    employer_name: str
    job_title: str
    role_family: Optional[str] = None
    canonical_job_id: Optional[str] = None
    employer_id: Optional[str] = None
    career_strategy_id: Optional[str] = None
    portal_id: str = "manual_external"
    portal_origin: Optional[str] = None
    job_listing_url: Optional[str] = None
    source_platform: str = "manual"
    employer_application_id: Optional[str] = None
    operational_state: OperationalState = OperationalState.SUBMITTED_CONFIRMED
    employer_stage: EmployerRecruitmentStage = EmployerRecruitmentStage.APPLICATION_RECEIVED
    application_outcome: ApplicationOutcome = ApplicationOutcome.UNDECIDED
    submitted_at: Optional[datetime] = None
    resume_version: Optional[str] = None
    cover_letter_version: Optional[str] = None
    notes: Optional[str] = None
    confirmation_reference: Optional[str] = None


class ManualStatusUpdateRequest(BaseModel):
    operational_state: Optional[OperationalState] = None
    employer_stage: Optional[EmployerRecruitmentStage] = None
    application_outcome: Optional[ApplicationOutcome] = None
    job_posting_status: Optional[JobPostingStatus] = None
    effective_at: Optional[datetime] = None
    reason: str = "Manual applicant update"
    evidence_summary: Optional[str] = None
    provenance: StatusProvenance = StatusProvenance.USER_REPORTED
    actor: str = "user"
    do_not_contact: Optional[bool] = None
    is_archived: Optional[bool] = None


class TrackingCorrectionRequest(BaseModel):
    target_event_id: str
    correction_type: str = "override_stage"
    reason: str
    actor: str = "user"
    corrected_operational_state: Optional[OperationalState] = None
    corrected_employer_stage: Optional[EmployerRecruitmentStage] = None
    corrected_outcome: Optional[ApplicationOutcome] = None
    resolve_conflict: bool = False


class ConflictResolutionRequest(BaseModel):
    chosen_employer_stage: EmployerRecruitmentStage
    chosen_outcome: Optional[ApplicationOutcome] = None
    reason: str
    actor: str = "user"


class PortalStatusCheckRequest(BaseModel):
    tracking_record_ids: Optional[list[str]] = None
    raw_portal_payloads: Optional[dict[str, dict[str, Any]]] = None
    dry_run: bool = False


class EmployerResponseCreateRequest(BaseModel):
    response_type: str = "recruiter_outreach"
    channel: str = "user_reported"
    sender_name: Optional[str] = None
    sender_role: Optional[str] = None
    summary: str
    raw_reference: Optional[str] = None
    responded_at: Optional[datetime] = None
    requires_action: bool = False
    action_deadline: Optional[datetime] = None
    suggested_stage: Optional[EmployerRecruitmentStage] = None
    suggested_outcome: Optional[ApplicationOutcome] = None
    provenance: StatusProvenance = StatusProvenance.USER_REPORTED


class AssessmentCreateRequest(BaseModel):
    title: str
    assessment_type: str = "coding_challenge"
    platform: Optional[str] = None
    invitation_url: Optional[str] = None
    status: str = "invited"
    due_at: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    notes: Optional[str] = None


class AssessmentUpdateRequest(BaseModel):
    status: Optional[str] = None
    due_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    notes: Optional[str] = None


class InterviewRoundCreateRequest(BaseModel):
    round_number: int = 1
    round_type: str = "technical"
    title: str
    status: str = "invited"
    scheduled_at: Optional[datetime] = None
    timezone: str = "UTC"
    duration_minutes: Optional[int] = 60
    location_or_link: Optional[str] = None
    interviewer_names: list[str] = Field(default_factory=list)
    preparation_package_ref: Optional[str] = None


class InterviewRoundUpdateRequest(BaseModel):
    status: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    location_or_link: Optional[str] = None
    outcome_feedback: Optional[str] = None


class OfferCreateRequest(BaseModel):
    offer_status: str = "pending_decision"
    base_salary: Optional[float] = None
    currency: str = "USD"
    pay_period: str = "annual"
    bonus_summary: Optional[str] = None
    equity_summary: Optional[str] = None
    benefits_summary: Optional[str] = None
    work_arrangement: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[datetime] = None
    response_deadline: Optional[datetime] = None
    received_at: Optional[datetime] = None
    notes: Optional[str] = None


class OfferDecisionRequest(BaseModel):
    decision: str  # accepted | declined | confirm_hired | negotiating | expired | rescinded
    decided_at: Optional[datetime] = None
    notes: Optional[str] = None
    actor: str = "user"


class WithdrawalRequest(BaseModel):
    reason_code: str = "accepted_another_offer"
    reason_detail: Optional[str] = None
    confirmation_observed: bool = True
    withdrawn_at: Optional[datetime] = None
    actor: str = "user"


class ImportPreviewRequest(BaseModel):
    applicant_profile_id: str = "default_user"
    source_format: str = "csv"  # csv | json
    source_name: Optional[str] = None
    content: str


class ImportConfirmRequest(BaseModel):
    skip_duplicates: bool = True
    skip_invalid: bool = True


class DuplicateDetectionRequest(BaseModel):
    applicant_profile_id: str = "default_user"


class DuplicateResolutionRequest(BaseModel):
    action: str  # supersede | keep_separate | link_related
    winning_record_id: Optional[str] = None
    reason: str = "Reviewed duplicate application records"
    actor: str = "user"


class NoteCreateRequest(BaseModel):
    note_type: str = "general"
    content: str
    is_pinned: bool = False
    author: str = "user"


class TagAssignRequest(BaseModel):
    tag_name: str
    color: str = "cyan"


class FollowUpActionRequest(BaseModel):
    action: str  # complete | snooze | cancel | mark_draft_reviewed
    snooze_days: int = 5
    notes: Optional[str] = None


class ReminderCreateRequest(BaseModel):
    reminder_type: str = "follow_up"
    title: str
    due_at: datetime
    notes: Optional[str] = None


class TrackingSettingsUpdateRequest(BaseModel):
    portal_monitoring_enabled: Optional[bool] = None
    portal_check_interval_minutes: Optional[int] = None
    respect_rate_limits: Optional[bool] = None
    stale_application_days: Optional[int] = None
    default_follow_up_days: Optional[int] = None
    small_sample_threshold: Optional[int] = None
    notify_in_app: Optional[bool] = None
    notify_windows_desktop: Optional[bool] = None
    privacy_sanitize_notifications: Optional[bool] = None


# ---------------------------------------------------------------------------
# Response & DTO Contracts
# ---------------------------------------------------------------------------


class TrackingRecordSchema(BaseModel):
    id: str
    applicant_profile_id: str
    career_strategy_id: Optional[str] = None
    canonical_job_id: Optional[str] = None
    original_canonical_job_id: Optional[str] = None
    canonical_job_version: str
    employer_id: Optional[str] = None
    employer_name: str
    job_title: str
    role_family: Optional[str] = None
    portal_id: Optional[str] = None
    portal_origin: Optional[str] = None
    job_listing_url: Optional[str] = None
    source_platform: Optional[str] = None
    application_intent_id: Optional[str] = None
    submission_intent_id: Optional[str] = None
    latest_submission_attempt_id: Optional[str] = None
    latest_submission_receipt_id: Optional[str] = None
    employer_application_id: Optional[str] = None
    duplicate_protection_key: Optional[str] = None
    dossier_version: Optional[int] = None
    resume_version: Optional[str] = None
    cover_letter_version: Optional[str] = None
    authorization_mode: Optional[str] = None
    authorization_ref: Optional[str] = None
    tracking_origin: str
    operational_state: str
    employer_stage: str
    application_outcome: str
    provenance_status: str
    evidence_quality: str
    job_posting_status: str
    has_status_conflict: bool
    is_duplicate_superseded: bool
    superseded_by_record_id: Optional[str] = None
    logical_cluster_id: Optional[str] = None
    do_not_contact: bool
    is_archived: bool
    submitted_at: Optional[datetime] = None
    first_observed_at: Optional[datetime] = None
    latest_activity_at: datetime
    latest_employer_update_at: Optional[datetime] = None
    outcome_decided_at: Optional[datetime] = None
    projection_version: int
    version: int
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class TrackingSubmissionLinkSchema(BaseModel):
    id: str
    tracking_record_id: str
    submission_intent_id: Optional[str] = None
    attempt_id: Optional[str] = None
    receipt_id: Optional[str] = None
    application_intent_id: Optional[str] = None
    attempt_outcome: str
    verification_state: str
    is_primary_receipt: bool
    handoff_payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class TrackingEventSchema(BaseModel):
    id: str
    tracking_record_id: str
    sequence_number: int
    event_type: str
    idempotency_key: Optional[str] = None
    event_timestamp: datetime
    ingested_at: datetime
    source_kind: str
    source_ref: Optional[str] = None
    provenance: str
    evidence_quality: str
    actor: str
    operational_state_after: Optional[str] = None
    employer_stage_after: Optional[str] = None
    outcome_after: Optional[str] = None
    job_posting_status_after: Optional[str] = None
    payload: dict[str, Any] = Field(default_factory=dict)
    evidence: dict[str, Any] = Field(default_factory=dict)
    checksum: str


class TrackingStageHistorySchema(BaseModel):
    id: str
    tracking_record_id: str
    dimension: str
    from_value: Optional[str] = None
    to_value: str
    provenance: str
    source_event_id: Optional[str] = None
    is_conflict_flagged: bool
    effective_at: datetime
    recorded_at: datetime
    notes: Optional[str] = None


class TrackingDetailResponse(BaseModel):
    record: TrackingRecordSchema
    projection: dict[str, Any] = Field(default_factory=dict)
    submission_links: list[TrackingSubmissionLinkSchema] = Field(default_factory=list)
    events: list[TrackingEventSchema] = Field(default_factory=list)
    stage_history: list[TrackingStageHistorySchema] = Field(default_factory=list)
    status_observations: list[dict[str, Any]] = Field(default_factory=list)
    responses: list[dict[str, Any]] = Field(default_factory=list)
    assessments: list[dict[str, Any]] = Field(default_factory=list)
    interviews: list[dict[str, Any]] = Field(default_factory=list)
    offers: list[dict[str, Any]] = Field(default_factory=list)
    withdrawals: list[dict[str, Any]] = Field(default_factory=list)
    notes: list[dict[str, Any]] = Field(default_factory=list)
    tags: list[dict[str, Any]] = Field(default_factory=list)
    attention_items: list[dict[str, Any]] = Field(default_factory=list)
    follow_ups: list[dict[str, Any]] = Field(default_factory=list)
    duplicates: list[dict[str, Any]] = Field(default_factory=list)


class TrackingListResponse(BaseModel):
    items: list[TrackingRecordSchema]
    total: int
    limit: int
    offset: int


class MetricRateSchema(BaseModel):
    numerator: int
    denominator: int
    rate_percent: Optional[float] = None
    display_value: str
    formula_description: str
    is_small_sample: bool = False
    small_sample_threshold: int = 5
    caveat: Optional[str] = None


class TrackingAnalyticsOverviewSchema(BaseModel):
    logical_applications_total: int = 0
    superseded_duplicates_excluded: int = 0
    technical_attempts_total: int = 0
    submitted_confirmed_count: int = 0
    externally_verified_submitted_count: int = 0
    user_reported_submitted_count: int = 0
    submission_outcome_unknown_count: int = 0
    definitively_failed_count: int = 0
    employer_responses_count: int = 0
    assessments_count: int = 0
    interviews_count: int = 0
    offers_count: int = 0
    offers_accepted_count: int = 0
    hired_confirmed_count: int = 0
    rejected_count: int = 0
    withdrawn_count: int = 0
    active_pipeline_count: int = 0
    open_attention_count: int = 0
    pending_follow_ups_count: int = 0
    status_conflicts_count: int = 0
    response_rate: MetricRateSchema
    interview_rate: MetricRateSchema
    offer_rate: MetricRateSchema
    acceptance_rate: MetricRateSchema
    verified_only_response_rate: MetricRateSchema
    right_censored_recent_count: int = 0
    data_freshness_timestamp: datetime = Field(default_factory=utc_now)


# ---------------------------------------------------------------------------
# Future Stage 36–40 Typed Boundary Contracts (No Fake Actions)
# ---------------------------------------------------------------------------


class Stage36EmailIntakeContract(BaseModel):
    """Typed intake contract reserved for future Stage 36 email classification sync (no inbox access in Stage 35)."""

    contract_version: str = "36.0.0"
    email_message_id: str
    thread_id: Optional[str] = None
    received_at: datetime
    sender_address: str
    subject: str
    classification: str  # acknowledgment, recruiter_outreach, interview_invite, rejection, offer
    confidence: float = Field(ge=0.0, le=1.0)
    matched_tracking_record_id: Optional[str] = None
    matched_employer_application_id: Optional[str] = None
    extracted_stage: Optional[EmployerRecruitmentStage] = None
    extracted_outcome: Optional[ApplicationOutcome] = None
    extracted_deadlines: list[datetime] = Field(default_factory=list)
    provenance: StatusProvenance = StatusProvenance.EXTERNALLY_VERIFIED
    requires_user_confirmation: bool = False


class Stage37ResponseDraftingContextContract(BaseModel):
    """Read-only context handed to future Stage 37 recruiter response & follow-up drafting."""

    contract_version: str = "37.0.0"
    tracking_record_id: str
    employer_name: str
    job_title: str
    employer_stage: str
    application_outcome: str
    do_not_contact: bool
    follow_up_eligibility: str
    latest_response_summary: Optional[str] = None
    outbound_sending_supported_in_stage35: bool = False


class Stage38InterviewPreparationContextContract(BaseModel):
    """Read-only context handed to Stage 38/40 interview preparation modules."""

    contract_version: str = "38.0.0"
    tracking_record_id: str
    interview_round_id: str
    canonical_job_id: Optional[str] = None
    employer_name: str
    job_title: str
    round_type: str
    scheduled_at: Optional[datetime] = None
    dossier_version: Optional[int] = None
    resume_version: Optional[str] = None


class Stage39OfferEvaluationContextContract(BaseModel):
    """Read-only context handed to future offer comparison & negotiation workflows."""

    contract_version: str = "39.0.0"
    tracking_record_id: str
    offer_id: str
    employer_name: str
    job_title: str
    base_salary: Optional[float] = None
    currency: str = "USD"
    response_deadline: Optional[datetime] = None
    offer_status: str
    auto_acceptance_prohibited: bool = True


class Stage40OutcomeFeedbackSignalContract(BaseModel):
    """Anonymized/structured career strategy outcome feedback contract."""

    contract_version: str = "40.0.0"
    tracking_record_id: str
    career_strategy_id: Optional[str] = None
    role_family: Optional[str] = None
    source_platform: Optional[str] = None
    reached_response: bool
    reached_interview: bool
    reached_offer: bool
    final_outcome: str
    provenance_status: str
