/**
 * AUTONOM Shared Types - Stage 31 Application Preparation & Workflow
 */

export type ApplicationIntentStatus =
  | 'created'
  | 'validating'
  | 'awaiting_information'
  | 'preparing_materials'
  | 'preparing_dossier'
  | 'evaluating_readiness'
  | 'needs_review'
  | 'ready_for_planning'
  | 'planning'
  | 'plan_ready'
  | 'approved_for_authorized_preparation'
  | 'preparation_completed'
  | 'waiting_for_future_execution_capability'
  | 'stale'
  | 'suspended'
  | 'cancelled'
  | 'failed'
  | 'archived';

export type PreparationMode = 'autonomous' | 'supervised' | 'manual';

export type PreflightResultStatus =
  | 'passed'
  | 'passed_with_warnings'
  | 'requires_review'
  | 'missing_information'
  | 'blocked_by_policy'
  | 'blocked_by_authorization'
  | 'blocked_by_existing_application'
  | 'job_unavailable'
  | 'source_uncertain'
  | 'failed';

export type DocumentType =
  | 'resume'
  | 'cover_letter'
  | 'portfolio'
  | 'transcript'
  | 'certification'
  | 'other';

export type PrivacyClassification =
  | 'public_professional'
  | 'applicant_private'
  | 'sensitive'
  | 'restricted';

export type DocumentApprovalState = 'approved' | 'draft' | 'pending_review' | 'rejected';

export type DocumentValidationStatus = 'valid' | 'missing' | 'corrupt' | 'size_exceeded';

export type AnswerReadinessState =
  | 'approved_reusable'
  | 'draft_available'
  | 'requires_review'
  | 'missing_fact'
  | 'conflicted'
  | 'restricted'
  | 'not_applicable'
  | 'unknown_question';

export type AnswerSensitivityCategory =
  | 'work_auth'
  | 'legal_attestation'
  | 'disability'
  | 'veteran'
  | 'demographic'
  | 'background_check';

export type DossierStatus = 'draft' | 'complete' | 'approved' | 'stale' | 'exported';

export type RequirementType =
  | 'document'
  | 'screening_question'
  | 'qualification'
  | 'work_auth'
  | 'legal_attestation';

export type RequirementFulfillmentStatus =
  | 'fulfilled'
  | 'pending'
  | 'missing'
  | 'review_required'
  | 'blocked';

export type ReadinessState =
  | 'ready_for_local_preparation'
  | 'preparation_in_progress'
  | 'prepared'
  | 'prepared_with_outstanding_reviews'
  | 'needs_information'
  | 'needs_document_approval'
  | 'needs_sensitive_decision'
  | 'needs_authorization'
  | 'blocked_by_policy'
  | 'blocked_by_existing_application'
  | 'job_closed'
  | 'source_uncertain'
  | 'stale'
  | 'failed';

export type ReadinessCategory =
  | 'applicant_data'
  | 'job_identity'
  | 'job_availability'
  | 'eligibility'
  | 'required_documents'
  | 'answer_readiness'
  | 'sensitive_decisions'
  | 'policy_compliance'
  | 'preparation_authorization'
  | 'future_capabilities';

export type ReadinessCheckStatus = 'passed' | 'failed' | 'warning' | 'unknown';

export type WorkflowPlanStatus =
  | 'draft'
  | 'validating'
  | 'plan_ready'
  | 'locally_executing'
  | 'local_preparation_completed'
  | 'waiting_for_future_capability'
  | 'paused'
  | 'stale'
  | 'failed'
  | 'cancelled';

export type StepCapabilityAvailability =
  | 'implemented'
  | 'future_stage'
  | 'unavailable'
  | 'disabled';

export type PreparationSideEffectClass =
  | 'read_only'
  | 'local_computation'
  | 'local_artifact_write'
  | 'local_state_mutation'
  | 'external_read'
  | 'external_draft_mutation'
  | 'external_upload'
  | 'external_submission'
  | 'external_communication'
  | 'sensitive_attestation';

export type WorkflowStepStatus =
  | 'pending'
  | 'ready'
  | 'executing'
  | 'completed'
  | 'skipped'
  | 'failed'
  | 'blocked_on_future_stage';

export type ApprovalGateType =
  | 'resume_approval'
  | 'cover_letter_approval'
  | 'fact_confirmation'
  | 'missing_info'
  | 'sensitive_decision'
  | 'destination_verification'
  | 'policy_exception'
  | 'future_upload_gate'
  | 'future_submission_gate';

export type PreparationApprovalStatus = 'pending' | 'approved' | 'denied' | 'expired' | 'revoked';

export interface IntentResponse {
  id: string;
  owner_id: string;
  applicant_profile_id: string;
  applicant_snapshot_version: string;
  canonical_job_id: string;
  canonical_job_version: string;
  career_strategy_id?: string | null;
  policy_version: string;
  opportunity_queue_ref?: string | null;
  job_intelligence_version?: string | null;
  match_evaluation_id?: string | null;
  recruitment_cycle_ref?: string | null;
  preparation_mode: PreparationMode;
  status: ApplicationIntentStatus;
  active_dossier_id?: string | null;
  active_plan_id?: string | null;
  idempotency_key: string;
  cancellation_reason?: string | null;
  failure_reason?: string | null;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface IntentCreateRequest {
  applicant_profile_id: string;
  canonical_job_id: string;
  career_strategy_id?: string;
  opportunity_queue_ref?: string;
  preparation_mode?: PreparationMode;
  idempotency_key?: string;
}

export interface PreflightCheckItem {
  check_name: string;
  status: ReadinessCheckStatus;
  category: ReadinessCategory;
  message: string;
  evidence_source?: string | null;
  is_blocking: boolean;
}

export interface ApplicationPreflightReport {
  id: string;
  intent_id: string;
  overall_result: PreflightResultStatus;
  summary: string;
  checks: PreflightCheckItem[];
  blocking_reasons: string[];
  warnings: string[];
  created_at: string;
}

export interface DocumentManifestItem {
  id: string;
  manifest_id: string;
  document_type: DocumentType;
  artifact_id?: string | null;
  artifact_version?: string | null;
  artifact_path?: string | null;
  filename: string;
  format: string;
  content_hash?: string | null;
  file_size_bytes?: number | null;
  is_required: boolean;
  privacy_classification: PrivacyClassification;
  approval_state: DocumentApprovalState;
  future_upload_authorized: boolean;
  validation_status: DocumentValidationStatus;
  validation_message?: string | null;
  created_at: string;
}

export interface DocumentManifestResponse {
  id: string;
  dossier_id: string;
  total_documents: number;
  is_complete: boolean;
  has_missing_mandatory: boolean;
  items: DocumentManifestItem[];
  created_at: string;
  updated_at: string;
}

export interface AnswerManifestItem {
  id: string;
  manifest_id: string;
  question_key: string;
  question_text: string;
  answer_text?: string | null;
  answer_source: string;
  provenance_reference?: string | null;
  readiness_state: AnswerReadinessState;
  is_sensitive: boolean;
  sensitivity_category?: AnswerSensitivityCategory | null;
  approval_status: string;
  confidence_score: number;
  created_at: string;
}

export interface AnswerManifestResponse {
  id: string;
  dossier_id: string;
  total_answers: number;
  has_unresolved_sensitive: boolean;
  has_missing_facts: boolean;
  items: AnswerManifestItem[];
  created_at: string;
  updated_at: string;
}

export interface DossierRequirementItem {
  id: string;
  dossier_id: string;
  requirement_type: RequirementType;
  title: string;
  description?: string | null;
  is_mandatory: boolean;
  fulfillment_status: RequirementFulfillmentStatus;
  evidence_reference?: string | null;
  created_at: string;
}

export interface DossierResponse {
  id: string;
  intent_id: string;
  version_number: number;
  status: DossierStatus;
  applicant_snapshot_ref: Record<string, any>;
  canonical_job_ref: Record<string, any>;
  destination_url?: string | null;
  is_destination_verified: boolean;
  selected_resume_id?: string | null;
  selected_resume_version?: string | null;
  selected_resume_hash?: string | null;
  selected_cover_letter_id?: string | null;
  selected_cover_letter_version?: string | null;
  portfolio_links: Array<Record<string, any>>;
  export_path?: string | null;
  is_stale: boolean;
  stale_reason?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReadinessCheckItem {
  id: string;
  category: ReadinessCategory;
  status: ReadinessCheckStatus;
  title: string;
  message: string;
  evidence_source?: string | null;
  resolution_hint?: string | null;
}

export interface ReadinessEvaluationResponse {
  id: string;
  intent_id: string;
  readiness_state: ReadinessState;
  local_preparation_ready: boolean;
  dossier_complete: boolean;
  plan_valid: boolean;
  required_reviews_resolved: boolean;
  future_capabilities_available: boolean;
  future_action_authorized: boolean;
  submission_confirmed: boolean;
  explanation_summary: string;
  checks: ReadinessCheckItem[];
  created_at: string;
  updated_at: string;
}

export interface ApplicationWorkflowStepResponse {
  id: string;
  plan_id: string;
  step_key: string;
  step_title: string;
  capability_id: string;
  capability_availability: StepCapabilityAvailability;
  side_effect_class: PreparationSideEffectClass;
  status: WorkflowStepStatus;
  order_index: number;
  requires_approval: boolean;
  approval_status: string;
  timeout_seconds: number;
  retry_count: number;
  max_retries: number;
  idempotency_key: string;
  dependencies: string[];
  output_summary: Record<string, any>;
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface WorkflowPlanResponse {
  id: string;
  intent_id: string;
  dossier_id: string;
  version_number: number;
  plan_status: WorkflowPlanStatus;
  total_steps: number;
  completed_local_steps: number;
  is_valid: boolean;
  validation_error?: string | null;
  steps: ApplicationWorkflowStepResponse[];
  created_at: string;
  updated_at: string;
}

export interface ApprovalRequirementResponse {
  id: string;
  intent_id: string;
  gate_type: ApprovalGateType;
  title: string;
  reason: string;
  scope: Record<string, any>;
  status: PreparationApprovalStatus;
  decision_actor?: string | null;
  decision_note?: string | null;
  decided_at?: string | null;
  expires_at?: string | null;
  created_at: string;
}

export interface ApprovalDecisionRequest {
  decision: PreparationApprovalStatus;
  actor?: string;
  note?: string;
}

export interface PreparationTaskResponse {
  id: string;
  intent_id: string;
  plan_id?: string | null;
  task_type: string;
  status: string;
  current_step_id?: string | null;
  worker_id?: string | null;
  attempt_number: number;
  progress_percent: number;
  last_checkpoint_id?: string | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
  completed_at?: string | null;
}

export interface PreparationCheckpointResponse {
  id: string;
  task_id: string;
  step_name: string;
  state_snapshot: Record<string, any>;
  created_at: string;
}

export interface PreparationOverviewStats {
  total_intents: number;
  active_intents: number;
  dossiers_in_progress: number;
  locally_prepared_dossiers: number;
  needs_information_count: number;
  needs_approval_count: number;
  plans_ready_count: number;
  waiting_for_future_stage_count: number;
  failed_tasks_count: number;
  recent_events: Array<Record<string, any>>;
  system_readiness: string;
  external_submissions_attempted: number;
  external_submissions_confirmed: number;
}

export interface PreparationSettingsConfig {
  auto_prepare_eligible_jobs: boolean;
  max_active_preparations: number;
  max_daily_preparations: number;
  require_manual_resume_approval: boolean;
  require_manual_cover_letter_approval: boolean;
  auto_export_packages: boolean;
  updated_at?: string | null;
}
