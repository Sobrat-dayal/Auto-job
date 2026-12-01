/**
 * Shared TypeScript Contracts for Stage 34:
 * Authorized Autonomous Job Application Submission Engine
 */

export type SubmissionIntentState =
  | 'created'
  | 'awaiting_preflight'
  | 'preflight_running'
  | 'preflight_failed'
  | 'awaiting_authorization'
  | 'authorization_valid'
  | 'reserved'
  | 'ready_to_submit'
  | 'submitting'
  | 'awaiting_outcome'
  | 'confirmed_submitted'
  | 'definitively_not_submitted'
  | 'outcome_unknown'
  | 'requires_reconciliation'
  | 'blocked_by_policy'
  | 'blocked_as_duplicate'
  | 'suspended'
  | 'cancelled_before_submission'
  | 'failed_before_submission';

export type SubmissionAuthorizationMode =
  | 'manual_approval'
  | 'bounded_autonomous'
  | 'preparation_only'
  | 'suspended'
  | 'emergency_stop';

export type PreflightOutcome =
  | 'passed'
  | 'passed_with_warnings'
  | 'needs_applicant_review'
  | 'needs_sensitive_approval'
  | 'needs_authorization'
  | 'needs_form_revalidation'
  | 'upload_uncertain'
  | 'job_unavailable'
  | 'blocked_by_policy'
  | 'blocked_as_duplicate'
  | 'existing_submission_unknown'
  | 'destination_mismatch'
  | 'failed';

export type SubmissionExecutionMethod =
  | 'browser_ui'
  | 'official_provider_api'
  | 'accessibility'
  | 'visual_fallback';

export type DispatchState =
  | 'not_dispatched'
  | 'dispatched_awaiting_outcome'
  | 'response_received';

export type SubmissionOutcomeClassification =
  | 'confirmed_submitted'
  | 'definitively_not_submitted'
  | 'validation_rejected_before_submission'
  | 'access_rejected'
  | 'authentication_required'
  | 'submission_in_progress'
  | 'outcome_unknown'
  | 'requires_reconciliation';

export type ReconciliationResultState =
  | 'confirmed_previously_submitted'
  | 'confirmed_not_submitted'
  | 'still_unknown'
  | 'needs_user_review'
  | 'reconciliation_blocked'
  | 'requires_authentication'
  | 'portal_unavailable';

export type EvidenceVerificationState =
  | 'externally_verified'
  | 'user_reported'
  | 'uncertain';

export interface SubmissionOverviewStats {
  status: string;
  prepared_awaiting_submission: number;
  authorized_ready_count: number;
  pending_approvals_count: number;
  active_attempts_count: number;
  confirmed_submissions_count: number;
  definitively_failed_count: number;
  unknown_outcomes_count: number;
  duplicate_blocks_count: number;
  receipts_count: number;
  budget_daily_remaining: number;
}

export interface SubmissionIntentItem {
  id: string;
  application_intent_id: string;
  completion_session_id?: string | null;
  owner_id: string;
  applicant_profile_id: string;
  canonical_job_id: string;
  recruitment_cycle_ref: string;
  employer_id?: string | null;
  employer_name?: string | null;
  job_title?: string | null;
  portal_id: string;
  portal_origin: string;
  approved_destination_url: string;
  dossier_id?: string | null;
  dossier_version: number;
  form_snapshot_id?: string | null;
  form_version: number;
  policy_version: string;
  career_strategy_id?: string | null;
  duplicate_protection_key: string;
  authorization_mode: SubmissionAuthorizationMode;
  authorization_state: string;
  submission_state: SubmissionIntentState;
  active_attempt_id?: string | null;
  active_preflight_report_id?: string | null;
  active_reservation_id?: string | null;
  version: number;
  error_message?: string | null;
  confirmed_submitted_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SubmissionIntentCreatePayload {
  application_intent_id: string;
  completion_session_id?: string | null;
  recruitment_cycle_ref?: string;
  authorization_mode?: SubmissionAuthorizationMode | null;
  target_url?: string | null;
  is_fixture_mode?: boolean;
  html_fixture_content?: string | null;
}

export interface SubmissionPreflightCheckItem {
  check_number: number;
  check_key: string;
  title: string;
  passed: boolean;
  severity: string;
  outcome_code: string;
  evidence_summary: string;
  evidence_refs: Record<string, unknown>;
}

export interface SubmissionPreflightReportData {
  id: string;
  submission_intent_id: string;
  outcome: PreflightOutcome;
  summary: string;
  version_bindings: Record<string, unknown>;
  blockers: string[];
  warnings: string[];
  passed_checks_count: number;
  failed_checks_count: number;
  is_invalidated: boolean;
  invalidation_reason?: string | null;
  expires_at: string;
  checks: SubmissionPreflightCheckItem[];
  created_at: string;
}

export interface SubmissionAuthorizationStatusData {
  submission_intent_id: string;
  authorization_mode: SubmissionAuthorizationMode;
  authorized: boolean;
  requires_explicit_approval: boolean;
  grant_ref?: string | null;
  grant_scope_summary?: string | null;
  emergency_stop_active: boolean;
  reason: string;
  pending_approval_id?: string | null;
}

export interface SubmissionApprovalItem {
  id: string;
  submission_intent_id: string;
  applicant_profile_id: string;
  employer_name: string;
  canonical_job_id: string;
  portal_origin: string;
  dossier_version: number;
  authorization_mode: SubmissionAuthorizationMode;
  submission_action: string;
  grant_ref?: string | null;
  sensitive_statement_hashes: string[];
  scope: Record<string, unknown>;
  decision: string;
  actor: string;
  notes?: string | null;
  is_revoked: boolean;
  expires_at?: string | null;
  decided_at?: string | null;
  created_at: string;
}

export interface SubmissionAttemptItem {
  id: string;
  submission_intent_id: string;
  attempt_number: number;
  retry_parent_attempt_id?: string | null;
  applicant_profile_id: string;
  canonical_job_id: string;
  employer_name: string;
  portal_id: string;
  destination_url: string;
  browser_session_id?: string | null;
  form_version: number;
  payload_fingerprint: string;
  grant_ref: string;
  worker_lease_id?: string | null;
  execution_method: SubmissionExecutionMethod | string;
  idempotency_key?: string | null;
  provider_supports_idempotency: boolean;
  current_state: string;
  dispatch_state: DispatchState;
  outcome_classification?: SubmissionOutcomeClassification | null;
  outcome_summary?: string | null;
  confirmation_id_observed?: string | null;
  is_historical_immutable: boolean;
  started_at: string;
  dispatched_at?: string | null;
  completed_at?: string | null;
}

export interface ConfirmationEvidenceItem {
  id: string;
  attempt_id: string;
  employer_name: string;
  canonical_job_id: string;
  portal_id: string;
  observed_url: string;
  evidence_type: string;
  authoritative_message: string;
  extracted_identifier?: string | null;
  identifier_absent: boolean;
  screenshot_path?: string | null;
  evidence_hash: string;
  verification_state: EvidenceVerificationState;
  observed_at: string;
}

export interface Stage35HandoffContractData {
  contract_version: string;
  submission_intent_id: string;
  application_intent_id: string;
  canonical_job_id: string;
  canonical_job_version: string;
  employer_id?: string | null;
  employer_name: string;
  career_strategy_ref?: string | null;
  applicant_profile_ref: string;
  submission_attempt_id: string;
  submission_outcome: SubmissionOutcomeClassification;
  confirmation_evidence_ref?: string | null;
  employer_application_id?: string | null;
  actual_submission_timestamp?: string | null;
  portal_id: string;
  resume_version: string;
  cover_letter_version?: string | null;
  dossier_version: number;
  authorization_ref: string;
  duplicate_protection_key: string;
  reconciliation_state: string;
}

export interface SubmissionReceiptItem {
  id: string;
  submission_intent_id: string;
  application_intent_id: string;
  attempt_id: string;
  applicant_profile_id: string;
  canonical_job_id: string;
  employer_name: string;
  portal_id: string;
  confirmation_id?: string | null;
  evidence_ref?: string | null;
  document_versions: Array<Record<string, unknown>>;
  verification_state: EvidenceVerificationState;
  is_user_reported: boolean;
  report_summary: string;
  stage35_handoff: Stage35HandoffContractData;
  submitted_at: string;
  created_at: string;
}

export interface ReconciliationCaseItem {
  id: string;
  submission_intent_id: string;
  attempt_id: string;
  uncertainty_reason: string;
  last_known_action: string;
  result_state: ReconciliationResultState;
  next_permitted_action: string;
  last_checked_at?: string | null;
  resolved_by?: string | null;
  resolution_notes?: string | null;
  checks: Array<Record<string, unknown>>;
  created_at: string;
  updated_at: string;
}

export interface DuplicateCheckItem {
  id: string;
  submission_intent_id: string;
  applicant_profile_id: string;
  canonical_job_id: string;
  duplicate_protection_key: string;
  history_classification: string;
  has_duplicate_blocker: boolean;
  related_job_ids: string[];
  related_attempt_ids: string[];
  reason: string;
  checked_at: string;
}

export interface SubmissionBudgetSnapshotData {
  daily_limit: number;
  daily_confirmed: number;
  daily_reserved: number;
  daily_remaining: number;
  weekly_limit: number;
  weekly_confirmed: number;
  weekly_remaining: number;
  employer_limit: number;
  platform_limit: number;
  unknown_outcomes_holding_budget: number;
  employer_counts: Record<string, number>;
  platform_counts: Record<string, number>;
  active_reservations_count: number;
}

export interface SubmissionSettingsData {
  default_autonomy_mode: SubmissionAuthorizationMode;
  max_daily_submissions: number;
  max_weekly_submissions: number;
  max_per_employer_period: number;
  max_per_platform_period: number;
  max_concurrent_submissions: number;
  preflight_ttl_seconds: number;
  capture_confirmation_screenshot: boolean;
  block_possible_duplicates: boolean;
  allow_official_provider_api: boolean;
  require_explicit_legal_attestation_scope: boolean;
}
