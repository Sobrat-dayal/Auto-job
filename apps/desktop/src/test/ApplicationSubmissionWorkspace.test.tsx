import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { ToastProvider } from '@/components/feedback/Toast';
import { ApplicationSubmissionWorkspace } from '@/features/recruitment/application-submission';
import { apiClient } from '@/lib/api-client';

const mockOverview = {
  status: 'operational',
  prepared_awaiting_submission: 1,
  authorized_ready_count: 1,
  pending_approvals_count: 1,
  active_attempts_count: 0,
  confirmed_submissions_count: 2,
  definitively_failed_count: 0,
  unknown_outcomes_count: 1,
  duplicate_blocks_count: 1,
  receipts_count: 2,
  budget_daily_remaining: 18,
};

const mockIntent = {
  id: 'sub_intent_1',
  application_intent_id: 'intent_1',
  completion_session_id: 'comp_1',
  owner_id: 'default_user',
  applicant_profile_id: 'prof_1',
  canonical_job_id: 'job_1',
  recruitment_cycle_ref: 'cycle_2026',
  employer_id: 'emp_1',
  employer_name: 'Nova Robotics',
  job_title: 'Staff Systems Engineer',
  portal_id: 'portal_greenhouse',
  portal_origin: 'https://boards.greenhouse.io',
  approved_destination_url: 'https://boards.greenhouse.io/nova/jobs/1',
  dossier_id: 'dos_1',
  dossier_version: 1,
  form_snapshot_id: 'snap_1',
  form_version: 1,
  policy_version: 'v1',
  career_strategy_id: 'strat_1',
  duplicate_protection_key: 'dp_key_1',
  authorization_mode: 'bounded_autonomous' as const,
  authorization_state: 'approved',
  submission_state: 'authorization_valid' as const,
  active_attempt_id: null,
  active_preflight_report_id: 'pref_1',
  active_reservation_id: null,
  version: 1,
  error_message: null,
  confirmed_submitted_at: null,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const mockReceipt = {
  id: 'rec_1',
  submission_intent_id: 'sub_intent_1',
  application_intent_id: 'intent_1',
  attempt_id: 'att_1',
  applicant_profile_id: 'prof_1',
  canonical_job_id: 'job_1',
  employer_name: 'Nova Robotics',
  portal_id: 'portal_greenhouse',
  confirmation_id: 'CONF-98765',
  evidence_ref: 'ev_1',
  document_versions: [],
  verification_state: 'externally_verified' as const,
  is_user_reported: false,
  report_summary: 'Thank you for applying; confirmation CONF-98765 issued.',
  stage35_handoff: {
    contract_version: '34.1.0',
    submission_intent_id: 'sub_intent_1',
    application_intent_id: 'intent_1',
    canonical_job_id: 'job_1',
    canonical_job_version: 'v1',
    employer_name: 'Nova Robotics',
    applicant_profile_ref: 'prof_1',
    submission_attempt_id: 'att_1',
    submission_outcome: 'confirmed_submitted' as const,
    portal_id: 'portal_greenhouse',
    resume_version: 'v2',
    dossier_version: 1,
    authorization_ref: 'grant_1',
    duplicate_protection_key: 'dp_key_1',
    reconciliation_state: 'none',
  },
  submitted_at: new Date().toISOString(),
  created_at: new Date().toISOString(),
};

const mockReconciliation = {
  id: 'recon_1',
  submission_intent_id: 'sub_intent_1',
  attempt_id: 'att_unknown_1',
  uncertainty_reason: 'Network timeout immediately after Submit click.',
  last_known_action: 'dispatched_awaiting_confirmation',
  result_state: 'still_unknown' as const,
  next_permitted_action: 'run_authorized_reconciliation',
  checks: [],
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const renderWorkspace = () => {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <ToastProvider>
          <ApplicationSubmissionWorkspace />
        </ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
};

describe('ApplicationSubmissionWorkspace (Stage 34)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(apiClient, 'getSubmissionStatus').mockResolvedValue(mockOverview);
    vi.spyOn(apiClient, 'listSubmissionIntents').mockResolvedValue([mockIntent]);
    vi.spyOn(apiClient, 'getSubmissionAuthorization').mockResolvedValue({
      submission_intent_id: 'sub_intent_1',
      authorization_mode: 'bounded_autonomous',
      authorized: true,
      requires_explicit_approval: false,
      grant_ref: 'grant_1',
      emergency_stop_active: false,
      reason: 'Standing grant verified',
    });
    vi.spyOn(apiClient, 'getLatestSubmissionPreflight').mockResolvedValue({
      id: 'pref_1',
      submission_intent_id: 'sub_intent_1',
      outcome: 'passed',
      summary: 'All 24 final submission preflight checks passed.',
      version_bindings: { dossier_version: 1, form_version: 1 },
      blockers: [],
      warnings: [],
      passed_checks_count: 24,
      failed_checks_count: 0,
      is_invalidated: false,
      expires_at: new Date().toISOString(),
      checks: [
        {
          check_number: 1,
          check_key: 'live_job_active',
          title: 'Canonical Job Active',
          passed: true,
          severity: 'blocker',
          outcome_code: 'ok',
          evidence_summary: 'Job active',
          evidence_refs: {},
        },
      ],
      created_at: new Date().toISOString(),
    });
    vi.spyOn(apiClient, 'listSubmissionApprovals').mockResolvedValue([]);
    vi.spyOn(apiClient, 'listSubmissionAttempts').mockResolvedValue([]);
    vi.spyOn(apiClient, 'listSubmissionReceipts').mockResolvedValue([mockReceipt]);
    vi.spyOn(apiClient, 'listReconciliationCases').mockResolvedValue([mockReconciliation]);
    vi.spyOn(apiClient, 'listDuplicateChecks').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getSubmissionBudgets').mockResolvedValue({
      daily_limit: 20,
      daily_confirmed: 2,
      daily_reserved: 0,
      daily_remaining: 18,
      weekly_limit: 80,
      weekly_confirmed: 2,
      weekly_remaining: 78,
      employer_limit: 2,
      platform_limit: 15,
      unknown_outcomes_holding_budget: 1,
      employer_counts: {},
      platform_counts: {},
      active_reservations_count: 0,
    });
    vi.spyOn(apiClient, 'getSubmissionSettings').mockResolvedValue({
      default_autonomy_mode: 'manual_approval',
      max_daily_submissions: 20,
      max_weekly_submissions: 80,
      max_per_employer_period: 2,
      max_per_platform_period: 15,
      max_concurrent_submissions: 2,
      preflight_ttl_seconds: 600,
      capture_confirmation_screenshot: true,
      block_possible_duplicates: true,
      allow_official_provider_api: true,
      require_explicit_legal_attestation_scope: true,
    });
  });

  it('renders Stage 34 overview, intent queue, and KPI cards', async () => {
    renderWorkspace();
    expect(screen.getByText('Controlled Job Application Submission')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Staff Systems Engineer/)).toBeInTheDocument();
    });
    expect(screen.getByText('Authorized Ready')).toBeInTheDocument();
    expect(screen.getByText('Outcome Unknown (Hold)')).toBeInTheDocument();
  });

  it('switches to Final Preflight, Receipts, and Reconciliation tabs cleanly', async () => {
    renderWorkspace();
    await waitFor(() => {
      expect(screen.getByText(/Staff Systems Engineer/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Final Preflight (24)'));
    await waitFor(() => {
      expect(screen.getByText(/1\. Canonical Job Active/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Confirmation & Receipts'));
    await waitFor(() => {
      expect(screen.getByText('ExternallyVerified')).toBeInTheDocument();
      expect(screen.getAllByText(/CONF-98765/).length).toBeGreaterThanOrEqual(1);
    });

    fireEvent.click(screen.getByText('Unknown Outcomes & Recovery'));
    await waitFor(() => {
      expect(screen.getByText(/Network timeout immediately after Submit click/)).toBeInTheDocument();
      expect(screen.getByText(/Confirm Not Submitted/)).toBeInTheDocument();
    });
  });
});
