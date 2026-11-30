/**
 * Shared TypeScript Contracts for Stage 33:
 * Autonomous Job Application Form Completion & Pre-Submission Verification Engine
 */

export type CompletionSessionState =
  | 'created'
  | 'validating_inputs'
  | 'validating_authorization'
  | 'opening_portal'
  | 'revalidating_form'
  | 'ready_to_fill'
  | 'filling_fields'
  | 'uploading_approved_documents'
  | 'validating_current_step'
  | 'navigating_authorized_steps'
  | 'waiting_for_information'
  | 'waiting_for_approval'
  | 'waiting_for_browser_interaction'
  | 'waiting_for_authentication'
  | 'paused'
  | 'recovering'
  | 'form_completed'
  | 'pre_submission_verification'
  | 'ready_for_submission_handoff'
  | 'partially_completed'
  | 'failed'
  | 'cancelled'
  | 'stale';

export type FieldActionStatus =
  | 'pending'
  | 'validating'
  | 'ready'
  | 'executing'
  | 'verification_pending'
  | 'verified'
  | 'partially_verified'
  | 'requires_review'
  | 'blocked'
  | 'failed'
  | 'outcome_unknown'
  | 'skipped'
  | 'cancelled';

export type VerificationOutcomeState =
  | 'verified_exact'
  | 'verified_normalized_equivalent'
  | 'visually_supported'
  | 'partially_verified'
  | 'validation_failed'
  | 'unexpected_value'
  | 'unknown'
  | 'not_verifiable';

export type UploadOutcomeState =
  | 'pending'
  | 'file_selected_locally'
  | 'upload_started'
  | 'upload_completed_where_confirmed'
  | 'upload_pending'
  | 'upload_failed'
  | 'outcome_unknown'
  | 'blocked';

export type PreSubmissionReadinessState =
  | 'ready_for_stage34_review'
  | 'completed_with_outstanding_review'
  | 'missing_information'
  | 'sensitive_approval_required'
  | 'validation_errors'
  | 'upload_incomplete'
  | 'form_structure_changed'
  | 'destination_changed'
  | 'job_unavailable'
  | 'authorization_expired'
  | 'form_not_fully_observed'
  | 'external_state_uncertain'
  | 'not_ready';

export interface CompletionSessionCreatePayload {
  intent_id: string;
  form_snapshot_id?: string;
  dossier_id?: string;
  execution_mode?: 'hybrid' | 'structural' | 'visual_assisted';
  is_fixture_mode?: boolean;
  html_fixture_content?: string;
  target_url?: string;
  grant_refs?: string[];
}

export interface CompletionSessionItem {
  id: string;
  intent_id: string;
  owner_id: string;
  applicant_profile_id: string;
  applicant_snapshot_version: string;
  dossier_id?: string | null;
  dossier_version: number;
  canonical_job_id: string;
  canonical_job_version: string;
  employer_id?: string | null;
  employer_name?: string | null;
  job_title?: string | null;
  form_snapshot_id: string;
  form_version: number;
  portal_id: string;
  portal_origin: string;
  approved_destination_url: string;
  current_url: string;
  policy_version: string;
  authorization_grant_refs: string[];
  browser_session_id?: string | null;
  tab_id?: string | null;
  active_plan_id?: string | null;
  active_plan_version: number;
  current_step_key: string;
  execution_mode: string;
  state: CompletionSessionState;
  auth_state: string;
  is_fixture_mode: boolean;
  last_checkpoint_id?: string | null;
  fields_filled_count: number;
  fields_verified_count: number;
  attachments_verified_count: number;
  pending_reviews_count: number;
  validation_errors_count: number;
  submission_boundary_locked: boolean;
  submitted_in_stage33: boolean;
  submission_confirmed: boolean;
  ready_for_stage34_handoff: boolean;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface CompletionFieldActionItem {
  id: string;
  session_id: string;
  plan_step_id?: string | null;
  form_step_key: string;
  field_id: string;
  field_key: string;
  field_label: string;
  control_type: string;
  semantic_category: string;
  capability_id: string;
  value_source_system: string;
  value_source_ref?: string | null;
  data_classification: string;
  redacted_value_preview?: string | null;
  selected_locator?: string | null;
  execution_method: string;
  side_effect_type: string;
  authorization_grant_ref?: string | null;
  status: FieldActionStatus;
  verification_state: VerificationOutcomeState;
  error_message?: string | null;
  requires_review: boolean;
  review_reason?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentAttachmentRecordItem {
  id: string;
  session_id: string;
  intent_id: string;
  applicant_profile_id: string;
  field_id: string;
  document_type: string;
  artifact_id: string;
  artifact_version: string;
  filename: string;
  file_format: string;
  mime_type: string;
  file_size_bytes: number;
  expected_sha256?: string | null;
  actual_sha256?: string | null;
  upload_status: UploadOutcomeState;
  authorization_grant_ref?: string | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SideEffectLedgerItem {
  id: string;
  session_id: string;
  intent_id: string;
  form_step_key: string;
  field_id?: string | null;
  action_type: string;
  side_effect_classification: string;
  authorization_ref?: string | null;
  input_fingerprint: string;
  outcome: string;
  verification_evidence?: string | null;
  retry_state: string;
  started_at: string;
  ended_at?: string | null;
}

export interface CompletionValidationErrorItem {
  id: string;
  session_id: string;
  step_key: string;
  field_id?: string | null;
  error_category: string;
  raw_error_message: string;
  source: string;
  is_correctable: boolean;
  correction_attempted: boolean;
  is_resolved: boolean;
  created_at: string;
}

export interface CompletionCheckpointItem {
  id: string;
  session_id: string;
  milestone_name: string;
  sequence_index: number;
  plan_version: number;
  current_step_key: string;
  form_schema_version: number;
  completed_action_ids: string[];
  field_verifications: Record<string, string>;
  attachment_states: Record<string, string>;
  outstanding_reviews: string[];
  side_effect_refs: string[];
  state_hash: string;
  created_at: string;
}

export interface CompletionReviewItem {
  id: string;
  session_id: string;
  intent_id: string;
  field_action_id?: string | null;
  field_id?: string | null;
  review_type: string;
  title: string;
  details: string;
  priority: string;
  status: string;
  requested_value_preview?: string | null;
  reviewer_actor?: string | null;
  resolution_notes?: string | null;
  resolved_at?: string | null;
  created_at: string;
}

export interface PreSubmissionCheckItem {
  check_number: number;
  check_key: string;
  title: string;
  passed: boolean;
  severity: string;
  evidence_summary: string;
}

export interface Stage34HandoffContractData {
  contract_version: string;
  intent_id: string;
  completion_session_id: string;
  canonical_job_id: string;
  approved_application_destination: string;
  form_snapshot_id: string;
  form_version: number;
  current_form_step: string;
  submission_boundary_control: string;
  pre_submission_report_id: string;
  readiness_state: PreSubmissionReadinessState;
  submitted_in_stage33: boolean;
  submission_confirmed: boolean;
  requires_live_revalidation_in_stage34: boolean;
}

export interface PreSubmissionReportData {
  id: string;
  session_id: string;
  intent_id: string;
  dossier_version: number;
  form_version: number;
  current_portal_url: string;
  current_step_key: string;
  readiness_state: PreSubmissionReadinessState;
  fields_verified_count: number;
  fields_incomplete_count: number;
  uploads_verified_count: number;
  uploads_incomplete_count: number;
  validation_errors_count: number;
  outstanding_reviews_count: number;
  unknown_outcomes_count: number;
  submission_boundary_locked: boolean;
  submission_executed: boolean;
  checks: PreSubmissionCheckItem[];
  stage34_handoff_contract: Stage34HandoffContractData;
  created_at: string;
}

export interface CompletionOverviewStats {
  status: string;
  active_sessions: number;
  total_sessions: number;
  sessions_filling: number;
  sessions_partially_completed: number;
  sessions_paused: number;
  sessions_failed: number;
  ready_for_stage34_handoff_count: number;
  fields_verified_total: number;
  files_attached_confirmed_count: number;
  validation_errors_total: number;
  pending_sensitive_approvals: number;
  pending_reviews_count: number;
  submissions_executed_count: number;
}

export interface CompletionSettingsData {
  prefer_deterministic_dom: boolean;
  enable_visual_fallback: boolean;
  max_concurrent_completions: number;
  capture_verification_screenshots: boolean;
  redact_sensitive_values: boolean;
  allow_authorized_autosave: boolean;
  strict_submission_boundary_locked: boolean;
}
