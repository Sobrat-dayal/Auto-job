import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ToastProvider } from '@/components/feedback/Toast';
import { ApplicationPreparationWorkspace } from '@/features/recruitment/application-preparation/ApplicationPreparationWorkspace';

// Mock apiClient methods
vi.mock('@/lib/api-client', () => ({
  apiClient: {
    getPreparationOverview: vi.fn().mockResolvedValue({
      total_intents: 10,
      active_intents: 4,
      dossiers_in_progress: 2,
      locally_prepared_dossiers: 5,
      needs_information_count: 0,
      needs_approval_count: 1,
      plans_ready_count: 3,
      waiting_for_future_stage_count: 3,
      failed_tasks_count: 0,
      recent_events: [],
      system_readiness: 'operational',
      external_submissions_attempted: 0,
      external_submissions_confirmed: 0,
    }),
    listIntents: vi.fn().mockResolvedValue({
      items: [
        {
          id: 'intent_12345678',
          owner_id: 'user_1',
          applicant_profile_id: 'profile_1',
          applicant_snapshot_version: 'v1',
          canonical_job_id: 'job_87654321',
          canonical_job_version: 'v1',
          preparation_mode: 'autonomous',
          status: 'plan_ready',
          idempotency_key: 'intent:profile_1:job_87654321',
          version: 1,
          created_at: '2026-11-20T10:00:00Z',
          updated_at: '2026-11-20T10:05:00Z',
        },
      ],
      total: 1,
      limit: 50,
      offset: 0,
    }),
    listDossiers: vi.fn().mockResolvedValue([
      {
        id: 'dossier_12345678',
        intent_id: 'intent_12345678',
        version_number: 1,
        status: 'complete',
        applicant_snapshot_ref: { full_name: 'Test Applicant' },
        canonical_job_ref: { company_name: 'Stripe', title: 'Backend Engineer' },
        destination_url: 'https://careers.stripe.com/apply',
        is_destination_verified: true,
        selected_resume_id: 'resume_1',
        selected_cover_letter_id: 'letter_1',
        portfolio_links: [],
        is_stale: false,
        created_at: '2026-11-20T10:01:00Z',
        updated_at: '2026-11-20T10:02:00Z',
      },
    ]),
    listPreparationApprovals: vi.fn().mockResolvedValue([
      {
        id: 'appr_1',
        intent_id: 'intent_12345678',
        gate_type: 'sensitive_decision',
        title: 'Work Authorization Confirmation',
        reason: 'Requires legal attestation of US work authorization.',
        scope: { job_id: 'job_87654321' },
        status: 'pending',
        created_at: '2026-11-20T10:02:00Z',
      },
    ]),
    listPreparationTasks: vi.fn().mockResolvedValue([]),
    evaluateReadiness: vi.fn().mockResolvedValue({
      id: 'eval_1',
      intent_id: 'intent_12345678',
      readiness_state: 'prepared_with_outstanding_reviews',
      local_preparation_ready: true,
      dossier_complete: true,
      plan_valid: true,
      required_reviews_resolved: false,
      future_capabilities_available: false,
      future_action_authorized: false,
      submission_confirmed: false,
      explanation_summary: 'Local package prepared; sensitive declarations require human decision.',
      checks: [
        {
          id: 'chk_applicant',
          category: 'applicant_data',
          status: 'passed',
          title: 'Applicant Identity & Contact',
          message: 'Verified profile snapshot v1 bound.',
        },
      ],
      created_at: '2026-11-20T10:03:00Z',
      updated_at: '2026-11-20T10:03:00Z',
    }),
    getWorkflowPlan: vi.fn().mockResolvedValue(null),
    createIntent: vi.fn().mockResolvedValue({ id: 'intent_new', is_new: true }),
    prepareDossierForIntent: vi.fn().mockResolvedValue({ id: 'dossier_new' }),
    createWorkflowPlan: vi.fn().mockResolvedValue({ id: 'plan_new', total_steps: 10 }),
    executeLocalPlan: vi.fn().mockResolvedValue({ id: 'plan_new', completed_local_steps: 7 }),
    recordPreparationApprovalDecision: vi.fn().mockResolvedValue({ id: 'appr_1', status: 'approved' }),
    exportDossier: vi.fn().mockResolvedValue({ status: 'exported', export_path: 'storage/exports/dossiers/dossier_1/manifest.json' }),
  },
}));

describe('ApplicationPreparationWorkspace', () => {
  const renderComponent = () => {
    const queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
      },
    });
    return render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <ApplicationPreparationWorkspace />
        </ToastProvider>
      </QueryClientProvider>
    );
  };

  it('renders overview header and KPI metrics', async () => {
    renderComponent();
    expect(screen.getByText('Application Preparation & Workflow')).toBeInTheDocument();
    expect(screen.getByText(/External Submissions: 0 \(Prohibited\)/i)).toBeInTheDocument();
    expect(await screen.findByText('Active Preparation Intents')).toBeInTheDocument();
  });

  it('navigates to Application Intents tab and renders intent item', async () => {
    renderComponent();
    const intentsTab = screen.getByRole('tab', { name: /Application Intents/i });
    fireEvent.click(intentsTab);
    expect(await screen.findByText('intent_1...')).toBeInTheDocument();
  });

  it('navigates to Dossiers tab and renders dossier card', async () => {
    renderComponent();
    const dossiersTab = screen.getByRole('tab', { name: /Dossiers/i });
    fireEvent.click(dossiersTab);
    expect(await screen.findByText('Stripe - Backend Engineer')).toBeInTheDocument();
  });

  it('navigates to Approval Center tab and displays pending approval gate', async () => {
    renderComponent();
    const approvalsTab = screen.getByRole('tab', { name: /Approval Center/i });
    fireEvent.click(approvalsTab);
    expect(await screen.findByText('Work Authorization Confirmation')).toBeInTheDocument();
  });
});
