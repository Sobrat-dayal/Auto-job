/**
 * AUTONOM Shared Types - Stage 32 Application Form Intelligence & Mapping
 */

export type PortalSupportCategory =
  | 'recognized_provider'
  | 'verified_supported'
  | 'generic_inspectable'
  | 'requires_authentication'
  | 'unsupported'
  | 'access_restricted'
  | 'unknown';

export type PortalAuthState =
  | 'publicly_accessible'
  | 'authentication_required'
  | 'authenticated'
  | 'session_expired'
  | 'mfa_required'
  | 'captcha_encountered'
  | 'access_denied'
  | 'unsupported_authentication';

export type FormInspectionMode =
  | 'structural'
  | 'visual'
  | 'hybrid'
  | 'restricted_read_only'
  | 'fixture_test';

export type FormInspectionStatus =
  | 'created'
  | 'validating_authorization'
  | 'launching_browser'
  | 'loading_portal'
  | 'authentication_required'
  | 'inspecting_dom'
  | 'inspecting_accessibility'
  | 'inspecting_visual_layout'
  | 'reconciling_observations'
  | 'mapping_fields'
  | 'needs_review'
  | 'partially_inspected'
  | 'completed'
  | 'access_restricted'
  | 'failed'
  | 'cancelled'
  | 'stale';

export type FormCoverageState =
  | 'current_step_inspected'
  | 'multiple_steps_inspected'
  | 'full_form_observed'
  | 'additional_steps_unknown'
  | 'navigation_blocked'
  | 'authentication_required'
  | 'conditional_branches_unobserved';

export type HybridConfidenceCategory =
  | 'structurally_verified'
  | 'structurally_and_visually_confirmed'
  | 'accessibility_supported'
  | 'visually_supported'
  | 'ambiguous'
  | 'conflicted'
  | 'not_recognized';

export type Stage33ReadinessState =
  | 'ready_for_authorized_completion'
  | 'ready_for_partial_completion'
  | 'needs_applicant_information'
  | 'needs_sensitive_approval'
  | 'needs_form_review'
  | 'form_structure_incomplete'
  | 'locators_stale'
  | 'portal_access_blocked'
  | 'job_unavailable'
  | 'not_ready';

export interface PortalAdapterDescriptor {
  id: string;
  provider_id: string;
  display_name: string;
  support_category: PortalSupportCategory;
  host_patterns: string[];
  supported_observation_methods: string[];
  known_form_patterns: Record<string, unknown>;
  auth_requirement: PortalAuthState;
  navigation_limitations: string[];
  supported_field_types: string[];
  unsupported_behaviors: string[];
  tested_form_versions: string[];
  is_enabled: boolean;
  version: number;
}

export interface FormInspectRequest {
  target_url?: string;
  inspection_mode?: FormInspectionMode;
  existing_browser_session_id?: string;
  html_fixture_content?: string;
  explore_conditional_fixtures?: boolean;
  explore_multistep_fixtures?: boolean;
  capture_screenshots?: boolean;
  viewport_width?: number;
  viewport_height?: number;
  use_ai_classification?: boolean;
}

export interface FormInspectionSummary {
  id: string;
  intent_id: string;
  dossier_id?: string | null;
  form_session_id: string;
  portal_id: string;
  target_url: string;
  inspection_mode: FormInspectionMode;
  status: FormInspectionStatus;
  auth_state: PortalAuthState;
  coverage_state: FormCoverageState;
  readiness_state: Stage33ReadinessState;
  active_snapshot_id?: string | null;
  total_fields_count: number;
  required_fields_count: number;
  mapped_fields_count: number;
  missing_fields_count: number;
  sensitive_questions_count: number;
  conflicts_count: number;
  unknown_controls_count: number;
  is_cancelled: boolean;
  submission_confirmed: boolean;
  completion_executed: boolean;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface FormOverviewStats {
  status: string;
  active_inspections: number;
  total_inspections: number;
  forms_inspected: number;
  forms_partially_inspected: number;
  total_fields_recognized: number;
  required_fields_count: number;
  unmapped_fields_count: number;
  sensitive_questions_count: number;
  pending_review_requests: number;
  stale_schemas_count: number;
  portal_access_failures: number;
  forms_filled_count: number;
  documents_uploaded_count: number;
  submissions_executed_count: number;
}

export interface FormFieldLabel {
  id: string;
  resolution_source: string;
  label_text: string;
  helper_text?: string | null;
  qualifier_tokens: string[];
  is_primary: boolean;
}

export interface FormFieldOption {
  id: string;
  option_label: string;
  option_value?: string | null;
  option_group?: string | null;
  is_disabled: boolean;
  order_index: number;
}

export interface FormValidationRule {
  id: string;
  rule_type: string;
  rule_value?: string | null;
  source_attribute: string;
}

export interface FormLocatorCandidate {
  id: string;
  priority_rank: number;
  locator_strategy: string;
  locator_value: string;
  frame_origin?: string | null;
  shadow_host_chain: string[];
  observation_version: number;
  validation_state: string;
  match_count: number;
  is_primary: boolean;
  is_stale: boolean;
  stale_reason?: string | null;
}

export interface FormVisualEvidence {
  id: string;
  snapshot_id: string;
  screenshot_path?: string | null;
  coordinates_meta: {
    viewport_width: number;
    viewport_height: number;
    device_pixel_ratio: number;
    zoom_level: number;
    scroll_x: number;
    scroll_y: number;
  };
  bounding_box: Record<string, number>;
  normalized_box: Record<string, number>;
  visible_text?: string | null;
  grounding_confidence: HybridConfidenceCategory;
  is_stale: boolean;
}

export interface FormStructuralEvidence {
  id: string;
  dom_tag: string;
  dom_id?: string | null;
  dom_name?: string | null;
  aria_role?: string | null;
  accessible_name?: string | null;
  accessible_description?: string | null;
  ax_required?: boolean | null;
  ax_disabled?: boolean | null;
  has_contradiction: boolean;
  contradiction_notes?: string | null;
}

export interface FormFieldItem {
  id: string;
  snapshot_id: string;
  step_id?: string | null;
  field_key: string;
  section_name?: string | null;
  original_tag: string;
  control_type: string;
  semantic_category: string;
  question_text: string;
  accessible_name?: string | null;
  requiredness: string;
  hybrid_confidence: HybridConfidenceCategory;
  is_visible: boolean;
  is_enabled: boolean;
  is_conditional: boolean;
  is_sensitive: boolean;
  is_legal_attestation: boolean;
  is_voluntary_disclosure: boolean;
  is_submission_control: boolean;
  side_effect_risk: string;
  is_in_shadow_dom: boolean;
  shadow_host_accessible: boolean;
  iframe_origin?: string | null;
  iframe_accessible: boolean;
  limitations: string[];
  labels: FormFieldLabel[];
  options: FormFieldOption[];
  validation_rules: FormValidationRule[];
  locators: FormLocatorCandidate[];
  visual_evidence: FormVisualEvidence[];
  structural_evidence: FormStructuralEvidence[];
  order_index: number;
}

export interface FormStepItem {
  id: string;
  step_key: string;
  step_name: string;
  step_order: number;
  is_current: boolean;
  is_observed: boolean;
  is_review_step: boolean;
  is_submission_boundary: boolean;
  exploration_restricted: boolean;
  navigation_controls: Record<string, unknown>[];
  sections: string[];
}

export interface FormConditionItem {
  id: string;
  snapshot_id: string;
  source_field_id: string;
  target_field_id: string;
  predicate_operator: string;
  expected_value?: unknown;
  effect_type: string;
  is_observed: boolean;
  evidence_source: string;
}

export interface FormSnapshotData {
  id: string;
  inspection_id: string;
  form_session_id: string;
  portal_id: string;
  intent_id: string;
  page_url: string;
  page_title?: string | null;
  current_step_key: string;
  form_fingerprint: string;
  version_number: number;
  coverage_state: FormCoverageState;
  submission_boundary_detected: boolean;
  submission_control_text?: string | null;
  autosave_detected: boolean;
  autosave_signals: string[];
  iframe_inventory: Record<string, unknown>[];
  shadow_dom_inventory: Record<string, unknown>[];
  limitations: string[];
  is_stale: boolean;
  observation_timestamp: string;
  steps: FormStepItem[];
  fields: FormFieldItem[];
  conditions: FormConditionItem[];
}

export interface FormFieldMappingItem {
  id: string;
  snapshot_id: string;
  field_id: string;
  intent_id: string;
  applicant_profile_id: string;
  mapping_type: string;
  mapping_confidence: string;
  source_system?: string | null;
  source_record_id?: string | null;
  selected_option_label?: string | null;
  selected_option_value?: string | null;
  redacted_preview?: string | null;
  explanation: string;
  requires_human_review: boolean;
  requires_sensitive_approval: boolean;
  review_status: string;
  never_filled_verified: boolean;
  version: number;
}

export interface FormMissingInfoItem {
  id: string;
  snapshot_id: string;
  field_id: string;
  question_text: string;
  requiredness: string;
  expected_value_type: string;
  target_applicant_section: string;
  sensitivity_category?: string | null;
  review_priority: string;
  suggested_resolution: string;
  workflow_link_path: string;
  is_resolved: boolean;
}

export interface FormSensitiveQuestionItem {
  id: string;
  snapshot_id: string;
  field_id: string;
  sensitivity_category: string;
  is_voluntary_disclosure: boolean;
  is_legal_attestation: boolean;
  auto_fill_blocked: boolean;
  requires_explicit_approval: boolean;
  legal_notice_text?: string | null;
  resolution_status: string;
}

export interface FormMappingConflictItem {
  id: string;
  snapshot_id: string;
  field_id: string;
  conflict_type: string;
  description: string;
  conflicting_sources: Record<string, unknown>[];
  resolution_status: string;
}

export interface FormReadinessReportData {
  id: string;
  snapshot_id: string;
  inspection_id: string;
  intent_id: string;
  readiness_state: Stage33ReadinessState;
  coverage_state: FormCoverageState;
  observed_step_count: number;
  unobserved_steps_exist: boolean;
  total_observed_fields: number;
  required_observed_fields: number;
  mapped_fields_count: number;
  missing_fields_count: number;
  sensitive_questions_count: number;
  conditional_branches_count: number;
  unknown_controls_count: number;
  locators_valid: boolean;
  outstanding_reviews_count: number;
  blockers: string[];
  stage33_handoff_contract: Record<string, unknown>;
  submission_confirmed: boolean;
  completion_executed: boolean;
  created_at: string;
}

export interface FormReviewQueueItem {
  id: string;
  inspection_id: string;
  snapshot_id: string;
  field_id?: string | null;
  mapping_id?: string | null;
  review_reason: string;
  title: string;
  details: string;
  priority: string;
  status: string;
  created_at: string;
}

export interface FormIntelligenceSettingsData {
  default_inspection_mode: FormInspectionMode;
  enable_visual_fallback: boolean;
  enable_ai_field_classification: boolean;
  screenshot_retention_hours: number;
  redact_sensitive_screenshots: boolean;
  passive_portal_mode_enforced: boolean;
  max_steps_per_fixture_exploration: number;
}
