"""Typed contracts, enums, and Pydantic schemas for Stage 32 Application Form Understanding Engine."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


# =============================================================================
# Core Enums (Stages 32 Specifications)
# =============================================================================


class PortalSupportCategory(StrEnum):
    RECOGNIZED_PROVIDER = "recognized_provider"
    VERIFIED_SUPPORTED = "verified_supported"
    GENERIC_INSPECTABLE = "generic_inspectable"
    REQUIRES_AUTHENTICATION = "requires_authentication"
    UNSUPPORTED = "unsupported"
    ACCESS_RESTRICTED = "access_restricted"
    UNKNOWN = "unknown"


class PortalAuthState(StrEnum):
    PUBLICLY_ACCESSIBLE = "publicly_accessible"
    AUTHENTICATION_REQUIRED = "authentication_required"
    AUTHENTICATED = "authenticated"
    SESSION_EXPIRED = "session_expired"
    MFA_REQUIRED = "mfa_required"
    CAPTCHA_ENCOUNTERED = "captcha_encountered"
    ACCESS_DENIED = "access_denied"
    UNSUPPORTED_AUTHENTICATION = "unsupported_authentication"


class InspectionMode(StrEnum):
    STRUCTURAL = "structural"
    VISUAL = "visual"
    HYBRID = "hybrid"
    RESTRICTED_READ_ONLY = "restricted_read_only"
    FIXTURE_TEST = "fixture_test"


class InspectionStatus(StrEnum):
    CREATED = "created"
    VALIDATING_AUTHORIZATION = "validating_authorization"
    LAUNCHING_BROWSER = "launching_browser"
    LOADING_PORTAL = "loading_portal"
    AUTHENTICATION_REQUIRED = "authentication_required"
    INSPECTING_DOM = "inspecting_dom"
    INSPECTING_ACCESSIBILITY = "inspecting_accessibility"
    INSPECTING_VISUAL_LAYOUT = "inspecting_visual_layout"
    RECONCILING_OBSERVATIONS = "reconciling_observations"
    MAPPING_FIELDS = "mapping_fields"
    NEEDS_REVIEW = "needs_review"
    PARTIALLY_INSPECTED = "partially_inspected"
    COMPLETED = "completed"
    ACCESS_RESTRICTED = "access_restricted"
    FAILED = "failed"
    CANCELLED = "cancelled"
    STALE = "stale"


class FormCoverageState(StrEnum):
    CURRENT_STEP_INSPECTED = "current_step_inspected"
    MULTIPLE_STEPS_INSPECTED = "multiple_steps_inspected"
    FULL_FORM_OBSERVED = "full_form_observed"
    ADDITIONAL_STEPS_UNKNOWN = "additional_steps_unknown"
    NAVIGATION_BLOCKED = "navigation_blocked"
    AUTHENTICATION_REQUIRED = "authentication_required"
    CONDITIONAL_BRANCHES_UNOBSERVED = "conditional_branches_unobserved"


class HybridConfidenceCategory(StrEnum):
    STRUCTURALLY_VERIFIED = "structurally_verified"
    STRUCTURALLY_AND_VISUALLY_CONFIRMED = "structurally_and_visually_confirmed"
    ACCESSIBILITY_SUPPORTED = "accessibility_supported"
    VISUALLY_SUPPORTED = "visually_supported"
    AMBIGUOUS = "ambiguous"
    CONFLICTED = "conflicted"
    NOT_RECOGNIZED = "not_recognized"


class ControlType(StrEnum):
    TEXT_INPUT = "text_input"
    EMAIL_INPUT = "email_input"
    TELEPHONE_INPUT = "telephone_input"
    NUMBER_INPUT = "number_input"
    URL_INPUT = "url_input"
    DATE_INPUT = "date_input"
    TEXTAREA = "textarea"
    SELECT_DROPDOWN = "select_dropdown"
    COMBOBOX = "combobox"
    SEARCH_SELECTOR = "search_selector"
    MULTI_SELECT = "multi_select"
    RADIO_GROUP = "radio_group"
    CHECKBOX = "checkbox"
    FILE_UPLOAD = "file_upload"
    CUSTOM_DROPZONE = "custom_dropzone"
    CUSTOM_WIDGET = "custom_widget"
    NAVIGATION_BUTTON = "navigation_button"
    SUBMISSION_CONTROL = "submission_control"
    UNKNOWN = "unknown"


class SemanticCategory(StrEnum):
    FIRST_NAME = "first_name"
    MIDDLE_NAME = "middle_name"
    LAST_NAME = "last_name"
    FULL_NAME = "full_name"
    PREFERRED_NAME = "preferred_name"
    EMAIL = "email"
    PHONE = "phone"
    COUNTRY = "country"
    CITY = "city"
    STATE = "state"
    POSTAL_CODE = "postal_code"
    ADDRESS = "address"
    LINKEDIN_URL = "linkedin_url"
    GITHUB_URL = "github_url"
    PORTFOLIO_URL = "portfolio_url"
    WEBSITE_URL = "website_url"
    EDUCATION = "education"
    EMPLOYMENT_HISTORY = "employment_history"
    SKILLS = "skills"
    WORK_AUTHORIZATION = "work_authorization"
    SPONSORSHIP = "sponsorship"
    AVAILABILITY = "availability"
    COMPENSATION = "compensation"
    RELOCATION = "relocation"
    RESUME_UPLOAD = "resume_upload"
    COVER_LETTER_UPLOAD = "cover_letter_upload"
    TRANSCRIPT_UPLOAD = "transcript_upload"
    PORTFOLIO_UPLOAD = "portfolio_upload"
    CERTIFICATION_UPLOAD = "certification_upload"
    SCREENING_QUESTION = "screening_question"
    LEGAL_DECLARATION = "legal_declaration"
    CONSENT_ACKNOWLEDGEMENT = "consent_acknowledgement"
    VOLUNTARY_DEMOGRAPHIC = "voluntary_demographic"
    NAVIGATION_ACTION = "navigation_action"
    SUBMIT_ACTION = "submit_action"
    UNKNOWN = "unknown"


class FieldRequiredness(StrEnum):
    EXPLICITLY_REQUIRED = "explicitly_required"
    EXPLICITLY_OPTIONAL = "explicitly_optional"
    CONDITIONALLY_REQUIRED = "conditionally_required"
    REQUIRED_BY_OBSERVED_VALIDATION = "required_by_observed_validation"
    UNKNOWN = "unknown"


class SideEffectRisk(StrEnum):
    PURE_OBSERVATION = "pure_observation"
    LOCAL_VISUAL_STATE_CHANGE = "local_visual_state_change"
    NAVIGATION_ONLY_SUPPORTED = "navigation_only_supported"
    POSSIBLE_REMOTE_READ = "possible_remote_read"
    POSSIBLE_AUTOSAVE = "possible_autosave"
    EXTERNAL_STATE_MUTATION = "external_state_mutation"
    CONSENT_ACTION = "consent_action"
    SUBMISSION_ACTION = "submission_action"
    UNKNOWN_RISK = "unknown_risk"


class PredicateOperator(StrEnum):
    EQUALS = "equals"
    NOT_EQUALS = "not_equals"
    INCLUDES = "includes"
    IS_SELECTED = "is_selected"
    IS_EMPTY = "is_empty"
    AND = "and"
    OR = "or"
    NOT = "not"
    UNKNOWN_PREDICATE = "unknown_predicate"


class LocatorStrategy(StrEnum):
    ELEMENT_ID = "element_id"
    ARIA_ROLE_NAME = "aria_role_name"
    LABEL_ASSOCIATION = "label_association"
    FORM_SCOPED_SEMANTIC = "semantic_form_scoped"
    TEST_ID = "test_id"
    STRUCTURAL_CSS = "structural_css"
    VISUAL_FALLBACK = "visual_fallback"


class LocatorValidationState(StrEnum):
    VALID = "valid"
    AMBIGUOUS = "ambiguous"
    STALE = "stale"
    NEEDS_REVIEW = "needs_review"


class ScreeningQuestionCategory(StrEnum):
    TECHNICAL_EXPERIENCE = "technical_experience"
    YEARS_OF_EXPERIENCE = "years_of_experience"
    PROGRAMMING_LANGUAGES = "programming_languages"
    FRAMEWORK_EXPERIENCE = "framework_experience"
    EDUCATION = "education"
    GRADUATION_DATE = "graduation_date"
    CERTIFICATIONS = "certifications"
    PORTFOLIO = "portfolio"
    EMPLOYMENT_HISTORY = "employment_history"
    AVAILABILITY = "availability"
    COMPENSATION_EXPECTATIONS = "compensation_expectations"
    WORK_AUTHORIZATION = "work_authorization"
    SPONSORSHIP = "sponsorship"
    RELOCATION = "relocation"
    TRAVEL = "travel"
    PROFESSIONAL_NARRATIVE = "professional_narrative"
    OTHER = "other"


class SensitiveQuestionCategory(StrEnum):
    CITIZENSHIP = "citizenship"
    IMMIGRATION = "immigration"
    WORK_AUTHORIZATION = "work_authorization"
    SPONSORSHIP = "sponsorship"
    DISABILITY_DISCLOSURE = "disability_disclosure"
    VETERAN_STATUS = "veteran_status"
    DEMOGRAPHIC_SELF_ID = "demographic_self_id"
    CRIMINAL_HISTORY = "criminal_history"
    BACKGROUND_CHECK_AUTH = "background_check_auth"
    LEGAL_ATTESTATION = "legal_attestation"
    CONSENT = "consent"
    OTHER_SENSITIVE = "other_sensitive"


class MappingType(StrEnum):
    DIRECT_APPLICANT_FIELD = "direct_applicant_field"
    APPROVED_ANSWER = "approved_answer"
    APPROVED_DOCUMENT_REFERENCE = "approved_document_reference"
    DERIVED_DETERMINISTIC_VALUE = "derived_deterministic_value"
    USER_DECISION_REQUIRED = "user_decision_required"
    SENSITIVE_ANSWER_REQUIRED = "sensitive_answer_required"
    UNSUPPORTED = "unsupported"
    NOT_APPLICABLE = "not_applicable"
    UNKNOWN = "unknown"


class MappingConfidence(StrEnum):
    EXACT_VERIFIED = "exact_verified"
    VALIDATED_EQUIVALENT = "validated_equivalent"
    SUPPORTED_BUT_NEEDS_REVIEW = "supported_but_needs_review"
    AMBIGUOUS = "ambiguous"
    MISSING = "missing"
    CONFLICTED = "conflicted"
    RESTRICTED = "restricted"


class Stage33ReadinessState(StrEnum):
    READY_FOR_AUTHORIZED_COMPLETION = "ready_for_authorized_completion"
    READY_FOR_PARTIAL_COMPLETION = "ready_for_partial_completion"
    NEEDS_APPLICANT_INFORMATION = "needs_applicant_information"
    NEEDS_SENSITIVE_APPROVAL = "needs_sensitive_approval"
    NEEDS_FORM_REVIEW = "needs_form_review"
    FORM_STRUCTURE_INCOMPLETE = "form_structure_incomplete"
    LOCATORS_STALE = "locators_stale"
    PORTAL_ACCESS_BLOCKED = "portal_access_blocked"
    JOB_UNAVAILABLE = "job_unavailable"
    NOT_READY = "not_ready"


class ScreenshotCaptureFrequency(StrEnum):
    ON_DEMAND = "on_demand"
    AFTER_NAVIGATION = "after_navigation"
    AFTER_LAYOUT_CHANGE = "after_layout_change"
    BOUNDED_SAMPLING = "bounded_sampling"
    LOW_RESOURCE = "low_resource"


# =============================================================================
# Request & Response Contracts
# =============================================================================


class PortalAdapterDescriptor(BaseModel):
    id: str
    provider_id: str
    display_name: str
    support_category: PortalSupportCategory
    host_patterns: list[str] = Field(default_factory=list)
    supported_observation_methods: list[str] = Field(default_factory=list)
    known_form_patterns: dict[str, Any] = Field(default_factory=dict)
    auth_requirement: PortalAuthState = PortalAuthState.PUBLICLY_ACCESSIBLE
    navigation_limitations: list[str] = Field(default_factory=list)
    supported_field_types: list[str] = Field(default_factory=list)
    unsupported_behaviors: list[str] = Field(default_factory=list)
    tested_form_versions: list[str] = Field(default_factory=list)
    is_enabled: bool = True
    version: int = 1


class FormInspectRequest(BaseModel):
    target_url: Optional[str] = None
    inspection_mode: InspectionMode = InspectionMode.HYBRID
    existing_browser_session_id: Optional[str] = None
    html_fixture_content: Optional[str] = Field(
        default=None,
        description="Optional local fixture HTML when inspection_mode=fixture_test",
    )
    explore_conditional_fixtures: bool = Field(
        default=False,
        description="Permitted ONLY in fixture_test mode to probe synthetic conditional fields",
    )
    explore_multistep_fixtures: bool = Field(
        default=False,
        description="Permitted ONLY in fixture_test mode to navigate synthetic multi-step forms",
    )
    capture_screenshots: bool = True
    screenshot_frequency: ScreenshotCaptureFrequency = ScreenshotCaptureFrequency.AFTER_NAVIGATION
    viewport_width: int = Field(default=1280, ge=320, le=3840)
    viewport_height: int = Field(default=800, ge=240, le=2160)
    use_ai_classification: bool = False
    grant_id: Optional[str] = None


class FieldLabelSchema(BaseModel):
    id: str
    resolution_source: str
    label_text: str
    helper_text: Optional[str] = None
    qualifier_tokens: list[str] = Field(default_factory=list)
    is_primary: bool = True
    confidence_note: Optional[str] = None


class FieldOptionSchema(BaseModel):
    id: str
    option_label: str
    option_value: Optional[str] = None
    option_group: Optional[str] = None
    is_disabled: bool = False
    order_index: int = 0


class ValidationRuleSchema(BaseModel):
    id: str
    rule_type: str
    rule_value: Optional[str] = None
    source_attribute: str
    error_message_template: Optional[str] = None


class LocatorCandidateSchema(BaseModel):
    id: str
    priority_rank: int
    locator_strategy: LocatorStrategy
    locator_value: str
    frame_origin: Optional[str] = None
    shadow_host_chain: list[str] = Field(default_factory=list)
    observation_version: int = 1
    validation_state: LocatorValidationState = LocatorValidationState.VALID
    match_count: int = 1
    is_primary: bool = False
    is_stale: bool = False
    stale_reason: Optional[str] = None


class CoordinateSystemMetadata(BaseModel):
    viewport_width: int = 1280
    viewport_height: int = 800
    device_pixel_ratio: float = 1.0
    zoom_level: float = 1.0
    scroll_x: int = 0
    scroll_y: int = 0
    display_scale: float = 1.0
    frame_timestamp: datetime = Field(default_factory=utc_now)


class VisualEvidenceSchema(BaseModel):
    id: str
    snapshot_id: str
    screenshot_path: Optional[str] = None
    redacted_screenshot_path: Optional[str] = None
    coordinates_meta: CoordinateSystemMetadata
    bounding_box: dict[str, Any] = Field(default_factory=dict)
    normalized_box: dict[str, Any] = Field(default_factory=dict)
    visible_text: Optional[str] = None
    grounding_confidence: HybridConfidenceCategory = HybridConfidenceCategory.VISUALLY_SUPPORTED
    is_stale: bool = False
    observation_timestamp: datetime


class StructuralEvidenceSchema(BaseModel):
    id: str
    dom_tag: str
    dom_id: Optional[str] = None
    dom_name: Optional[str] = None
    aria_role: Optional[str] = None
    accessible_name: Optional[str] = None
    accessible_description: Optional[str] = None
    ax_required: Optional[bool] = None
    ax_disabled: Optional[bool] = None
    ax_checked: Optional[bool] = None
    ax_expanded: Optional[bool] = None
    has_contradiction: bool = False
    contradiction_notes: Optional[str] = None
    raw_attributes: dict[str, Any] = Field(default_factory=dict)


class FormFieldSchema(BaseModel):
    id: str
    snapshot_id: str
    step_id: Optional[str] = None
    field_key: str
    section_name: Optional[str] = None
    field_group: Optional[str] = None
    original_tag: str
    control_type: ControlType
    semantic_category: SemanticCategory
    question_text: str
    accessible_name: Optional[str] = None
    requiredness: FieldRequiredness
    hybrid_confidence: HybridConfidenceCategory
    is_visible: bool = True
    is_enabled: bool = True
    is_conditional: bool = False
    is_sensitive: bool = False
    is_legal_attestation: bool = False
    is_voluntary_disclosure: bool = False
    is_submission_control: bool = False
    side_effect_risk: SideEffectRisk = SideEffectRisk.PURE_OBSERVATION
    is_in_shadow_dom: bool = False
    shadow_host_accessible: bool = True
    iframe_origin: Optional[str] = None
    iframe_accessible: bool = True
    limitations: list[str] = Field(default_factory=list)
    labels: list[FieldLabelSchema] = Field(default_factory=list)
    options: list[FieldOptionSchema] = Field(default_factory=list)
    validation_rules: list[ValidationRuleSchema] = Field(default_factory=list)
    locators: list[LocatorCandidateSchema] = Field(default_factory=list)
    visual_evidence: list[VisualEvidenceSchema] = Field(default_factory=list)
    structural_evidence: list[StructuralEvidenceSchema] = Field(default_factory=list)
    order_index: int = 0
    version: int = 1


class FormStepSchema(BaseModel):
    id: str
    step_key: str
    step_name: str
    step_order: int
    is_current: bool
    is_observed: bool
    is_review_step: bool
    is_submission_boundary: bool
    exploration_restricted: bool
    navigation_controls: list[dict[str, Any]] = Field(default_factory=list)
    completion_dependencies: list[str] = Field(default_factory=list)
    sections: list[str] = Field(default_factory=list)


class FormStepEdgeSchema(BaseModel):
    id: str
    from_step_id: str
    to_step_id: Optional[str] = None
    target_step_label: str
    edge_type: str
    is_observed: bool
    is_inferred: bool
    trigger_control_label: Optional[str] = None
    side_effect_risk: SideEffectRisk


class FormConditionSchema(BaseModel):
    id: str
    snapshot_id: str
    source_field_id: str
    target_field_id: str
    predicate_operator: PredicateOperator
    expected_value: Any = None
    effect_type: str
    is_observed: bool
    evidence_source: str


class FormSnapshotSchema(BaseModel):
    id: str
    inspection_id: str
    form_session_id: str
    portal_id: str
    intent_id: str
    page_url: str
    page_title: Optional[str] = None
    current_step_key: str
    form_fingerprint: str
    version_number: int
    coverage_state: FormCoverageState
    inspector_version: str
    locator_version: int
    submission_boundary_detected: bool
    submission_control_text: Optional[str] = None
    autosave_detected: bool
    autosave_signals: list[str] = Field(default_factory=list)
    iframe_inventory: list[dict[str, Any]] = Field(default_factory=list)
    shadow_dom_inventory: list[dict[str, Any]] = Field(default_factory=list)
    viewport_metadata: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    is_immutable: bool = True
    is_stale: bool = False
    observation_timestamp: datetime
    steps: list[FormStepSchema] = Field(default_factory=list)
    fields: list[FormFieldSchema] = Field(default_factory=list)
    conditions: list[FormConditionSchema] = Field(default_factory=list)


class FieldMappingCandidateSchema(BaseModel):
    id: str
    candidate_source: str
    source_record_id: Optional[str] = None
    proposed_value_preview: Optional[str] = None
    confidence_category: MappingConfidence
    rationale: str
    is_ai_suggested: bool = False
    ai_validation_passed: bool = True
    is_selected: bool = False


class FieldMappingSchema(BaseModel):
    id: str
    snapshot_id: str
    field_id: str
    intent_id: str
    applicant_profile_id: str
    mapping_type: MappingType
    mapping_confidence: MappingConfidence
    source_system: Optional[str] = None
    source_record_id: Optional[str] = None
    source_version: Optional[str] = None
    approved_answer_id: Optional[str] = None
    artifact_id: Optional[str] = None
    selected_option_label: Optional[str] = None
    selected_option_value: Optional[str] = None
    redacted_preview: Optional[str] = None
    value_ref: dict[str, Any] = Field(default_factory=dict)
    explanation: str
    requires_human_review: bool
    requires_sensitive_approval: bool
    review_status: str
    never_filled_verified: bool = True
    version: int = 1
    candidates: list[FieldMappingCandidateSchema] = Field(default_factory=list)


class MappingReviewRequest(BaseModel):
    decision: str = Field(description="approve, correct, reject, mark_sensitive")
    corrected_semantic_category: Optional[SemanticCategory] = None
    corrected_source_system: Optional[str] = None
    corrected_source_record_id: Optional[str] = None
    corrected_selected_option_label: Optional[str] = None
    corrected_selected_option_value: Optional[str] = None
    mark_sensitive: Optional[bool] = None
    actor: str = "user"
    notes: Optional[str] = None


class MissingInformationSchema(BaseModel):
    id: str
    snapshot_id: str
    field_id: str
    question_text: str
    requiredness: FieldRequiredness
    expected_value_type: str
    target_applicant_section: str
    sensitivity_category: Optional[str] = None
    review_priority: str
    suggested_resolution: str
    workflow_link_path: str
    is_resolved: bool


class MappingConflictSchema(BaseModel):
    id: str
    snapshot_id: str
    field_id: str
    conflict_type: str
    description: str
    conflicting_sources: list[dict[str, Any]] = Field(default_factory=list)
    resolution_status: str
    resolved_by: Optional[str] = None


class SensitiveQuestionSchema(BaseModel):
    id: str
    snapshot_id: str
    field_id: str
    sensitivity_category: SensitiveQuestionCategory
    is_voluntary_disclosure: bool
    is_legal_attestation: bool
    auto_fill_blocked: bool = True
    requires_explicit_approval: bool = True
    legal_notice_text: Optional[str] = None
    approval_gate_id: Optional[str] = None
    resolution_status: str


class ReviewQueueItemSchema(BaseModel):
    id: str
    inspection_id: str
    snapshot_id: str
    field_id: Optional[str] = None
    mapping_id: Optional[str] = None
    review_reason: str
    title: str
    details: str
    priority: str
    status: str
    reviewer_actor: Optional[str] = None
    resolution_notes: Optional[str] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime


class Stage33HandoffContract(BaseModel):
    """Typed contract emitted by Stage 32 for Stage 33 (Authorized Form Completion).
    Notice: Stage 33 must independently revalidate live locators, current form structure,
    and permissions prior to performing any interaction. Stage 32 never fills or submits.
    """

    contract_version: str = "32.1.0"
    intent_id: str
    dossier_id: Optional[str] = None
    dossier_version: Optional[int] = None
    canonical_job_id: str
    canonical_job_version: str
    portal_session_id: str
    portal_id: str
    approved_origin: str
    form_snapshot_id: str
    form_version: int
    current_step_key: str
    observed_step_graph: dict[str, Any] = Field(default_factory=dict)
    coverage_state: FormCoverageState
    field_count: int
    required_field_count: int
    mapped_field_count: int
    locator_candidates_count: int
    visual_grounding_refs: list[str] = Field(default_factory=list)
    approved_answer_refs: list[str] = Field(default_factory=list)
    document_artifact_refs: list[str] = Field(default_factory=list)
    sensitive_approval_requirements: list[str] = Field(default_factory=list)
    missing_information_ids: list[str] = Field(default_factory=list)
    unresolved_conflicts_count: int = 0
    readiness_state: Stage33ReadinessState
    authorization_grant_ref: Optional[str] = None
    checkpoint_refs: list[str] = Field(default_factory=list)
    requires_live_revalidation_in_stage33: bool = True
    submission_authorized_in_stage32: bool = False
    completion_executed_in_stage32: bool = False


class FormReadinessReportSchema(BaseModel):
    id: str
    snapshot_id: str
    inspection_id: str
    intent_id: str
    readiness_state: Stage33ReadinessState
    coverage_state: FormCoverageState
    observed_step_count: int
    unobserved_steps_exist: bool
    total_observed_fields: int
    required_observed_fields: int
    mapped_fields_count: int
    missing_fields_count: int
    sensitive_questions_count: int
    conditional_branches_count: int
    unknown_controls_count: int
    locators_valid: bool
    outstanding_reviews_count: int
    blockers: list[str] = Field(default_factory=list)
    stage33_handoff_contract: Stage33HandoffContract
    submission_confirmed: bool = False
    completion_executed: bool = False
    created_at: datetime


class FormInspectionSummarySchema(BaseModel):
    id: str
    intent_id: str
    dossier_id: Optional[str] = None
    form_session_id: str
    portal_id: str
    target_url: str
    inspection_mode: InspectionMode
    status: InspectionStatus
    auth_state: PortalAuthState = PortalAuthState.PUBLICLY_ACCESSIBLE
    coverage_state: FormCoverageState
    readiness_state: Stage33ReadinessState
    active_snapshot_id: Optional[str] = None
    total_fields_count: int
    required_fields_count: int
    mapped_fields_count: int
    missing_fields_count: int
    sensitive_questions_count: int
    conflicts_count: int
    unknown_controls_count: int
    is_cancelled: bool
    submission_confirmed: bool = False
    completion_executed: bool = False
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class FormOverviewStats(BaseModel):
    status: str = "operational"
    active_inspections: int = 0
    total_inspections: int = 0
    forms_inspected: int = 0
    forms_partially_inspected: int = 0
    total_fields_recognized: int = 0
    required_fields_count: int = 0
    unmapped_fields_count: int = 0
    sensitive_questions_count: int = 0
    pending_review_requests: int = 0
    stale_schemas_count: int = 0
    portal_access_failures: int = 0
    forms_filled_count: int = 0  # INVARIANT: Always 0 in Stage 32
    documents_uploaded_count: int = 0  # INVARIANT: Always 0 in Stage 32
    submissions_executed_count: int = 0  # INVARIANT: Always 0 in Stage 32


class FormIntelligenceSettingsConfig(BaseModel):
    default_inspection_mode: InspectionMode = InspectionMode.HYBRID
    enable_visual_fallback: bool = True
    enable_ai_field_classification: bool = False
    screenshot_retention_hours: int = 48
    redact_sensitive_screenshots: bool = True
    passive_portal_mode_enforced: bool = True
    max_steps_per_fixture_exploration: int = 10


class AIFormFieldClassificationContract(BaseModel):
    """Typed output contract required from Stage 11 AI Gateway when classifying ambiguous fields."""

    field_id: str
    proposed_semantic_category: SemanticCategory
    source_evidence: str
    suggested_mapping_key: Optional[str] = None
    uncertainty: str
    sensitivity_category: Optional[SensitiveQuestionCategory] = None
    review_required: bool = True
