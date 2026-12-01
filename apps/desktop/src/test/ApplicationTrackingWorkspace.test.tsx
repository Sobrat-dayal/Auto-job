import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { ToastProvider } from '@/components/feedback/Toast';
import { ApplicationTrackingWorkspace } from '@/features/recruitment/application-tracking';
import { apiClient } from '@/lib/api-client';

const mockOverview = {
  logical_applications_total: 2,
  superseded_duplicates_excluded: 1,
  technical_attempts_total: 3,
  submitted_confirmed_count: 2,
  externally_verified_submitted_count: 1,
  user_reported_submitted_count: 1,
  submission_outcome_unknown_count: 0,
  definitively_failed_count: 0,
  employer_responses_count: 1,
  assessments_count: 0,
  interviews_count: 1,
  offers_count: 0,
  offers_accepted_count: 0,
  hired_confirmed_count: 0,
  rejected_count: 0,
  withdrawn_count: 0,
  active_pipeline_count: 2,
  open_attention_count: 1,
  pending_follow_ups_count: 1,
  status_conflicts_count: 0,
  response_rate: {
    numerator: 1,
    denominator: 2,
    rate_percent: 50.0,
    display_value: '50.0%',
    formula_description: 'responded_logical_apps / confirmed_submitted_logical_apps',
    is_small_sample: true,
    small_sample_threshold: 5,
    caveat: 'Small sample size (n=2 < 5); interpret cautiously.',
  },
  interview_rate: {
    numerator: 1,
    denominator: 2,
    rate_percent: 50.0,
    display_value: '50.0%',
    formula_description: 'interviewed / confirmed',
    is_small_sample: true,
    small_sample_threshold: 5,
  },
  offer_rate: {
    numerator: 0,
    denominator: 2,
    rate_percent: 0.0,
    display_value: '0.0%',
    formula_description: 'offered / confirmed',
    is_small_sample: true,
    small_sample_threshold: 5,
  },
  acceptance_rate: {
    numerator: 0,
    denominator: 0,
    rate_percent: null,
    display_value: 'Not Available',
    formula_description: 'accepted / offers',
    is_small_sample: false,
    small_sample_threshold: 5,
  },
  verified_only_response_rate: {
    numerator: 1,
    denominator: 1,
    rate_percent: 100.0,
    display_value: '100.0%',
    formula_description: 'verified / verified',
    is_small_sample: true,
    small_sample_threshold: 5,
  },
  right_censored_recent_count: 1,
  data_freshness_timestamp: new Date().toISOString(),
};

const mockRecord = {
  id: 'tr_1',
  applicant_profile_id: 'default_user',
  canonical_job_id: 'job_1',
  canonical_job_version: '1',
  employer_name: 'Nova Robotics',
  job_title: 'Staff Systems Engineer',
  portal_id: 'greenhouse',
  source_platform: 'greenhouse',
  tracking_origin: 'autonomous_submission',
  operational_state: 'submitted_confirmed',
  employer_stage: 'interview_invited',
  application_outcome: 'undecided',
  provenance_status: 'externally_verified',
  evidence_quality: 'high',
  job_posting_status: 'active',
  has_status_conflict: false,
  is_duplicate_superseded: false,
  do_not_contact: false,
  is_archived: false,
  submitted_at: new Date().toISOString(),
  latest_activity_at: new Date().toISOString(),
  projection_version: 2,
  version: 1,
  metadata: {},
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const mockDetail = {
  record: mockRecord,
  projection: { events_applied_count: 2 },
  submission_links: [],
  events: [
    {
      id: 'ev_1',
      tracking_record_id: 'tr_1',
      sequence_number: 1,
      event_type: 'recruitment.tracking.record_created',
      event_timestamp: new Date().toISOString(),
      ingested_at: new Date().toISOString(),
      source_kind: 'stage34_submission',
      provenance: 'externally_verified',
      evidence_quality: 'high',
      actor: 'system',
      employer_stage_after: 'application_received',
      payload: {},
      checksum: 'abc',
    },
  ],
  stage_history: [],
  status_observations: [],
  responses: [],
  assessments: [],
  interviews: [],
  offers: [],
  withdrawals: [],
  notes: [],
  tags: [],
  attention_items: [],
  follow_ups: [],
  duplicates: [],
};

describe('ApplicationTrackingWorkspace (Stage 35)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(apiClient, 'getTrackingOverview').mockResolvedValue(mockOverview as any);
    vi.spyOn(apiClient, 'listTrackingRecords').mockResolvedValue({
      items: [mockRecord as any],
      total: 1,
      limit: 100,
      offset: 0,
    });
    vi.spyOn(apiClient, 'getTrackingRecordDetail').mockResolvedValue(mockDetail as any);
    vi.spyOn(apiClient, 'listTrackingAttention').mockResolvedValue([
      {
        id: 'att_1',
        tracking_record_id: 'tr_1',
        category: 'stale_application',
        priority: 'normal',
        title: 'Pending status follow-up',
        reason: 'Application awaiting recruiter feedback',
        status: 'open',
      },
    ]);
    vi.spyOn(apiClient, 'listTrackingFollowUps').mockResolvedValue([
      {
        id: 'fu_1',
        tracking_record_id: 'tr_1',
        eligibility_state: 'eligible_user_review_required',
        queue_status: 'queued',
        reason: '7 days elapsed',
        suggested_message_draft: 'Hello Nova Robotics Hiring Team...',
        outbound_sending_supported: false,
      },
    ]);
    vi.spyOn(apiClient, 'listTrackingDuplicates').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getTrackingAnalyticsFunnel').mockResolvedValue({
      funnel_steps: [
        { step: 'Logical Applications', count: 2 },
        { step: 'Confirmed Submitted', count: 2 },
      ],
    });
    vi.spyOn(apiClient, 'getTrackingAnalyticsCohorts').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getTrackingAnalyticsDimension').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getTrackingAgentProductivity').mockResolvedValue({
      confirmed_logical_submissions: 2,
    });
    vi.spyOn(apiClient, 'getTrackingAging').mockResolvedValue({
      waiting_undecided_total: 1,
      age_buckets: { '0_6_days': 1, '7_13_days': 0, '14_29_days': 0, '30_plus_days': 0 },
    });
    vi.spyOn(apiClient, 'getTrackingSettings').mockResolvedValue({
      portal_monitoring_enabled: true,
      portal_check_interval_minutes: 360,
      respect_rate_limits: true,
      stale_application_days: 14,
      default_follow_up_days: 7,
      small_sample_threshold: 5,
      notify_in_app: true,
      notify_windows_desktop: true,
      privacy_sanitize_notifications: true,
    });
    vi.spyOn(apiClient, 'getTrackingDiagnostics').mockResolvedValue({
      status: 'operational',
      open_quality_issues: 0,
      source_health: [],
      worker_checkpoints: [],
    });
  });

  const renderWorkspace = (initialPath = '/recruitment/application-tracking') => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[initialPath]}>
          <ToastProvider>
            <ApplicationTrackingWorkspace />
          </ToastProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );
  };

  it('renders Stage 35 overview KPIs and Kanban pipeline board', async () => {
    renderWorkspace();
    expect(await screen.findByText('Application Tracking, Pipeline & Recruitment Analytics')).toBeInTheDocument();
    expect(await screen.findByText('Logical Applications')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Pipeline Board'));
    expect(await screen.findByText('Staff Systems Engineer')).toBeInTheDocument();
    expect(screen.getByText('Nova Robotics')).toBeInTheDocument();
  });

  it('switches across analytics funnel with zero-denominator Not Available & attention follow-up guardrails', async () => {
    renderWorkspace('/recruitment/analytics');
    expect(await screen.findByText('Logical Application Funnel')).toBeInTheDocument();
    expect(await screen.findByText('Not Available')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Attention & Follow-Ups'));
    expect(await screen.findByText('Pending status follow-up')).toBeInTheDocument();
    expect(await screen.findByText(/Automated outbound sending is disabled in Stage 35/i)).toBeInTheDocument();
  });
});
