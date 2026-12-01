import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  FileCheck2,
  History,
  Layers,
  Lock,
  Pause,
  Play,
  RefreshCw,
  Send,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { apiClient } from '@/lib/api-client';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { ModuleHeader, ModulePage, ModuleTabs } from '@/components/module';
import { useToast } from '@/components/feedback/Toast';
import {
  DuplicatesAndBudgetsPanel,
  FinalPreflightReportPanel,
  ReceiptsAndEvidencePanel,
  ReconciliationAndRecoveryPanel,
  SubmissionApprovalsPanel,
} from './components/SubmissionSubPanels';
import type {
  DuplicateCheckItem,
  ReconciliationCaseItem,
  SubmissionApprovalItem,
  SubmissionAttemptItem,
  SubmissionAuthorizationStatusData,
  SubmissionBudgetSnapshotData,
  SubmissionIntentItem,
  SubmissionOverviewStats,
  SubmissionPreflightReportData,
  SubmissionReceiptItem,
  SubmissionSettingsData,
} from '@autonom/shared-types';

export const ApplicationSubmissionWorkspace: React.FC = () => {
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const [activeTab, setActiveTab] = useState<string>('overview');
  const [selectedIntentId, setSelectedIntentId] = useState<string | null>(null);
  const [newAppIntentId, setNewAppIntentId] = useState<string>('');
  const [newCompletionSessionId, setNewCompletionSessionId] = useState<string>('');
  const [manualText, setManualText] = useState<string>('');
  const [manualConfId, setManualConfId] = useState<string>('');

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['application-submission'] });
  };

  const { data: overview } = useQuery<SubmissionOverviewStats>({
    queryKey: ['application-submission', 'overview'],
    queryFn: () => apiClient.getSubmissionStatus(),
    refetchInterval: 5000,
  });

  const { data: intents = [] } = useQuery<SubmissionIntentItem[]>({
    queryKey: ['application-submission', 'intents'],
    queryFn: () => apiClient.listSubmissionIntents(),
  });

  const activeIntent = intents.find((i) => i.id === selectedIntentId) || intents[0] || null;

  const { data: preflightReport } = useQuery<SubmissionPreflightReportData | null>({
    queryKey: ['application-submission', 'preflight', activeIntent?.id],
    queryFn: async () => {
      if (!activeIntent?.active_preflight_report_id) return null;
      return apiClient.getLatestSubmissionPreflight(activeIntent.id);
    },
    enabled: Boolean(activeIntent?.id && activeIntent?.active_preflight_report_id),
  });

  const { data: authStatus } = useQuery<SubmissionAuthorizationStatusData | null>({
    queryKey: ['application-submission', 'auth', activeIntent?.id],
    queryFn: async () => {
      if (!activeIntent?.id) return null;
      return apiClient.getSubmissionAuthorization(activeIntent.id);
    },
    enabled: Boolean(activeIntent?.id),
  });

  const { data: approvals = [] } = useQuery<SubmissionApprovalItem[]>({
    queryKey: ['application-submission', 'approvals'],
    queryFn: () => apiClient.listSubmissionApprovals(),
  });

  const { data: attempts = [] } = useQuery<SubmissionAttemptItem[]>({
    queryKey: ['application-submission', 'attempts'],
    queryFn: () => apiClient.listSubmissionAttempts(),
  });

  const { data: receipts = [] } = useQuery<SubmissionReceiptItem[]>({
    queryKey: ['application-submission', 'receipts'],
    queryFn: () => apiClient.listSubmissionReceipts(),
  });

  const { data: reconciliationCases = [] } = useQuery<ReconciliationCaseItem[]>({
    queryKey: ['application-submission', 'reconciliation'],
    queryFn: () => apiClient.listReconciliationCases(),
  });

  const { data: duplicates = [] } = useQuery<DuplicateCheckItem[]>({
    queryKey: ['application-submission', 'duplicates'],
    queryFn: () => apiClient.listDuplicateChecks(),
  });

  const { data: budgets } = useQuery<SubmissionBudgetSnapshotData>({
    queryKey: ['application-submission', 'budgets'],
    queryFn: () => apiClient.getSubmissionBudgets(),
  });

  const { data: settingsData } = useQuery<SubmissionSettingsData>({
    queryKey: ['application-submission', 'settings'],
    queryFn: () => apiClient.getSubmissionSettings(),
  });

  const { data: diagnostics } = useQuery<Record<string, unknown>>({
    queryKey: ['application-submission', 'diagnostics'],
    queryFn: () => apiClient.getSubmissionDiagnostics(),
    enabled: activeTab === 'diagnostics',
  });

  const createIntentMutation = useMutation({
    mutationFn: () =>
      apiClient.createSubmissionIntent({
        application_intent_id: newAppIntentId.trim(),
        completion_session_id: newCompletionSessionId.trim() || undefined,
      }),
    onSuccess: (created) => {
      setSelectedIntentId(created.id);
      setNewAppIntentId('');
      addToast({ title: 'Intent Created', message: 'Submission intent queued safely.', type: 'success' });
      invalidateAll();
    },
    onError: (err: Error) => addToast({ title: 'Create Failed', message: err.message, type: 'error' }),
  });

  const runPreflightMutation = useMutation({
    mutationFn: (id: string) => apiClient.runSubmissionPreflight(id),
    onSuccess: (res) => {
      addToast({
        title: 'Final Preflight Completed',
        message: `Preflight outcome: ${res.outcome}`,
        type: res.outcome === 'passed' ? 'success' : 'info',
      });
      invalidateAll();
    },
    onError: (err: Error) => addToast({ title: 'Preflight Failed', message: err.message, type: 'error' }),
  });

  const requestApprovalMutation = useMutation({
    mutationFn: (id: string) => apiClient.requestSubmissionApproval(id),
    onSuccess: () => {
      addToast({ title: 'Approval Requested', message: 'Submission approval pending review.', type: 'success' });
      invalidateAll();
    },
    onError: (err: Error) => addToast({ title: 'Approval Request Failed', message: err.message, type: 'error' }),
  });

  const decideApprovalMutation = useMutation({
    mutationFn: (args: { approvalId: string; decision: 'approved' | 'rejected' | 'revoked' }) =>
      apiClient.decideSubmissionApproval(args.approvalId, { decision: args.decision }),
    onSuccess: () => {
      addToast({ title: 'Decision Recorded', message: 'Submission authorization updated.', type: 'success' });
      invalidateAll();
    },
    onError: (err: Error) => addToast({ title: 'Decision Failed', message: err.message, type: 'error' }),
  });

  const executeMutation = useMutation({
    mutationFn: (id: string) => apiClient.executeSubmission(id),
    onSuccess: (att) => {
      addToast({
        title: 'Submission Attempt Finished',
        message: `Outcome: ${att.outcome_classification || att.current_state}`,
        type: att.outcome_classification === 'confirmed_submitted' ? 'success' : 'info',
      });
      invalidateAll();
    },
    onError: (err: Error) => addToast({ title: 'Execution Blocked', message: err.message, type: 'error' }),
  });

  const pauseMutation = useMutation({
    mutationFn: (id: string) => apiClient.pauseSubmission(id),
    onSuccess: () => {
      addToast({ title: 'Paused', message: 'Paused safely before external dispatch.', type: 'info' });
      invalidateAll();
    },
    onError: (err: Error) => addToast({ title: 'Pause Failed', message: err.message, type: 'error' }),
  });

  const cancelMutation = useMutation({
    mutationFn: (id: string) => apiClient.cancelSubmission(id),
    onSuccess: () => {
      addToast({ title: 'Cancelled', message: 'Cancelled before external submission.', type: 'info' });
      invalidateAll();
    },
    onError: (err: Error) => addToast({ title: 'Cancel Blocked', message: err.message, type: 'error' }),
  });

  const reconcileMutation = useMutation({
    mutationFn: (args: {
      caseId: string;
      payload: { manual_outcome?: string; portal_dashboard_html?: string; notes?: string };
    }) => apiClient.runReconciliationCheck(args.caseId, args.payload),
    onSuccess: (res) => {
      addToast({
        title: 'Reconciliation Updated',
        message: `State: ${res.result_state}`,
        type: 'success',
      });
      invalidateAll();
    },
    onError: (err: Error) => addToast({ title: 'Reconciliation Error', message: err.message, type: 'error' }),
  });

  const manualRecordMutation = useMutation({
    mutationFn: (args: { intentId: string; text: string; confId?: string }) =>
      apiClient.recordManualSubmission(args.intentId, {
        confirmation_text: args.text,
        confirmation_id: args.confId || undefined,
      }),
    onSuccess: () => {
      setManualText('');
      setManualConfId('');
      addToast({
        title: 'Manual Submission Saved',
        message: 'Recorded cleanly as UserReported evidence.',
        type: 'success',
      });
      invalidateAll();
    },
    onError: (err: Error) => addToast({ title: 'Manual Record Failed', message: err.message, type: 'error' }),
  });

  const tabItems = [
    { id: 'overview', label: 'Overview & Queue', icon: Send },
    { id: 'preflight', label: 'Final Preflight (24)', icon: ShieldCheck },
    { id: 'approvals', label: 'Approval Center', icon: Lock, badge: approvals.filter((a) => a.decision === 'pending').length || undefined },
    { id: 'receipts', label: 'Confirmation & Receipts', icon: FileCheck2, badge: receipts.length || undefined },
    { id: 'reconciliation', label: 'Unknown Outcomes & Recovery', icon: AlertTriangle, badge: reconciliationCases.filter((c) => c.result_state === 'still_unknown').length || undefined },
    { id: 'duplicates_budgets', label: 'Duplicates & Budgets', icon: Layers },
    { id: 'diagnostics', label: 'Policies & Diagnostics', icon: History },
  ];

  return (
    <ModulePage>
      <ModuleHeader
        title="Controlled Job Application Submission"
        description="Final 24-check preflight, scoped Stage 14 grant & approval gates, atomic duplicate locks, single-dispatch execution, evidence capture, and safe reconciliation."
        icon={Send}
        stageTag="Stage 34"
        badgeLabel={`Confirmed: ${overview?.confirmed_submissions_count ?? 0}`}
        badgeVariant="outline"
        actions={
          <Button variant="outline" size="sm" onClick={invalidateAll}>
            <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
            Refresh State
          </Button>
        }
      />

      {/* 8 KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
        <Card className="bg-surface-secondary/50 border-border/60">
          <CardContent className="p-3.5">
            <div className="text-[11px] text-text-secondary">Prepared / Awaiting</div>
            <div className="text-xl font-bold text-text-primary mt-0.5">
              {overview?.prepared_awaiting_submission ?? 0}
            </div>
          </CardContent>
        </Card>
        <Card className="bg-surface-secondary/50 border-border/60">
          <CardContent className="p-3.5">
            <div className="text-[11px] text-text-secondary">Authorized Ready</div>
            <div className="text-xl font-bold text-accent-cyan mt-0.5">
              {overview?.authorized_ready_count ?? 0}
            </div>
          </CardContent>
        </Card>
        <Card className="bg-surface-secondary/50 border-border/60">
          <CardContent className="p-3.5">
            <div className="text-[11px] text-text-secondary">Confirmed Submitted</div>
            <div className="text-xl font-bold text-emerald-400 mt-0.5">
              {overview?.confirmed_submissions_count ?? 0}
            </div>
          </CardContent>
        </Card>
        <Card className="bg-surface-secondary/50 border-border/60">
          <CardContent className="p-3.5">
            <div className="text-[11px] text-text-secondary">Outcome Unknown (Hold)</div>
            <div className="text-xl font-bold text-amber-400 mt-0.5">
              {overview?.unknown_outcomes_count ?? 0}
            </div>
          </CardContent>
        </Card>
      </div>

      <ModuleTabs tabs={tabItems} activeTab={activeTab} onTabChange={setActiveTab} className="mb-4" />

      {activeTab === 'overview' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <Card className="bg-surface-secondary/40 border-border/60 lg:col-span-2">
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Submission Queue & Intents</CardTitle>
              <CardDescription>
                Create or select a prepared intent, run final 24-check preflight, verify grants, and trigger single controlled submission.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap gap-2">
                <input
                  type="text"
                  placeholder="Stage 31 Application Intent ID..."
                  value={newAppIntentId}
                  onChange={(e) => setNewAppIntentId(e.target.value)}
                  className="flex-1 min-w-[200px] rounded bg-background px-3 py-1.5 text-xs border border-border/60"
                />
                <input
                  type="text"
                  placeholder="Optional Stage 33 Session ID..."
                  value={newCompletionSessionId}
                  onChange={(e) => setNewCompletionSessionId(e.target.value)}
                  className="flex-1 min-w-[180px] rounded bg-background px-3 py-1.5 text-xs border border-border/60"
                />
                <Button
                  size="sm"
                  disabled={!newAppIntentId.trim() || createIntentMutation.isPending}
                  onClick={() => createIntentMutation.mutate()}
                >
                  Queue Prepared Application
                </Button>
              </div>

              <div className="space-y-2">
                {intents.length === 0 ? (
                  <div className="text-xs text-text-secondary py-8 text-center">
                    No submission intents queued yet. Queue an approved Stage 31/33 application above.
                  </div>
                ) : (
                  intents.map((item) => (
                    <div
                      key={item.id}
                      onClick={() => setSelectedIntentId(item.id)}
                      className={`cursor-pointer rounded-md p-3 border text-xs transition-colors ${
                        activeIntent?.id === item.id
                          ? 'bg-accent-cyan/10 border-accent-cyan/60'
                          : 'bg-background/40 border-border/40 hover:border-border'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="font-medium text-text-primary">
                          {item.employer_name || 'Employer'} — {item.job_title || item.canonical_job_id}
                        </div>
                        <Badge
                          variant={
                            item.submission_state === 'confirmed_submitted'
                              ? 'success'
                              : item.submission_state === 'outcome_unknown'
                              ? 'warning'
                              : item.submission_state === 'blocked_as_duplicate' || item.submission_state === 'blocked_by_policy'
                              ? 'error'
                              : 'neutral'
                          }
                        >
                          {item.submission_state}
                        </Badge>
                      </div>
                      <div className="text-text-secondary mt-1 flex flex-wrap gap-3">
                        <span>Mode: {item.authorization_mode}</span>
                        <span>Origin: {item.portal_origin}</span>
                        <span className="font-mono">Dossier v{item.dossier_version}</span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </CardContent>
          </Card>

          <Card className="bg-surface-secondary/40 border-border/60">
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Active Intent Controls</CardTitle>
              <CardDescription>
                {activeIntent ? `${activeIntent.employer_name} (${activeIntent.id.slice(0, 8)})` : 'Select an intent'}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {activeIntent ? (
                <>
                  <div className="rounded bg-background/50 p-2.5 border border-border/40 space-y-1">
                    <div>
                      Auth Mode: <span className="font-mono text-accent-cyan">{activeIntent.authorization_mode}</span>
                    </div>
                    <div>
                      Authorization:{' '}
                      {authStatus?.authorized ? (
                        <span className="text-emerald-400 font-medium">Authorized ({authStatus.grant_ref})</span>
                      ) : (
                        <span className="text-amber-400">{authStatus?.reason || 'Checking authority...'}</span>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-col gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={runPreflightMutation.isPending}
                      onClick={() => runPreflightMutation.mutate(activeIntent.id)}
                    >
                      <ShieldCheck className="h-3.5 w-3.5 mr-1.5" />
                      Run Final 24-Check Preflight
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={requestApprovalMutation.isPending}
                      onClick={() => requestApprovalMutation.mutate(activeIntent.id)}
                    >
                      <Lock className="h-3.5 w-3.5 mr-1.5" />
                      Request Explicit Approval
                    </Button>
                    <Button
                      size="sm"
                      disabled={executeMutation.isPending || activeIntent.submission_state === 'confirmed_submitted'}
                      onClick={() => executeMutation.mutate(activeIntent.id)}
                    >
                      <Play className="h-3.5 w-3.5 mr-1.5" />
                      Execute Controlled Submission
                    </Button>
                    <div className="grid grid-cols-2 gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => pauseMutation.mutate(activeIntent.id)}
                      >
                        <Pause className="h-3.5 w-3.5 mr-1" />
                        Pause
                      </Button>
                      <Button
                        size="sm"
                        variant="destructive"
                        onClick={() => cancelMutation.mutate(activeIntent.id)}
                      >
                        <XCircle className="h-3.5 w-3.5 mr-1" />
                        Cancel
                      </Button>
                    </div>
                  </div>

                  <div className="pt-2 border-t border-border/40 space-y-2">
                    <div className="font-medium text-text-primary">Manual User Takeover Record</div>
                    <input
                      type="text"
                      placeholder="Confirmation text..."
                      value={manualText}
                      onChange={(e) => setManualText(e.target.value)}
                      className="w-full rounded bg-background px-2.5 py-1.5 border border-border/60"
                    />
                    <input
                      type="text"
                      placeholder="Confirmation ID (optional)..."
                      value={manualConfId}
                      onChange={(e) => setManualConfId(e.target.value)}
                      className="w-full rounded bg-background px-2.5 py-1.5 border border-border/60"
                    />
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={!manualText.trim() || manualRecordMutation.isPending}
                      onClick={() =>
                        manualRecordMutation.mutate({
                          intentId: activeIntent.id,
                          text: manualText,
                          confId: manualConfId,
                        })
                      }
                    >
                      <FileCheck2 className="h-3.5 w-3.5 mr-1.5" />
                      Record Manual Submission
                    </Button>
                  </div>
                </>
              ) : (
                <div className="text-text-secondary">Select a queued submission intent on the left.</div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {activeTab === 'preflight' && <FinalPreflightReportPanel report={preflightReport} />}

      {activeTab === 'approvals' && (
        <SubmissionApprovalsPanel
          approvals={approvals}
          onDecide={(approvalId, decision) => decideApprovalMutation.mutate({ approvalId, decision })}
        />
      )}

      {activeTab === 'receipts' && (
        <ReceiptsAndEvidencePanel receipts={receipts} attempts={attempts} />
      )}

      {activeTab === 'reconciliation' && (
        <ReconciliationAndRecoveryPanel
          cases={reconciliationCases}
          onReconcile={(caseId, payload) => reconcileMutation.mutate({ caseId, payload })}
        />
      )}

      {activeTab === 'duplicates_budgets' && (
        <DuplicatesAndBudgetsPanel duplicates={duplicates} budgets={budgets} />
      )}

      {activeTab === 'diagnostics' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Card className="bg-surface-secondary/40 border-border/60">
            <CardHeader>
              <CardTitle className="text-base">Submission Engine Policies & Guardrails</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {settingsData && (
                <div className="space-y-1.5">
                  <div>Default Mode: <span className="font-mono text-accent-cyan">{settingsData.default_autonomy_mode}</span></div>
                  <div>Daily Cap: {settingsData.max_daily_submissions} · Weekly Cap: {settingsData.max_weekly_submissions}</div>
                  <div>Per-Employer Cap: {settingsData.max_per_employer_period} · Per-Platform Cap: {settingsData.max_per_platform_period}</div>
                  <div>Preflight TTL: {settingsData.preflight_ttl_seconds}s</div>
                  <div>Block Possible Duplicates: {settingsData.block_possible_duplicates ? 'Yes' : 'No'}</div>
                  <div>Require Scoped Legal Attestation: {settingsData.require_explicit_legal_attestation_scope ? 'Yes' : 'No'}</div>
                </div>
              )}
            </CardContent>
          </Card>

          <Card className="bg-surface-secondary/40 border-border/60">
            <CardHeader>
              <CardTitle className="text-base">Recent Audit & Recovery Events</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs max-h-[300px] overflow-y-auto">
              {((diagnostics?.audit_events as Array<Record<string, unknown>>) || []).map((ev) => (
                <div key={String(ev.id)} className="rounded bg-background/50 p-2 border border-border/40">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-accent-cyan">{String(ev.event_type)}</span>
                    <span className="text-text-secondary">{String(ev.actor)}</span>
                  </div>
                  <div className="text-text-secondary mt-0.5">{String(ev.message)}</div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </ModulePage>
  );
};

export default ApplicationSubmissionWorkspace;
