import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { ToastProvider } from '@/components/feedback/Toast';
import { ApplicationCompletionWorkspace } from '@/features/recruitment/application-completion';
import { apiClient } from '@/lib/api-client';

const mockOverview = {
  status: 'operational',
  active_sessions: 1,
  total_sessions: 1,
  sessions_filling: 0,
  sessions_partially_completed: 0,
  sessions_paused: 0,
  sessions_failed: 0,
  ready_for_stage34_handoff_count: 1,
  fields_verified_total: 6,
  files_attached_confirmed_count: 1,
  validation_errors_total: 0,
  pending_sensitive_approvals: 0,
  pending_reviews_count: 1,
  submissions_executed_count: 0,
};

const mockSession = {
  id: 'comp_sess_1',
  intent_id: 'intent_1',
  owner_id: 'default_user',
  applicant_profile_id: 'prof_1',
  applicant_snapshot_version: 'v1',
  dossier_id: 'dos_1',
  dossier_version: 1,
  canonical_job_id: 'job_1',
  canonical_job_version: 'v1',
  employer_name: 'Acme Systems',
  job_title: 'Senior Distributed Engineer',
  form_snapshot_id: 'snap_1',
  form_version: 1,
  portal_id: 'greenhouse',
  portal_origin: 'https://boards.greenhouse.io',
  approved_destination_url: 'https://boards.greenhouse.io/acme/jobs/1',
  current_url: 'https://boards.greenhouse.io/acme/jobs/1',
  policy_version: 'v1',
  authorization_grant_refs: ['grant_1'],
  active_plan_version: 1,
  current_step_key: 'step_1',
  execution_mode: 'hybrid',
  state: 'ready_for_submission_handoff' as const,
  auth_state: 'publicly_accessible',
  is_fixture_mode: true,
  fields_filled_count: 6,
  fields_verified_count: 6,
  attachments_verified_count: 1,
  pending_reviews_count: 0,
  validation_errors_count: 0,
  submission_boundary_locked: true,
  submitted_in_stage33: false,
  submission_confirmed: false,
  ready_for_stage34_handoff: true,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const renderWorkspace = () => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <MemoryRouter>
          <ApplicationCompletionWorkspace />
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>
  );
};

describe('ApplicationCompletionWorkspace (Stage 33)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(apiClient, 'getCompletionStatus').mockResolvedValue(mockOverview);
    vi.spyOn(apiClient, 'listCompletionSessions').mockResolvedValue([mockSession]);
    vi.spyOn(apiClient, 'listIntents').mockResolvedValue({ items: [], total: 0, limit: 50, offset: 0 });
    vi.spyOn(apiClient, 'listCompletionReviewQueue').mockResolvedValue([
      {
        id: 'rev_1',
        session_id: 'comp_sess_1',
        intent_id: 'intent_1',
        review_type: 'sensitive_approval_required',
        title: 'Approval Required: Legal Attestation',
        details: 'Explicit user confirmation required.',
        priority: 'critical',
        status: 'pending',
        created_at: new Date().toISOString(),
      },
    ]);
    vi.spyOn(apiClient, 'getCompletionSettings').mockResolvedValue({
      prefer_deterministic_dom: true,
      enable_visual_fallback: true,
      max_concurrent_completions: 2,
      capture_verification_screenshots: true,
      redact_sensitive_values: true,
      allow_authorized_autosave: true,
      strict_submission_boundary_locked: true,
    });
    vi.spyOn(apiClient, 'getCompletionFields').mockResolvedValue([
      {
        id: 'act_1',
        session_id: 'comp_sess_1',
        form_step_key: 'step_1',
        field_id: 'fld_1',
        field_key: 'email',
        field_label: 'Email Address',
        control_type: 'email_input',
        semantic_category: 'email',
        capability_id: 'application.form.fill.email',
        value_source_system: 'stage21_applicant_profile',
        data_classification: 'applicant_factual',
        redacted_value_preview: 'alex@example.com',
        selected_locator: '#email',
        execution_method: 'dom_structural',
        side_effect_type: 'browser_local_input',
        status: 'verified',
        verification_state: 'verified_exact',
        requires_review: false,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
    ]);
    vi.spyOn(apiClient, 'getCompletionAttachments').mockResolvedValue([
      {
        id: 'att_1',
        session_id: 'comp_sess_1',
        intent_id: 'intent_1',
        applicant_profile_id: 'prof_1',
        field_id: 'fld_res',
        document_type: 'resume',
        artifact_id: 'res_1',
        artifact_version: 'v1',
        filename: 'Alex_Mercer_Resume.pdf',
        file_format: 'pdf',
        mime_type: 'application/pdf',
        file_size_bytes: 20480,
        upload_status: 'upload_completed_where_confirmed',
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
    ]);
    vi.spyOn(apiClient, 'getCompletionValidation').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getCompletionPreSubmission').mockResolvedValue({
      id: 'rep_1',
      session_id: 'comp_sess_1',
      intent_id: 'intent_1',
      dossier_version: 1,
      form_version: 1,
      current_portal_url: 'https://boards.greenhouse.io/acme/jobs/1',
      current_step_key: 'step_1',
      readiness_state: 'ready_for_stage34_review',
      fields_verified_count: 6,
      fields_incomplete_count: 0,
      uploads_verified_count: 1,
      uploads_incomplete_count: 0,
      validation_errors_count: 0,
      outstanding_reviews_count: 0,
      unknown_outcomes_count: 0,
      submission_boundary_locked: true,
      submission_executed: false,
      checks: [
        {
          check_number: 20,
          check_key: 'submission_boundary_intact',
          title: 'Submission boundary strictly locked in Stage 33',
          passed: true,
          severity: 'blocking',
          evidence_summary: 'No final submit executed.',
        },
      ],
      stage34_handoff_contract: {
        contract_version: '33.1.0',
        intent_id: 'intent_1',
        completion_session_id: 'comp_sess_1',
        canonical_job_id: 'job_1',
        approved_application_destination: 'https://boards.greenhouse.io/acme/jobs/1',
        form_snapshot_id: 'snap_1',
        form_version: 1,
        current_form_step: 'step_1',
        submission_boundary_control: 'LOCKED_NO_SUBMISSION_IN_STAGE33',
        pre_submission_report_id: 'rep_1',
        readiness_state: 'ready_for_stage34_review',
        submitted_in_stage33: false,
        submission_confirmed: false,
        requires_live_revalidation_in_stage34: true,
      },
      created_at: new Date().toISOString(),
    });
    vi.spyOn(apiClient, 'getCompletionSideEffects').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getCompletionCheckpoints').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getCompletionConditionalBranches').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getCompletionNavigationHistory').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getCompletionSensitiveApprovals').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getCompletionHistory').mockResolvedValue([]);
  });

  it('renders Stage 33 overview with zero submission guarantee and queue item', async () => {
    renderWorkspace();
    expect(await screen.findByText('Autonomous Application Form Completion')).toBeInTheDocument();
    expect(screen.getByText(/Submissions Executed: 0 \(Stage 34 Boundary\)/)).toBeInTheDocument();
    expect(await screen.findByText('Senior Distributed Engineer')).toBeInTheDocument();
  });

  it('navigates across Field Inspector, Attachments, and Pre-Submission without rendering a final Submit button', async () => {
    renderWorkspace();
    await screen.findByText('Senior Distributed Engineer');

    fireEvent.click(screen.getByText('Live Preview & Fields'));
    expect(await screen.findByText('Email Address')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Documents & Uploads'));
    expect(await screen.findByText('Alex_Mercer_Resume.pdf')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Pre-Submission & Validation'));
    await waitFor(() => {
      expect(screen.getByText('Ready for Stage 34 submission review')).toBeInTheDocument();
      expect(screen.getByText('Boundary Locked: No Submit Button in Stage 33')).toBeInTheDocument();
    });
  });

  it('renders Sensitive Approval Center without bulk legal attestation approve shortcut', async () => {
    renderWorkspace();
    fireEvent.click(await screen.findByText('Sensitive Approval Center'));
    expect(await screen.findByText('Approval Required: Legal Attestation')).toBeInTheDocument();
    expect(screen.queryByText(/Approve All Legal/i)).not.toBeInTheDocument();
  });
});
