import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  CheckSquare,
  Play,
  Pause,
  RotateCcw,
  XCircle,
  Lock,
  Layers,
  FileText,
  GitBranch,
  ShieldAlert,
  FileCheck2,
  History,
  RefreshCw,
} from 'lucide-react';
import { apiClient } from '@/lib/api-client';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { ModulePage, ModuleHeader, ModuleTabs } from '@/components/module';
import { useToast } from '@/components/feedback/Toast';
import {
  DocumentAttachmentPanel,
  FieldCompletionInspectorPanel,
  PreSubmissionReportPanel,
  SideEffectAndRecoveryPanel,
} from './components/CompletionSubPanels';
import type {
  CompletionCheckpointItem,
  CompletionFieldActionItem,
  CompletionOverviewStats,
  CompletionReviewItem,
  CompletionSessionItem,
  CompletionSettingsData,
  CompletionValidationErrorItem,
  DocumentAttachmentRecordItem,
  IntentResponse,
  PreSubmissionReportData,
  SideEffectLedgerItem,
} from '@autonom/shared-types';

export const ApplicationCompletionWorkspace: React.FC = () => {
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const [activeTab, setActiveTab] = useState<string>('overview');
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);
  const [newIntentId, setNewIntentId] = useState<string>('');
  const [executionMode, setExecutionMode] = useState<'hybrid' | 'structural' | 'visual_assisted'>('hybrid');
  const [fixtureHtml, setFixtureHtml] = useState<string>('');
  const [reviewInputById, setReviewInputById] = useState<Record<string, string>>({});

  // Queries
  const { data: overview } = useQuery<CompletionOverviewStats>({
    queryKey: ['application-completion', 'overview'],
    queryFn: () => apiClient.getCompletionStatus(),
    refetchInterval: 5000,
  });

  const { data: sessions = [] } = useQuery<CompletionSessionItem[]>({
    queryKey: ['application-completion', 'sessions'],
    queryFn: () => apiClient.listCompletionSessions(),
  });

  const { data: intentsData } = useQuery<{ items: IntentResponse[] }>({
    queryKey: ['application-preparation', 'intents'],
    queryFn: () => apiClient.listIntents(),
  });

  const { data: reviewQueue = [] } = useQuery<CompletionReviewItem[]>({
    queryKey: ['application-completion', 'reviews'],
    queryFn: () => apiClient.listCompletionReviewQueue('pending'),
  });

  const { data: settings } = useQuery<CompletionSettingsData>({
    queryKey: ['application-completion', 'settings'],
    queryFn: () => apiClient.getCompletionSettings(),
  });

  const activeSession = React.useMemo(() => {
    if (selectedSessionId) {
      return sessions.find((s) => s.id === selectedSessionId) || sessions[0] || null;
    }
    return sessions[0] || null;
  }, [sessions, selectedSessionId]);

  const sid = activeSession?.id || null;

  const { data: fieldActions = [] } = useQuery<CompletionFieldActionItem[]>({
    queryKey: ['application-completion', 'fields', sid],
    queryFn: () => apiClient.getCompletionFields(sid!),
    enabled: Boolean(sid),
  });

  const { data: attachments = [] } = useQuery<DocumentAttachmentRecordItem[]>({
    queryKey: ['application-completion', 'attachments', sid],
    queryFn: () => apiClient.getCompletionAttachments(sid!),
    enabled: Boolean(sid),
  });

  const { data: validationErrors = [] } = useQuery<CompletionValidationErrorItem[]>({
    queryKey: ['application-completion', 'validation', sid],
    queryFn: () => apiClient.getCompletionValidation(sid!),
    enabled: Boolean(sid),
  });

  const { data: preSubmissionReport = null } = useQuery<PreSubmissionReportData | null>({
    queryKey: ['application-completion', 'presubmission', sid],
    queryFn: () => apiClient.getCompletionPreSubmission(sid!),
    enabled: Boolean(sid),
  });

  const { data: sideEffects = [] } = useQuery<SideEffectLedgerItem[]>({
    queryKey: ['application-completion', 'side-effects', sid],
    queryFn: () => apiClient.getCompletionSideEffects(sid!),
    enabled: Boolean(sid),
  });

  const { data: checkpoints = [] } = useQuery<CompletionCheckpointItem[]>({
    queryKey: ['application-completion', 'checkpoints', sid],
    queryFn: () => apiClient.getCompletionCheckpoints(sid!),
    enabled: Boolean(sid),
  });

  const { data: branches = [] } = useQuery<Array<Record<string, unknown>>>({
    queryKey: ['application-completion', 'branches', sid],
    queryFn: () => apiClient.getCompletionConditionalBranches(sid!),
    enabled: Boolean(sid),
  });

  const { data: navHistory = [] } = useQuery<Array<Record<string, unknown>>>({
    queryKey: ['application-completion', 'navigation', sid],
    queryFn: () => apiClient.getCompletionNavigationHistory(sid!),
    enabled: Boolean(sid),
  });

  const { data: sensitiveApprovals = [] } = useQuery<Array<Record<string, unknown>>>({
    queryKey: ['application-completion', 'sensitive-approvals', sid],
    queryFn: () => apiClient.getCompletionSensitiveApprovals(sid!),
    enabled: Boolean(sid),
  });

  const { data: timeline = [] } = useQuery<Array<Record<string, unknown>>>({
    queryKey: ['application-completion', 'history', sid],
    queryFn: () => apiClient.getCompletionHistory(sid!),
    enabled: Boolean(sid),
  });

  // Mutations
  const createSessionMutation = useMutation({
    mutationFn: () =>
      apiClient.createCompletionSession({
        intent_id: newIntentId || intentsData?.items[0]?.id || '',
        execution_mode: executionMode,
        is_fixture_mode: Boolean(fixtureHtml.trim()),
        html_fixture_content: fixtureHtml.trim() || undefined,
      }),
    onSuccess: (created) => {
      setSelectedSessionId(created.id);
      addToast({
        title: 'Completion Session Created',
        message: `Session ${created.id.slice(0, 8)} initialized cleanly (Submission Locked).`,
        type: 'success',
      });
      queryClient.invalidateQueries({ queryKey: ['application-completion'] });
    },
    onError: (err: Error) => {
      addToast({ title: 'Session Creation Blocked', message: err.message, type: 'error' });
    },
  });

  const startSessionMutation = useMutation({
    mutationFn: (sessionId: string) => apiClient.startCompletionSession(sessionId),
    onSuccess: (res) => {
      addToast({
        title: 'Form Completion Updated',
        message: `State: ${res.state} • Verified Fields: ${res.fields_verified_count} (Stopped Before Submit)`,
        type: 'success',
      });
      queryClient.invalidateQueries({ queryKey: ['application-completion'] });
    },
    onError: (err: Error) => {
      addToast({ title: 'Completion Blocked or Paused', message: err.message, type: 'error' });
      queryClient.invalidateQueries({ queryKey: ['application-completion'] });
    },
  });

  const pauseSessionMutation = useMutation({
    mutationFn: (sessionId: string) => apiClient.pauseCompletionSession(sessionId),
    onSuccess: () => {
      addToast({ title: 'Session Paused', message: 'Checkpoints preserved.', type: 'success' });
      queryClient.invalidateQueries({ queryKey: ['application-completion'] });
    },
  });

  const resumeSessionMutation = useMutation({
    mutationFn: (sessionId: string) => apiClient.resumeCompletionSession(sessionId, true),
    onSuccess: () => {
      addToast({ title: 'Session Resumed', message: 'Reconciled prior state & resumed.', type: 'success' });
      queryClient.invalidateQueries({ queryKey: ['application-completion'] });
    },
    onError: (err: Error) => {
      addToast({ title: 'Resume Blocked', message: err.message, type: 'error' });
    },
  });

  const cancelSessionMutation = useMutation({
    mutationFn: (sessionId: string) => apiClient.cancelCompletionSession(sessionId),
    onSuccess: () => {
      addToast({ title: 'Session Cancelled', message: 'Browser context closed cleanly.', type: 'success' });
      queryClient.invalidateQueries({ queryKey: ['application-completion'] });
    },
  });

  const verifyPreSubmissionMutation = useMutation({
    mutationFn: (sessionId: string) => apiClient.verifyCompletionSession(sessionId),
    onSuccess: (rep) => {
      addToast({
        title: 'Pre-Submission Verified',
        message: `Readiness: ${rep.readiness_state} (${rep.checks.filter((c) => c.passed).length}/20 passed)`,
        type: 'success',
      });
      queryClient.invalidateQueries({ queryKey: ['application-completion'] });
    },
  });

  const resolveReviewMutation = useMutation({
    mutationFn: ({ reviewId, decision, val }: { reviewId: string; decision: string; val?: string }) =>
      apiClient.resolveCompletionReview(reviewId, { decision, approved_value: val }),
    onSuccess: () => {
      addToast({ title: 'Decision Recorded', message: 'Scoped decision audited & persisted.', type: 'success' });
      queryClient.invalidateQueries({ queryKey: ['application-completion'] });
    },
  });

  const updateSettingsMutation = useMutation({
    mutationFn: (cfg: CompletionSettingsData) => apiClient.updateCompletionSettings(cfg),
    onSuccess: () => {
      addToast({ title: 'Settings Updated', message: 'Stage 33 safety configuration saved.', type: 'success' });
      queryClient.invalidateQueries({ queryKey: ['application-completion'] });
    },
  });

  const tabs = [
    { id: 'overview', label: 'Overview & Queue', icon: CheckSquare },
    { id: 'fields', label: 'Live Preview & Fields', icon: Layers, badge: fieldActions.length },
    { id: 'attachments', label: 'Documents & Uploads', icon: FileText, badge: attachments.length },
    { id: 'flow', label: 'Conditional & Multi-Step', icon: GitBranch },
    { id: 'approvals', label: 'Sensitive Approval Center', icon: ShieldAlert, badge: reviewQueue.length },
    { id: 'presubmission', label: 'Pre-Submission & Validation', icon: FileCheck2 },
    { id: 'recovery', label: 'Ledger, Recovery & Settings', icon: History },
  ];

  return (
    <ModulePage>
      <ModuleHeader
        title="Autonomous Application Form Completion"
        description="Hybrid DOM, Accessibility & Visual Form Execution, Approved Uploads & Pre-Submission Verification"
        icon={CheckSquare}
        stageTag="Stage 33"
        badgeLabel={`Submissions Executed: ${overview?.submissions_executed_count ?? 0} (Stage 34 Boundary)`}
        badgeVariant="outline"
        actions={
          <div className="flex items-center gap-2">
            <Badge variant="outline" className="border-cyan-500/40 text-accent-cyan">
              <Lock className="h-3 w-3 mr-1" /> Submission Boundary Locked
            </Badge>
            <Button
              size="sm"
              variant="outline"
              onClick={() => queryClient.invalidateQueries({ queryKey: ['application-completion'] })}
            >
              <RefreshCw className="h-3.5 w-3.5 mr-1.5" /> Refresh
            </Button>
          </div>
        }
      />

      <ModuleTabs tabs={tabs} activeTab={activeTab} onTabChange={setActiveTab} />

      <div className="mt-4 space-y-4">
        {/* TAB 1: Overview & Form Completion Queue */}
        {activeTab === 'overview' && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Active Sessions</span>
                  <div className="text-xl font-bold font-mono text-foreground mt-1">
                    {overview?.active_sessions ?? 0}
                  </div>
                </CardContent>
              </Card>
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Verified Fields</span>
                  <div className="text-xl font-bold font-mono text-accent-cyan mt-1">
                    {overview?.fields_verified_total ?? 0}
                  </div>
                </CardContent>
              </Card>
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Confirmed Uploads</span>
                  <div className="text-xl font-bold font-mono text-emerald-400 mt-1">
                    {overview?.files_attached_confirmed_count ?? 0}
                  </div>
                </CardContent>
              </Card>
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Validation Errors</span>
                  <div className="text-xl font-bold font-mono text-amber-400 mt-1">
                    {overview?.validation_errors_total ?? 0}
                  </div>
                </CardContent>
              </Card>
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Pending Approvals</span>
                  <div className="text-xl font-bold font-mono text-amber-300 mt-1">
                    {overview?.pending_sensitive_approvals ?? 0}
                  </div>
                </CardContent>
              </Card>
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Stage 34 Handoffs</span>
                  <div className="text-xl font-bold font-mono text-accent-primary mt-1">
                    {overview?.ready_for_stage34_handoff_count ?? 0}
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Session Launcher */}
            <Card className="border-border/60 bg-surface/60">
              <CardHeader className="p-4 pb-2">
                <CardTitle className="text-sm">Initialize Form Completion Session</CardTitle>
                <CardDescription className="text-xs">
                  Binds an existing Stage 31 intent and Stage 32 form schema under Stage 14 grant governance. Stops strictly before submission.
                </CardDescription>
              </CardHeader>
              <CardContent className="p-4 pt-2 space-y-3">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="text-[11px] text-foreground-muted block mb-1">Application Intent ID</label>
                    <input
                      type="text"
                      value={newIntentId}
                      onChange={(e) => setNewIntentId(e.target.value)}
                      placeholder={intentsData?.items[0]?.id || 'Enter Stage 31 Intent ID'}
                      className="w-full rounded border border-border bg-background px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="text-[11px] text-foreground-muted block mb-1">Hybrid Execution Mode</label>
                    <select
                      value={executionMode}
                      onChange={(e) => setExecutionMode(e.target.value as 'hybrid' | 'structural' | 'visual_assisted')}
                      className="w-full rounded border border-border bg-background px-2.5 py-1.5 text-xs"
                    >
                      <option value="hybrid">Hybrid (DOM + AX + Visual Fallback)</option>
                      <option value="structural">Structural DOM / AX Only</option>
                      <option value="visual_assisted">Visual Grounding Assisted</option>
                    </select>
                  </div>
                  <div className="flex items-end">
                    <Button
                      size="sm"
                      onClick={() => createSessionMutation.mutate()}
                      disabled={createSessionMutation.isPending}
                      className="w-full"
                    >
                      Create Completion Session
                    </Button>
                  </div>
                </div>
                <div>
                  <label className="text-[11px] text-foreground-muted block mb-1">Optional Controlled HTML Fixture</label>
                  <textarea
                    rows={2}
                    value={fixtureHtml}
                    onChange={(e) => setFixtureHtml(e.target.value)}
                    placeholder="Optional local form fixture HTML for sandboxed Stage 33 testing..."
                    className="w-full rounded border border-border bg-background px-2.5 py-1.5 text-xs font-mono"
                  />
                </div>
              </CardContent>
            </Card>

            {/* Operational Completion Queue */}
            <Card className="border-border/60 bg-surface/60">
              <CardHeader className="p-4 pb-2">
                <CardTitle className="text-sm">Form Completion Queue ({sessions.length})</CardTitle>
              </CardHeader>
              <CardContent className="p-4 pt-2">
                {sessions.length === 0 ? (
                  <div className="p-6 text-center text-xs text-foreground-muted">
                    No active form completion sessions yet.
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left">
                      <thead className="border-b border-border/60 text-foreground-muted">
                        <tr>
                          <th className="py-2 pr-3">Job & Employer</th>
                          <th className="py-2 pr-3">Step</th>
                          <th className="py-2 pr-3">State</th>
                          <th className="py-2 pr-3">Verified / Uploads</th>
                          <th className="py-2 pr-3">Boundary Lock</th>
                          <th className="py-2">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border/40">
                        {sessions.map((s) => (
                          <tr
                            key={s.id}
                            onClick={() => setSelectedSessionId(s.id)}
                            className={`cursor-pointer hover:bg-surface-elevated/30 ${
                              activeSession?.id === s.id ? 'bg-accent-primary/10' : ''
                            }`}
                          >
                            <td className="py-2.5 pr-3">
                              <div className="font-medium text-foreground">{s.job_title || s.canonical_job_id}</div>
                              <div className="text-[10px] text-foreground-muted">
                                {s.employer_name || 'Verified Employer'} • {s.applicant_profile_id}
                              </div>
                            </td>
                            <td className="py-2.5 pr-3 font-mono text-[11px]">{s.current_step_key}</td>
                            <td className="py-2.5 pr-3">
                              <Badge variant={s.state === 'ready_for_submission_handoff' ? 'cyan' : 'outline'} className="text-[10px]">
                                {s.state}
                              </Badge>
                            </td>
                            <td className="py-2.5 pr-3 font-mono text-[11px]">
                              {s.fields_verified_count} fields • {s.attachments_verified_count} files
                            </td>
                            <td className="py-2.5 pr-3">
                              <Badge variant="outline" className="text-[10px] border-cyan-500/40 text-accent-cyan">
                                No Submit ({String(s.submission_boundary_locked)})
                              </Badge>
                            </td>
                            <td className="py-2.5 flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                              <Button size="sm" variant="outline" onClick={() => startSessionMutation.mutate(s.id)}>
                                <Play className="h-3 w-3 mr-1" /> Start
                              </Button>
                              <Button size="sm" variant="ghost" onClick={() => pauseSessionMutation.mutate(s.id)}>
                                <Pause className="h-3 w-3" />
                              </Button>
                              <Button size="sm" variant="ghost" onClick={() => resumeSessionMutation.mutate(s.id)}>
                                <RotateCcw className="h-3 w-3" />
                              </Button>
                              <Button size="sm" variant="ghost" onClick={() => cancelSessionMutation.mutate(s.id)}>
                                <XCircle className="h-3 w-3" />
                              </Button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        )}

        {/* TAB 2: Live Preview & Field Inspector */}
        {activeTab === 'fields' && (
          <div className="space-y-4">
            {activeSession && (
              <Card className="border-border/60 bg-surface/60">
                <CardHeader className="p-4 pb-2">
                  <CardTitle className="text-sm">Live Form Portal Preview</CardTitle>
                  <CardDescription className="text-xs font-mono">
                    {activeSession.current_url} • Step: {activeSession.current_step_key} • Auth: {activeSession.auth_state}
                  </CardDescription>
                </CardHeader>
              </Card>
            )}
            <FieldCompletionInspectorPanel fields={fieldActions} validationErrors={validationErrors} />
          </div>
        )}

        {/* TAB 3: Document Attachment Manager */}
        {activeTab === 'attachments' && <DocumentAttachmentPanel attachments={attachments} />}

        {/* TAB 4: Conditional & Multi-Step Explorer */}
        {activeTab === 'flow' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card className="border-border/60 bg-surface/60">
              <CardHeader className="p-4 pb-2">
                <CardTitle className="text-sm">Conditional Branches Discovered ({branches.length})</CardTitle>
                <CardDescription className="text-xs">
                  Revealed fields trigger automatic Stage 32 reinspection and sensitivity re-authorization.
                </CardDescription>
              </CardHeader>
              <CardContent className="p-4 pt-2 space-y-2">
                {branches.length === 0 ? (
                  <div className="text-xs text-foreground-muted">No conditional branch expansions triggered.</div>
                ) : (
                  branches.map((b) => (
                    <div key={String(b.id)} className="p-2 rounded border border-border/50 bg-surface-elevated/30 text-xs">
                      <div className="font-medium text-foreground">{String(b.trigger_question)}</div>
                      <div className="text-[10px] font-mono text-accent-cyan mt-0.5">
                        Value: {String(b.approved_trigger_value)} • Revealed fields: {(b.revealed_field_ids as string[])?.length ?? 0}
                      </div>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            <Card className="border-border/60 bg-surface/60">
              <CardHeader className="p-4 pb-2">
                <CardTitle className="text-sm">Multi-Step Navigation History ({navHistory.length})</CardTitle>
                <CardDescription className="text-xs">
                  Only verified non-submitting intermediate transitions execute. Ambiguous and submit buttons halt safely.
                </CardDescription>
              </CardHeader>
              <CardContent className="p-4 pt-2 space-y-2">
                {navHistory.length === 0 ? (
                  <div className="text-xs text-foreground-muted">No step transitions recorded yet.</div>
                ) : (
                  navHistory.map((n) => (
                    <div key={String(n.id)} className="p-2 rounded border border-border/50 bg-surface-elevated/30 text-xs flex justify-between items-start">
                      <div>
                        <div className="font-medium text-foreground">
                          {String(n.control_label)} ({String(n.from_step_key)} → {String(n.to_step_key || 'halted')})
                        </div>
                        <div className="text-[10px] text-foreground-muted mt-0.5">{String(n.explanation)}</div>
                      </div>
                      <Badge variant={n.blocked_by_guard ? 'warning' : 'cyan'} className="text-[10px]">
                        {String(n.outcome)}
                      </Badge>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </div>
        )}

        {/* TAB 5: Sensitive Approval Center */}
        {activeTab === 'approvals' && (
          <div className="space-y-4">
            <Card className="border-border/60 bg-surface/60">
              <CardHeader className="p-4 pb-2">
                <CardTitle className="text-sm">Sensitive Approvals & Clarification Queue ({reviewQueue.length})</CardTitle>
                <CardDescription className="text-xs">
                  Legal attestations, voluntary disclosures, missing facts, and ambiguous upload/navigation actions require explicit individual scoped decisions.
                </CardDescription>
              </CardHeader>
              <CardContent className="p-4 pt-2 space-y-2">
                {reviewQueue.length === 0 ? (
                  <div className="p-4 text-center text-xs text-foreground-muted">
                    No pending sensitive approvals or missing-fact reviews.
                  </div>
                ) : (
                  reviewQueue.map((rev) => (
                    <div key={rev.id} className="p-3 rounded border border-border/60 bg-surface-elevated/30 space-y-2 text-xs">
                      <div className="flex justify-between items-start">
                        <div>
                          <div className="font-medium text-foreground">{rev.title}</div>
                          <div className="text-[11px] text-foreground-muted mt-0.5">{rev.details}</div>
                        </div>
                        <Badge variant="warning" className="text-[10px]">{rev.review_type}</Badge>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <input
                          type="text"
                          value={reviewInputById[rev.id] || ''}
                          onChange={(e) => setReviewInputById({ ...reviewInputById, [rev.id]: e.target.value })}
                          placeholder="Optional verified answer value..."
                          className="rounded border border-border bg-background px-2 py-1 text-xs flex-1 min-w-[200px]"
                        />
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            resolveReviewMutation.mutate({
                              reviewId: rev.id,
                              decision: reviewInputById[rev.id] ? 'provide_value' : 'approve',
                              val: reviewInputById[rev.id] || undefined,
                            })
                          }
                        >
                          Approve Scoped Action
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            resolveReviewMutation.mutate({ reviewId: rev.id, decision: 'reject' })
                          }
                        >
                          Reject
                        </Button>
                      </div>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            {sensitiveApprovals.length > 0 && (
              <Card className="border-border/60 bg-surface/60">
                <CardHeader className="p-4 pb-2">
                  <CardTitle className="text-sm">Active Sensitive Question Registry ({sensitiveApprovals.length})</CardTitle>
                </CardHeader>
                <CardContent className="p-4 pt-2 space-y-2">
                  {sensitiveApprovals.map((sa) => (
                    <div key={String(sa.id)} className="p-2 rounded border border-border/50 text-xs flex justify-between">
                      <span>{String(sa.statement_text)} ({String(sa.sensitivity_category)})</span>
                      <Badge variant={sa.decision === 'approved' ? 'cyan' : 'warning'} className="text-[10px]">
                        {String(sa.decision)}
                      </Badge>
                    </div>
                  ))}
                </CardContent>
              </Card>
            )}
          </div>
        )}

        {/* TAB 6: Pre-Submission Verification */}
        {activeTab === 'presubmission' && (
          <PreSubmissionReportPanel
            report={preSubmissionReport}
            isVerifying={verifyPreSubmissionMutation.isPending}
            onRunVerify={() => sid && verifyPreSubmissionMutation.mutate(sid)}
          />
        )}

        {/* TAB 7: Side-Effect Ledger, Recovery & Settings */}
        {activeTab === 'recovery' && (
          <div className="space-y-4">
            <SideEffectAndRecoveryPanel
              sideEffects={sideEffects}
              checkpoints={checkpoints}
              onResumeRecovery={() => sid && resumeSessionMutation.mutate(sid)}
            />

            <Card className="border-border/60 bg-surface/60">
              <CardHeader className="p-4 pb-2">
                <CardTitle className="text-sm">Execution Timeline ({timeline.length})</CardTitle>
              </CardHeader>
              <CardContent className="p-4 pt-2 space-y-1.5 max-h-[240px] overflow-y-auto">
                {timeline.map((ev) => (
                  <div key={String(ev.id)} className="text-xs flex justify-between border-b border-border/30 pb-1">
                    <span>
                      <span className="font-mono text-accent-cyan">[{String(ev.event_type)}]</span>{' '}
                      {String(ev.message)}
                    </span>
                    <span className="text-[10px] font-mono text-foreground-muted">{String(ev.created_at)}</span>
                  </div>
                ))}
              </CardContent>
            </Card>

            {settings && (
              <Card className="border-border/60 bg-surface/60">
                <CardHeader className="p-4 pb-2">
                  <CardTitle className="text-sm">Stage 33 Safety & Execution Settings</CardTitle>
                </CardHeader>
                <CardContent className="p-4 pt-2 grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={settings.prefer_deterministic_dom}
                      onChange={(e) =>
                        updateSettingsMutation.mutate({ ...settings, prefer_deterministic_dom: e.target.checked })
                      }
                    />
                    Prefer Deterministic DOM First
                  </label>
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={settings.enable_visual_fallback}
                      onChange={(e) =>
                        updateSettingsMutation.mutate({ ...settings, enable_visual_fallback: e.target.checked })
                      }
                    />
                    Enable Visual Fallback for Custom Widgets
                  </label>
                  <div className="flex items-center gap-2 text-accent-cyan">
                    <Lock className="h-3.5 w-3.5" /> Submission Boundary Locked: True
                  </div>
                </CardContent>
              </Card>
            )}
          </div>
        )}
      </div>
    </ModulePage>
  );
};
