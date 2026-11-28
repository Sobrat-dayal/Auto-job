import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  FileCheck2,
  Workflow,
  ShieldAlert,
  Clock,
  Activity,
  Layers,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  RefreshCw,
  Play,
  Download,
  ShieldCheck,
  Cpu,
} from 'lucide-react';
import { apiClient } from '@/lib/api-client';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { ModulePage, ModuleHeader, ModuleTabs } from '@/components/module';
import { useToast } from '@/components/feedback/Toast';
import type {
  IntentResponse,
  DossierResponse,
  WorkflowPlanResponse,
  ApprovalRequirementResponse,
  PreparationTaskResponse,
  PreparationOverviewStats,
  ReadinessEvaluationResponse,
} from '@autonom/shared-types';

export const ApplicationPreparationWorkspace: React.FC = () => {
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const [activeTab, setActiveTab] = useState<string>('overview');
  const [selectedIntentId, setSelectedIntentId] = useState<string | null>(null);
  const [selectedPlanId, setSelectedPlanId] = useState<string | null>(null);

  // Queries
  const { data: stats } = useQuery<PreparationOverviewStats>({
    queryKey: ['application-preparation', 'overview'],
    queryFn: () => apiClient.getPreparationOverview(),
    refetchInterval: 5000,
  });

  const { data: intentsData } = useQuery({
    queryKey: ['application-preparation', 'intents'],
    queryFn: () => apiClient.listIntents(),
  });

  const { data: dossiers } = useQuery<DossierResponse[]>({
    queryKey: ['application-preparation', 'dossiers'],
    queryFn: () => apiClient.listDossiers(),
  });

  const { data: approvals } = useQuery<ApprovalRequirementResponse[]>({
    queryKey: ['application-preparation', 'approvals'],
    queryFn: () => apiClient.listPreparationApprovals(),
  });

  const { data: tasks } = useQuery<PreparationTaskResponse[]>({
    queryKey: ['application-preparation', 'tasks'],
    queryFn: () => apiClient.listPreparationTasks(),
  });

  const { data: readinessData } = useQuery<ReadinessEvaluationResponse>({
    queryKey: ['application-preparation', 'readiness', selectedIntentId],
    queryFn: () => apiClient.evaluateReadiness(selectedIntentId!),
    enabled: !!selectedIntentId,
  });

  const { data: planData } = useQuery<WorkflowPlanResponse>({
    queryKey: ['application-preparation', 'plan', selectedPlanId],
    queryFn: () => apiClient.getWorkflowPlan(selectedPlanId!),
    enabled: !!selectedPlanId,
  });

  // Mutations
  const createIntentMutation = useMutation({
    mutationFn: (req: { applicant_profile_id: string; canonical_job_id: string }) =>
      apiClient.createIntent(req),
    onSuccess: (data) => {
      addToast({
        title: data.is_new ? 'Application Intent Created' : 'Existing Intent Reused',
        message: `Intent ID: ${data.id.substring(0, 8)}...`,
        type: 'success',
      });
      queryClient.invalidateQueries({ queryKey: ['application-preparation'] });
    },
    onError: (err: any) => {
      addToast({
        title: 'Intent Creation Failed',
        message: err.message || 'Error creating application intent',
        type: 'error',
      });
    },
  });

  const prepareDossierMutation = useMutation({
    mutationFn: (intentId: string) => apiClient.prepareDossierForIntent(intentId),
    onSuccess: (dossier) => {
      addToast({
        title: 'Dossier Prepared',
        message: `Dossier ${dossier.id.substring(0, 8)} generated successfully.`,
        type: 'success',
      });
      queryClient.invalidateQueries({ queryKey: ['application-preparation'] });
    },
    onError: (err: any) => {
      addToast({
        title: 'Dossier Preparation Failed',
        message: err.message || 'Failed to assemble dossier',
        type: 'error',
      });
    },
  });

  const createPlanMutation = useMutation({
    mutationFn: ({ intentId, dossierId }: { intentId: string; dossierId: string }) =>
      apiClient.createWorkflowPlan(intentId, dossierId),
    onSuccess: (plan) => {
      addToast({
        title: 'Workflow Plan Generated',
        message: `Compiled plan with ${plan.total_steps} steps.`,
        type: 'success',
      });
      setSelectedPlanId(plan.id);
      queryClient.invalidateQueries({ queryKey: ['application-preparation'] });
    },
    onError: (err: any) => {
      addToast({
        title: 'Plan Compilation Failed',
        message: err.message || 'Error generating workflow plan',
        type: 'error',
      });
    },
  });

  const executeLocalPlanMutation = useMutation({
    mutationFn: (planId: string) => apiClient.executeLocalPlan(planId),
    onSuccess: (plan) => {
      addToast({
        title: 'Local Execution Complete',
        message: `Executed ${plan.completed_local_steps} local preparation steps.`,
        type: 'success',
      });
      queryClient.invalidateQueries({ queryKey: ['application-preparation'] });
    },
    onError: (err: any) => {
      addToast({
        title: 'Execution Failed',
        message: err.message || 'Error executing local workflow plan',
        type: 'error',
      });
    },
  });

  const approvalDecisionMutation = useMutation({
    mutationFn: ({ approvalId, decision }: { approvalId: string; decision: 'approved' | 'denied' }) =>
      apiClient.recordPreparationApprovalDecision(approvalId, { decision, note: 'Reviewed in desktop workspace' }),
    onSuccess: () => {
      addToast({
        title: 'Approval Decision Recorded',
        message: 'Updated authorization status.',
        type: 'success',
      });
      queryClient.invalidateQueries({ queryKey: ['application-preparation', 'approvals'] });
    },
    onError: (err: any) => {
      addToast({
        title: 'Decision Error',
        message: err.message || 'Could not record decision',
        type: 'error',
      });
    },
  });

  const exportDossierMutation = useMutation({
    mutationFn: (dossierId: string) => apiClient.exportDossier(dossierId),
    onSuccess: (res) => {
      addToast({
        title: 'Package Exported Locally',
        message: `Saved to ${res.export_path}`,
        type: 'success',
      });
    },
  });

  const intents = intentsData?.items || [];

  const tabs = [
    { id: 'overview', label: 'Overview', icon: Layers },
    { id: 'intents', label: `Application Intents (${intents.length})`, icon: Clock },
    { id: 'dossiers', label: `Dossiers (${dossiers?.length || 0})`, icon: FileCheck2 },
    { id: 'readiness', label: 'Readiness Inspector', icon: Activity },
    { id: 'planner', label: 'Workflow DAG', icon: Workflow },
    { id: 'approvals', label: `Approval Center (${approvals?.length || 0})`, icon: ShieldAlert },
    { id: 'tasks', label: 'Tasks & Recovery', icon: Cpu },
  ];

  return (
    <ModulePage>
      <ModuleHeader
        title="Application Preparation & Workflow"
        description="Stage 31: Autonomous job preparation, verified dossiers, DAG execution graphs, and Stage 32–35 boundary enforcement."
        actions={
          <div className="flex items-center gap-2">
            <Badge variant="neutral" className="bg-emerald-950/60 text-emerald-400 border border-emerald-800">
              <ShieldCheck className="h-3 w-3 mr-1 text-emerald-400" /> External Submissions: 0 (Prohibited)
            </Badge>
            <Button
              variant="outline"
              size="sm"
              onClick={() => queryClient.invalidateQueries({ queryKey: ['application-preparation'] })}
            >
              <RefreshCw className="h-3.5 w-3.5 mr-1" /> Refresh
            </Button>
          </div>
        }
      />

      <ModuleTabs tabs={tabs} activeTab={activeTab} onTabChange={setActiveTab} />

      <div className="p-6 space-y-6">
        {/* ========================================================================= */}
        {/* TAB 1: OVERVIEW                                                           */}
        {/* ========================================================================= */}
        {activeTab === 'overview' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <Card className="bg-card/70 border-border">
                <CardHeader className="pb-2">
                  <CardDescription className="text-xs">Active Preparation Intents</CardDescription>
                  <CardTitle className="text-2xl font-bold text-primary">
                    {stats?.active_intents || 0}
                  </CardTitle>
                </CardHeader>
                <CardContent className="text-xs text-muted-foreground">
                  Total created: {stats?.total_intents || 0}
                </CardContent>
              </Card>

              <Card className="bg-card/70 border-border">
                <CardHeader className="pb-2">
                  <CardDescription className="text-xs">Locally Prepared Dossiers</CardDescription>
                  <CardTitle className="text-2xl font-bold text-emerald-400">
                    {stats?.locally_prepared_dossiers || 0}
                  </CardTitle>
                </CardHeader>
                <CardContent className="text-xs text-muted-foreground">
                  In progress: {stats?.dossiers_in_progress || 0}
                </CardContent>
              </Card>

              <Card className="bg-card/70 border-border">
                <CardHeader className="pb-2">
                  <CardDescription className="text-xs">Pending Approval Gates</CardDescription>
                  <CardTitle className="text-2xl font-bold text-amber-400">
                    {stats?.needs_approval_count || 0}
                  </CardTitle>
                </CardHeader>
                <CardContent className="text-xs text-muted-foreground">
                  Sensitive reviews awaiting decision
                </CardContent>
              </Card>

              <Card className="bg-card/70 border-border">
                <CardHeader className="pb-2">
                  <CardDescription className="text-xs">Plans Ready for Future Stage</CardDescription>
                  <CardTitle className="text-2xl font-bold text-cyan-400">
                    {stats?.plans_ready_count || 0}
                  </CardTitle>
                </CardHeader>
                <CardContent className="text-xs text-muted-foreground">
                  Halted at Stage 32 boundary
                </CardContent>
              </Card>
            </div>

            {/* Safety Architecture Panel */}
            <Card className="bg-card/50 border-border">
              <CardHeader>
                <CardTitle className="text-sm flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-emerald-400" /> Stage 31 Architectural Safety Guarantees
                </CardTitle>
                <CardDescription className="text-xs">
                  Four distinct lifecycle boundaries are deterministically isolated and enforced:
                </CardDescription>
              </CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-4 text-xs">
                <div className="p-3 rounded bg-muted/30 border border-border">
                  <div className="font-semibold text-foreground mb-1">A. Opportunity Suitability</div>
                  <p className="text-muted-foreground">
                    Derived from Stage 29 matching scores and verified qualifications. A high match score is never submission permission.
                  </p>
                </div>
                <div className="p-3 rounded bg-muted/30 border border-border">
                  <div className="font-semibold text-foreground mb-1">B. Preparation Readiness</div>
                  <p className="text-muted-foreground">
                    Verifies whether valid local applicant documents, resumes, and answers exist to assemble an application package.
                  </p>
                </div>
                <div className="p-3 rounded bg-muted/30 border border-border">
                  <div className="font-semibold text-foreground mb-1">C. Action Authorization</div>
                  <p className="text-muted-foreground">
                    Explicit permissions bound to exact jobs and sensitive declarations under Stage 14 policy engine.
                  </p>
                </div>
                <div className="p-3 rounded bg-muted/30 border border-border border-emerald-500/30">
                  <div className="font-semibold text-emerald-400 mb-1">D. Submission Confirmation</div>
                  <p className="text-muted-foreground">
                    Strictly reserved for future Stage 34. External submissions cannot be executed or fabricated by Stage 31.
                  </p>
                </div>
              </CardContent>
            </Card>

            {/* Recent Events */}
            <Card className="bg-card/70 border-border">
              <CardHeader>
                <CardTitle className="text-sm">Recent Application Preparation Events</CardTitle>
              </CardHeader>
              <CardContent>
                {stats?.recent_events && stats.recent_events.length > 0 ? (
                  <div className="space-y-2">
                    {stats.recent_events.map((evt, idx) => (
                      <div key={idx} className="flex items-center justify-between p-2 rounded bg-muted/20 text-xs">
                        <span className="font-mono text-primary">{evt.action}</span>
                        <span className="text-muted-foreground">Actor: {evt.actor}</span>
                        <span className="text-muted-foreground">{new Date(evt.created_at).toLocaleTimeString()}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-muted-foreground">No preparation audit events recorded yet.</p>
                )}
              </CardContent>
            </Card>
          </div>
        )}

        {/* ========================================================================= */}
        {/* TAB 2: APPLICATION INTENTS                                                */}
        {/* ========================================================================= */}
        {activeTab === 'intents' && (
          <div className="space-y-4">
            <div className="flex justify-between items-center">
              <h2 className="text-sm font-semibold">Active Application Intents</h2>
              <Button
                size="sm"
                variant="primary"
                onClick={() =>
                  createIntentMutation.mutate({
                    applicant_profile_id: 'default_profile',
                    canonical_job_id: 'job_sample_01',
                  })
                }
                disabled={createIntentMutation.isPending}
              >
                + Create Preparation Intent
              </Button>
            </div>

            <div className="border border-border rounded-md overflow-hidden">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/40 text-muted-foreground uppercase border-b border-border">
                  <tr>
                    <th className="px-4 py-2">Intent ID</th>
                    <th className="px-4 py-2">Canonical Job</th>
                    <th className="px-4 py-2">Applicant Snapshot</th>
                    <th className="px-4 py-2">Status</th>
                    <th className="px-4 py-2">Active Dossier</th>
                    <th className="px-4 py-2">Created</th>
                    <th className="px-4 py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {intents.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-6 text-center text-muted-foreground">
                        No application intents created yet. Use 'Create Preparation Intent' or intake from Stage 30 queue.
                      </td>
                    </tr>
                  ) : (
                    intents.map((intent: IntentResponse) => (
                      <tr key={intent.id} className="hover:bg-muted/20">
                        <td className="px-4 py-3 font-mono font-medium">{intent.id.substring(0, 8)}...</td>
                        <td className="px-4 py-3 font-mono">{intent.canonical_job_id.substring(0, 12)}...</td>
                        <td className="px-4 py-3">{intent.applicant_snapshot_version}</td>
                        <td className="px-4 py-3">
                          <Badge
                            variant={
                              intent.status === 'preparation_completed'
                                ? 'success'
                                : intent.status === 'cancelled'
                                ? 'error'
                                : intent.status === 'stale'
                                ? 'warning'
                                : 'neutral'
                            }
                          >
                            {intent.status}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 font-mono text-muted-foreground">
                          {intent.active_dossier_id ? `${intent.active_dossier_id.substring(0, 8)}...` : 'None'}
                        </td>
                        <td className="px-4 py-3 text-muted-foreground">
                          {new Date(intent.created_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3 text-right space-x-1">
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => {
                              setSelectedIntentId(intent.id);
                              setActiveTab('readiness');
                            }}
                          >
                            Readiness
                          </Button>
                          <Button
                            size="sm"
                            variant="primary"
                            onClick={() => prepareDossierMutation.mutate(intent.id)}
                            disabled={prepareDossierMutation.isPending}
                          >
                            Prepare Dossier
                          </Button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* ========================================================================= */}
        {/* TAB 3: DOSSIERS                                                           */}
        {/* ========================================================================= */}
        {activeTab === 'dossiers' && (
          <div className="space-y-4">
            <h2 className="text-sm font-semibold">Application Dossiers & Local Packages</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {dossiers?.map((dossier) => (
                <Card key={dossier.id} className="bg-card/70 border-border">
                  <CardHeader className="pb-2">
                    <div className="flex justify-between items-start">
                      <div>
                        <CardTitle className="text-sm font-mono">{dossier.id.substring(0, 10)}...</CardTitle>
                        <CardDescription className="text-xs">
                          {dossier.canonical_job_ref?.company_name || 'Employer'} - {dossier.canonical_job_ref?.title || 'Job'}
                        </CardDescription>
                      </div>
                      <Badge variant={dossier.status === 'complete' ? 'success' : 'neutral'}>
                        {dossier.status}
                      </Badge>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs">
                    <div className="flex justify-between text-muted-foreground">
                      <span>Destination:</span>
                      <span className="font-mono truncate max-w-[150px]">
                        {dossier.destination_url || 'Unspecified'}
                      </span>
                    </div>
                    <div className="flex justify-between text-muted-foreground">
                      <span>Verified Origin:</span>
                      <span>{dossier.is_destination_verified ? 'Yes (HTTPS)' : 'Unverified'}</span>
                    </div>
                    <div className="flex justify-between text-muted-foreground">
                      <span>Selected Resume:</span>
                      <span className="font-mono truncate max-w-[150px]">
                        {dossier.selected_resume_id ? `${dossier.selected_resume_id.substring(0, 8)}...` : 'None'}
                      </span>
                    </div>
                    <div className="pt-2 flex justify-between gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => exportDossierMutation.mutate(dossier.id)}
                      >
                        <Download className="h-3.5 w-3.5 mr-1" /> Export Package
                      </Button>
                      <Button
                        size="sm"
                        variant="primary"
                        onClick={() =>
                          createPlanMutation.mutate({
                            intentId: dossier.intent_id,
                            dossierId: dossier.id,
                          })
                        }
                      >
                        <Workflow className="h-3.5 w-3.5 mr-1" /> Compile Plan
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {/* ========================================================================= */}
        {/* TAB 4: READINESS INSPECTOR                                                */}
        {/* ========================================================================= */}
        {activeTab === 'readiness' && (
          <div className="space-y-4">
            <div className="flex justify-between items-center">
              <div>
                <h2 className="text-sm font-semibold">Application Readiness Inspector</h2>
                <p className="text-xs text-muted-foreground">
                  Evaluates 10 distinct categories. Confirms local preparation readiness while isolating external submission.
                </p>
              </div>
              {selectedIntentId && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => apiClient.evaluateReadiness(selectedIntentId)}
                >
                  <RefreshCw className="h-3.5 w-3.5 mr-1" /> Re-evaluate
                </Button>
              )}
            </div>

            {readinessData ? (
              <div className="space-y-4">
                <Card className="bg-card/60 border-border">
                  <CardHeader className="pb-3">
                    <div className="flex justify-between items-center">
                      <div>
                        <CardTitle className="text-sm">Readiness Status: {readinessData.readiness_state}</CardTitle>
                        <CardDescription className="text-xs">{readinessData.explanation_summary}</CardDescription>
                      </div>
                      <Badge
                        variant={
                          readinessData.readiness_state === 'prepared'
                            ? 'success'
                            : readinessData.readiness_state.includes('needs')
                            ? 'warning'
                            : 'neutral'
                        }
                      >
                        {readinessData.readiness_state}
                      </Badge>
                    </div>
                  </CardHeader>
                  <CardContent className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                    <div className="p-2 rounded bg-muted/20 border border-border">
                      <span className="text-muted-foreground">Local Prep Ready:</span>
                      <div className="font-semibold text-emerald-400">
                        {readinessData.local_preparation_ready ? 'Yes' : 'No'}
                      </div>
                    </div>
                    <div className="p-2 rounded bg-muted/20 border border-border">
                      <span className="text-muted-foreground">Dossier Complete:</span>
                      <div className="font-semibold text-foreground">
                        {readinessData.dossier_complete ? 'Yes' : 'Pending'}
                      </div>
                    </div>
                    <div className="p-2 rounded bg-muted/20 border border-border">
                      <span className="text-muted-foreground">Reviews Resolved:</span>
                      <div className="font-semibold text-foreground">
                        {readinessData.required_reviews_resolved ? 'Yes' : 'Pending Review'}
                      </div>
                    </div>
                    <div className="p-2 rounded bg-muted/20 border border-border border-emerald-500/30">
                      <span className="text-muted-foreground">Submission Confirmed:</span>
                      <div className="font-semibold text-muted-foreground">
                        No (Prohibited in Stage 31)
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* 10 Checks List */}
                <div className="space-y-2">
                  {readinessData.checks?.map((chk) => (
                    <div
                      key={chk.id}
                      className="flex items-center justify-between p-3 rounded bg-card/40 border border-border text-xs"
                    >
                      <div className="flex items-center gap-2">
                        {chk.status === 'passed' ? (
                          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                        ) : chk.status === 'failed' ? (
                          <XCircle className="h-4 w-4 text-rose-400" />
                        ) : (
                          <AlertTriangle className="h-4 w-4 text-amber-400" />
                        )}
                        <div>
                          <span className="font-medium text-foreground">{chk.title}</span>
                          <p className="text-muted-foreground">{chk.message}</p>
                        </div>
                      </div>
                      <Badge
                        variant={chk.status === 'passed' ? 'success' : chk.status === 'failed' ? 'error' : 'warning'}
                      >
                        {chk.status}
                      </Badge>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <Card className="bg-card/40 border-border p-8 text-center text-xs text-muted-foreground">
                Select an Application Intent from the Intents tab to view readiness diagnostics.
              </Card>
            )}
          </div>
        )}

        {/* ========================================================================= */}
        {/* TAB 5: WORKFLOW DAG PLANNER                                               */}
        {/* ========================================================================= */}
        {activeTab === 'planner' && (
          <div className="space-y-4">
            <div className="flex justify-between items-center">
              <div>
                <h2 className="text-sm font-semibold">Declarative Workflow Execution Graph</h2>
                <p className="text-xs text-muted-foreground">
                  Directed Acyclic Graph (DAG) modeling local preparation steps and future Stage 32–34 boundaries.
                </p>
              </div>
              {selectedPlanId && (
                <Button
                  size="sm"
                  variant="primary"
                  onClick={() => executeLocalPlanMutation.mutate(selectedPlanId)}
                  disabled={executeLocalPlanMutation.isPending}
                >
                  <Play className="h-3.5 w-3.5 mr-1" /> Execute Local Steps
                </Button>
              )}
            </div>

            {planData ? (
              <div className="space-y-4">
                <Card className="bg-card/60 border-border">
                  <CardHeader className="pb-2">
                    <div className="flex justify-between items-center">
                      <CardTitle className="text-sm">Plan: {planData.id.substring(0, 10)}...</CardTitle>
                      <Badge variant="neutral">{planData.plan_status}</Badge>
                    </div>
                    <CardDescription className="text-xs">
                      Completed {planData.completed_local_steps} of {planData.total_steps} total steps.
                    </CardDescription>
                  </CardHeader>
                </Card>

                <div className="space-y-2">
                  {planData.steps?.map((step, idx) => (
                    <div
                      key={step.id}
                      className="p-3 rounded bg-card/40 border border-border flex items-center justify-between text-xs"
                    >
                      <div className="flex items-center gap-3">
                        <span className="font-mono text-muted-foreground">#{idx + 1}</span>
                        <div>
                          <div className="font-medium text-foreground">{step.step_title}</div>
                          <div className="text-muted-foreground text-[11px] font-mono">
                            {step.capability_id} • Side-effect: {step.side_effect_class}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge
                          variant={
                            step.status === 'completed'
                              ? 'success'
                              : step.status === 'blocked_on_future_stage'
                              ? 'warning'
                              : 'neutral'
                          }
                        >
                          {step.status}
                        </Badge>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <Card className="bg-card/40 border-border p-8 text-center text-xs text-muted-foreground">
                No active workflow plan selected. Generate a plan from the Dossiers tab.
              </Card>
            )}
          </div>
        )}

        {/* ========================================================================= */}
        {/* TAB 6: APPROVAL CENTER                                                    */}
        {/* ========================================================================= */}
        {activeTab === 'approvals' && (
          <div className="space-y-4">
            <h2 className="text-sm font-semibold">Approval Gate Review Center</h2>
            <div className="space-y-3">
              {approvals?.length === 0 ? (
                <Card className="bg-card/40 border-border p-6 text-center text-xs text-muted-foreground">
                  No approval gates requiring manual decision at this time.
                </Card>
              ) : (
                approvals?.map((appr) => (
                  <Card key={appr.id} className="bg-card/70 border-border">
                    <CardHeader className="pb-2">
                      <div className="flex justify-between items-start">
                        <div>
                          <CardTitle className="text-sm">{appr.title}</CardTitle>
                          <CardDescription className="text-xs">{appr.reason}</CardDescription>
                        </div>
                        <Badge variant={appr.status === 'approved' ? 'success' : appr.status === 'denied' ? 'error' : 'warning'}>
                          {appr.status}
                        </Badge>
                      </div>
                    </CardHeader>
                    <CardContent className="pt-2 flex justify-between items-center text-xs">
                      <span className="text-muted-foreground font-mono">Gate: {appr.gate_type}</span>
                      {appr.status === 'pending' && (
                        <div className="space-x-2">
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() =>
                              approvalDecisionMutation.mutate({ approvalId: appr.id, decision: 'denied' })
                            }
                          >
                            Deny
                          </Button>
                          <Button
                            size="sm"
                            variant="primary"
                            onClick={() =>
                              approvalDecisionMutation.mutate({ approvalId: appr.id, decision: 'approved' })
                            }
                          >
                            Approve
                          </Button>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                ))
              )}
            </div>
          </div>
        )}

        {/* ========================================================================= */}
        {/* TAB 7: TASKS & RECOVERY                                                   */}
        {/* ========================================================================= */}
        {activeTab === 'tasks' && (
          <div className="space-y-4">
            <h2 className="text-sm font-semibold">Background Tasks & Checkpoint Recovery</h2>
            <div className="border border-border rounded-md overflow-hidden">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/40 text-muted-foreground uppercase border-b border-border">
                  <tr>
                    <th className="px-4 py-2">Task ID</th>
                    <th className="px-4 py-2">Type</th>
                    <th className="px-4 py-2">Worker</th>
                    <th className="px-4 py-2">Status</th>
                    <th className="px-4 py-2">Progress</th>
                    <th className="px-4 py-2">Checkpoints</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {tasks?.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-6 text-center text-muted-foreground">
                        No background preparation tasks recorded.
                      </td>
                    </tr>
                  ) : (
                    tasks?.map((task) => (
                      <tr key={task.id} className="hover:bg-muted/20">
                        <td className="px-4 py-3 font-mono">{task.id.substring(0, 8)}...</td>
                        <td className="px-4 py-3">{task.task_type}</td>
                        <td className="px-4 py-3 text-muted-foreground">{task.worker_id || 'System'}</td>
                        <td className="px-4 py-3">
                          <Badge variant={task.status === 'completed' ? 'success' : 'neutral'}>
                            {task.status}
                          </Badge>
                        </td>
                        <td className="px-4 py-3">{task.progress_percent}%</td>
                        <td className="px-4 py-3 font-mono text-muted-foreground">
                          {task.last_checkpoint_id ? `${task.last_checkpoint_id.substring(0, 8)}...` : 'None'}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </ModulePage>
  );
};
