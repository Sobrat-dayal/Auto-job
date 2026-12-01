/**
 * Shared TypeScript Contracts for Stage 35:
 * Autonomous Job Application Tracking, Pipeline, Outcomes & Recruitment Analytics Engine
 */

export type OperationalState =
  | 'opportunity_identified'
  | 'application_prepared'
  | 'form_completion_in_progress'
  | 'ready_for_submission'
  | 'submission_in_progress'
  | 'submitted_confirmed'
  | 'submission_outcome_unknown'
  | 'submission_failed'
  | 'requires_manual_reconciliation'
  | 'archived_historical';

export type EmployerRecruitmentStage =
  | 'not_yet_known'
  | 'application_received'
  | 'under_review'
  | 'screening_scheduled'
  | 'assessment_invited'
  | 'assessment_completed'
  | 'interview_invited'
  | 'interview_in_progress'
  | 'interview_completed'
  | 'final_round'
  | 'offer_extended'
  | 'closed_rejected'
  | 'closed_withdrawn'
  | 'closed_expired'
  | 'closed_job_removed';

export type ApplicationOutcome =
  | 'undecided'
  | 'offer_received'
  | 'offer_accepted'
  | 'offer_declined'
  | 'hired_confirmed'
  | 'rejected'
  | 'withdrawn_by_applicant'
  | 'expired_no_outcome'
  | 'duplicate_superseded';

export type StatusProvenance =
  | 'externally_verified'
  | 'source_backed'
  | 'user_reported'
  | 'user_confirmed'
  | 'conflicted'
  | 'unknown'
  | 'correction_applied';

export interface TrackingRecordItem {
  id: string;
  applicant_profile_id: string;
  career_strategy_id?: string | null;
  canonical_job_id?: string | null;
  original_canonical_job_id?: string | null;
  canonical_job_version: string;
  employer_id?: string | null;
  employer_name: string;
  job_title: string;
  role_family?: string | null;
  portal_id?: string | null;
  portal_origin?: string | null;
  job_listing_url?: string | null;
  source_platform?: string | null;
  application_intent_id?: string | null;
  submission_intent_id?: string | null;
  latest_submission_attempt_id?: string | null;
  latest_submission_receipt_id?: string | null;
  employer_application_id?: string | null;
  duplicate_protection_key?: string | null;
  dossier_version?: number | null;
  resume_version?: string | null;
  cover_letter_version?: string | null;
  authorization_mode?: string | null;
  authorization_ref?: string | null;
  tracking_origin: string;
  operational_state: OperationalState | string;
  employer_stage: EmployerRecruitmentStage | string;
  application_outcome: ApplicationOutcome | string;
  provenance_status: StatusProvenance | string;
  evidence_quality: string;
  job_posting_status: string;
  has_status_conflict: boolean;
  is_duplicate_superseded: boolean;
  superseded_by_record_id?: string | null;
  logical_cluster_id?: string | null;
  do_not_contact: boolean;
  is_archived: boolean;
  submitted_at?: string | null;
  first_observed_at?: string | null;
  latest_activity_at: string;
  latest_employer_update_at?: string | null;
  outcome_decided_at?: string | null;
  projection_version: number;
  version: number;
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface TrackingListResponseData {
  items: TrackingRecordItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface MetricRateData {
  numerator: number;
  denominator: number;
  rate_percent?: number | null;
  display_value: string;
  formula_description: string;
  is_small_sample: boolean;
  small_sample_threshold: number;
  caveat?: string | null;
}

export interface TrackingAnalyticsOverviewData {
  logical_applications_total: number;
  superseded_duplicates_excluded: number;
  technical_attempts_total: number;
  submitted_confirmed_count: number;
  externally_verified_submitted_count: number;
  user_reported_submitted_count: number;
  submission_outcome_unknown_count: number;
  definitively_failed_count: number;
  employer_responses_count: number;
  assessments_count: number;
  interviews_count: number;
  offers_count: number;
  offers_accepted_count: number;
  hired_confirmed_count: number;
  rejected_count: number;
  withdrawn_count: number;
  active_pipeline_count: number;
  open_attention_count: number;
  pending_follow_ups_count: number;
  status_conflicts_count: number;
  response_rate: MetricRateData;
  interview_rate: MetricRateData;
  offer_rate: MetricRateData;
  acceptance_rate: MetricRateData;
  verified_only_response_rate: MetricRateData;
  right_censored_recent_count: number;
  data_freshness_timestamp: string;
}

export interface TrackingDetailData {
  record: TrackingRecordItem;
  projection: Record<string, unknown>;
  submission_links: Array<Record<string, unknown>>;
  events: Array<{
    id: string;
    tracking_record_id: string;
    sequence_number: number;
    event_type: string;
    event_timestamp: string;
    ingested_at: string;
    source_kind: string;
    provenance: string;
    evidence_quality: string;
    actor: string;
    operational_state_after?: string | null;
    employer_stage_after?: string | null;
    outcome_after?: string | null;
    job_posting_status_after?: string | null;
    payload: Record<string, unknown>;
    checksum: string;
  }>;
  stage_history: Array<{
    id: string;
    dimension: string;
    from_value?: string | null;
    to_value: string;
    provenance: string;
    is_conflict_flagged: boolean;
    effective_at: string;
  }>;
  status_observations: Array<Record<string, unknown>>;
  responses: Array<Record<string, unknown>>;
  assessments: Array<Record<string, unknown>>;
  interviews: Array<Record<string, unknown>>;
  offers: Array<Record<string, unknown>>;
  withdrawals: Array<Record<string, unknown>>;
  notes: Array<Record<string, unknown>>;
  tags: Array<{ id: string; name: string; color: string }>;
  attention_items: Array<Record<string, unknown>>;
  follow_ups: Array<Record<string, unknown>>;
  duplicates: Array<Record<string, unknown>>;
}

export interface TrackingAttentionItem {
  id: string;
  tracking_record_id: string;
  category: string;
  priority: string;
  title: string;
  reason: string;
  recommended_action?: string | null;
  status: string;
  due_at?: string | null;
  resolved_at?: string | null;
  created_at?: string | null;
}

export interface TrackingFollowUpItem {
  id: string;
  tracking_record_id: string;
  eligibility_state: string;
  queue_status: string;
  reason: string;
  suggested_message_draft?: string | null;
  due_at?: string | null;
  snoozed_until?: string | null;
  completed_at?: string | null;
  outbound_sending_supported: boolean;
}

export interface TrackingDuplicateItem {
  id: string;
  primary_record_id: string;
  duplicate_record_id: string;
  relationship_type: string;
  similarity_score: number;
  detection_reason: string;
  resolution_state: string;
  resolved_by?: string | null;
  resolution_notes?: string | null;
  created_at?: string | null;
}

export interface TrackingSettingsData {
  portal_monitoring_enabled: boolean;
  portal_check_interval_minutes: number;
  respect_rate_limits: boolean;
  stale_application_days: number;
  default_follow_up_days: number;
  small_sample_threshold: number;
  notify_in_app: boolean;
  notify_windows_desktop: boolean;
  privacy_sanitize_notifications: boolean;
  updated_at?: string | null;
}
