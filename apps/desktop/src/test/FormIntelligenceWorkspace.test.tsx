import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ToastProvider } from '@/components/feedback/Toast';
import { FormIntelligenceWorkspace } from '@/features/recruitment/form-intelligence/FormIntelligenceWorkspace';

vi.mock('@/lib/api-client', () => ({
  apiClient: {
    getFormIntelligenceStatus: vi.fn().mockResolvedValue({
      status: 'operational',
      active_inspections: 0,
      total_inspections: 2,
      forms_inspected: 1,
      forms_partially_inspected: 1,
      total_fields_recognized: 8,
      required_fields_count: 5,
      unmapped_fields_count: 1,
      sensitive_questions_count: 2,
      pending_review_requests: 1,
      stale_schemas_count: 0,
      portal_access_failures: 0,
      forms_filled_count: 0,
      documents_uploaded_count: 0,
      submissions_executed_count: 0,
    }),
    listApplicationPortals: vi.fn().mockResolvedValue([
      {
        id: 'portal_greenhouse',
        provider_id: 'greenhouse',
        display_name: 'Greenhouse Application Forms',
        support_category: 'verified_supported',
        host_patterns: ['boards.greenhouse.io'],
        supported_observation_methods: ['structural', 'hybrid'],
        known_form_patterns: {},
        auth_requirement: 'publicly_accessible',
        navigation_limitations: [],
        supported_field_types: ['text_input'],
        unsupported_behaviors: [],
        tested_form_versions: [],
        is_enabled: true,
        version: 1,
      },
    ]),
    listFormInspections: vi.fn().mockResolvedValue([
      {
        id: 'insp_1',
        intent_id: 'intent_1',
        dossier_id: 'dossier_1',
        form_session_id: 'fs_1',
        portal_id: 'portal_greenhouse',
        target_url: 'https://boards.greenhouse.io/acme/jobs/1',
        inspection_mode: 'hybrid',
        status: 'needs_review',
        auth_state: 'publicly_accessible',
        coverage_state: 'full_form_observed',
        readiness_state: 'needs_sensitive_approval',
        active_snapshot_id: 'snap_1',
        total_fields_count: 4,
        required_fields_count: 3,
        mapped_fields_count: 2,
        missing_fields_count: 0,
        sensitive_questions_count: 1,
        conflicts_count: 0,
        unknown_controls_count: 0,
        is_cancelled: false,
        submission_confirmed: false,
        completion_executed: false,
        created_at: '2026-11-30T10:00:00Z',
        updated_at: '2026-11-30T10:01:00Z',
      },
    ]),
    listIntents: vi.fn().mockResolvedValue({
      items: [{ id: 'intent_1', status: 'prepared' }],
      total: 1,
    }),
    getFormReviewQueue: vi.fn().mockResolvedValue([
      {
        id: 'rv_1',
        inspection_id: 'insp_1',
        snapshot_id: 'snap_1',
        review_reason: 'sensitive_question',
        title: 'Work Authorization Confirmation',
        details: 'Requires explicit human approval.',
        priority: 'high',
        status: 'pending',
        created_at: '2026-11-30T10:01:00Z',
      },
    ]),
    getFormDiagnostics: vi.fn().mockResolvedValue({
      engine_status: 'operational',
      stage_boundary: 'stage_32_read_only_inspection_only',
      recent_audit_events: [],
    }),
    getFormIntelligenceSettings: vi.fn().mockResolvedValue({
      default_inspection_mode: 'hybrid',
      enable_visual_fallback: true,
      enable_ai_field_classification: false,
      screenshot_retention_hours: 48,
      redact_sensitive_screenshots: true,
      passive_portal_mode_enforced: true,
      max_steps_per_fixture_exploration: 10,
    }),
    getFormSnapshot: vi.fn().mockResolvedValue({
      id: 'snap_1',
      inspection_id: 'insp_1',
      form_session_id: 'fs_1',
      portal_id: 'portal_greenhouse',
      intent_id: 'intent_1',
      page_url: 'https://boards.greenhouse.io/acme/jobs/1',
      current_step_key: 'step_1',
      form_fingerprint: 'abcd1234',
      version_number: 1,
      coverage_state: 'full_form_observed',
      submission_boundary_detected: true,
      autosave_detected: false,
      autosave_signals: [],
      iframe_inventory: [],
      shadow_dom_inventory: [],
      limitations: [],
      is_stale: false,
      observation_timestamp: '2026-11-30T10:00:30Z',
      steps: [
        {
          id: 'st_1',
          step_key: 'step_1',
          step_name: 'Primary Form',
          step_order: 1,
          is_current: true,
          is_observed: true,
          is_review_step: false,
          is_submission_boundary: true,
          exploration_restricted: true,
          navigation_controls: [],
          sections: ['Personal Info'],
        },
      ],
      fields: [
        {
          id: 'fld_email',
          snapshot_id: 'snap_1',
          field_key: 'email',
          section_name: 'Personal Info',
          original_tag: 'input',
          control_type: 'email_input',
          semantic_category: 'email',
          question_text: 'Email Address',
          requiredness: 'explicitly_required',
          hybrid_confidence: 'structurally_and_visually_confirmed',
          is_visible: true,
          is_enabled: true,
          is_conditional: false,
          is_sensitive: false,
          is_legal_attestation: false,
          is_voluntary_disclosure: false,
          is_submission_control: false,
          side_effect_risk: 'pure_observation',
          is_in_shadow_dom: false,
          shadow_host_accessible: true,
          iframe_accessible: true,
          limitations: [],
          labels: [{ id: 'l1', resolution_source: 'native_for', label_text: 'Email Address', qualifier_tokens: [], is_primary: true }],
          options: [],
          validation_rules: [{ id: 'v1', rule_type: 'required', rule_value: 'true', source_attribute: 'required' }],
          locators: [{ id: 'loc1', priority_rank: 1, locator_strategy: 'element_id', locator_value: '#email', shadow_host_chain: [], observation_version: 1, validation_state: 'valid', match_count: 1, is_primary: true, is_stale: false }],
          visual_evidence: [],
          structural_evidence: [],
          order_index: 0,
        },
      ],
      conditions: [],
    }),
    getFormMappings: vi.fn().mockResolvedValue([
      {
        id: 'map_1',
        snapshot_id: 'snap_1',
        field_id: 'fld_email',
        intent_id: 'intent_1',
        applicant_profile_id: 'prof_1',
        mapping_type: 'direct_applicant_field',
        mapping_confidence: 'exact_verified',
        source_system: 'stage21_profile',
        redacted_preview: 'al***@example.com',
        explanation: 'Mapped directly from verified primary email.',
        requires_human_review: false,
        requires_sensitive_approval: false,
        review_status: 'approved',
        never_filled_verified: true,
        version: 1,
      },
    ]),
    getFormMissingInformation: vi.fn().mockResolvedValue([]),
    getFormSensitiveQuestions: vi.fn().mockResolvedValue([]),
    getFormMappingConflicts: vi.fn().mockResolvedValue([]),
    getFormReadinessReport: vi.fn().mockResolvedValue({
      id: 'rd_1',
      snapshot_id: 'snap_1',
      inspection_id: 'insp_1',
      intent_id: 'intent_1',
      readiness_state: 'needs_sensitive_approval',
      coverage_state: 'full_form_observed',
      observed_step_count: 1,
      unobserved_steps_exist: false,
      total_observed_fields: 1,
      required_observed_fields: 1,
      mapped_fields_count: 1,
      missing_fields_count: 0,
      sensitive_questions_count: 1,
      conditional_branches_count: 0,
      unknown_controls_count: 0,
      locators_valid: true,
      outstanding_reviews_count: 1,
      blockers: ['Sensitive approval required'],
      stage33_handoff_contract: { requires_live_revalidation_in_stage33: true },
      submission_confirmed: false,
      completion_executed: false,
      created_at: '2026-11-30T10:01:00Z',
    }),
    inspectApplicationForm: vi.fn(),
    cancelFormInspection: vi.fn(),
    reviewFormMapping: vi.fn(),
  },
}));

describe('FormIntelligenceWorkspace', () => {
  const renderComponent = () => {
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <FormIntelligenceWorkspace />
        </ToastProvider>
      </QueryClientProvider>
    );
  };

  it('renders overview metrics, invariants, and portal registry', async () => {
    renderComponent();
    expect(screen.getByText('Application Form Understanding & Mapping')).toBeInTheDocument();
    expect(await screen.findByText(/Forms Filled: 0 \(Prohibited\)/i)).toBeInTheDocument();
    expect(await screen.findByText('Greenhouse Application Forms')).toBeInTheDocument();
  });

  it('navigates to Form Structure tab and inspects field details', async () => {
    renderComponent();
    const tab = screen.getByRole('tab', { name: /Form Structure & Fields/i });
    fireEvent.click(tab);
    expect(await screen.findByText('Observed Form Structure')).toBeInTheDocument();
    expect(await screen.findByText('Prioritized Locator Candidates')).toBeInTheDocument();
  });

  it('navigates to Applicant Data Mapping tab and displays mapped provenance', async () => {
    renderComponent();
    const tab = screen.getByRole('tab', { name: /Applicant Data Mapping/i });
    fireEvent.click(tab);
    expect(await screen.findByText('Observed Field to Applicant Data Provenance Map')).toBeInTheDocument();
    expect(await screen.findByText(/al\*\*\*@example\.com/i)).toBeInTheDocument();
  });

  it('navigates to Readiness tab and shows Stage 33 handoff boundaries', async () => {
    renderComponent();
    const tab = screen.getByRole('tab', { name: /Readiness & Stage 33/i });
    fireEvent.click(tab);
    expect(await screen.findByText('Stage 33 Readiness & Handoff Verification')).toBeInTheDocument();
    expect(await screen.findByText(/False \(Blocked Stage 32\)/i)).toBeInTheDocument();
  });
});
