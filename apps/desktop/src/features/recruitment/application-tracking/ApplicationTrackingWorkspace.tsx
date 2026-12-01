import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  BarChart3,
  Briefcase,
  CheckCircle2,
  GitMerge,
  Kanban,
  ListChecks,
  Plus,
  RefreshCw,
  Settings,
  ShieldAlert,
} from 'lucide-react';
import { apiClient } from '@/lib/api-client';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { ModuleHeader, ModulePage, ModuleTabs } from '@/components/module';
import { useToast } from '@/components/feedback/Toast';
import { TrackingAnalyticsPanels } from './components/TrackingAnalyticsPanels';
import {
  AttentionAndFollowUpsPanel,
  DuplicatesAndImportsPanel,
  TrackingDetailPanel,
} from './components/TrackingLifecyclePanels';
import type {
  TrackingAnalyticsOverviewData,
  TrackingAttentionItem,
  TrackingDetailData,
  TrackingDuplicateItem,
  TrackingFollowUpItem,
  TrackingListResponseData,
  TrackingRecordItem,
  TrackingSettingsData,
} from '@autonom/shared-types';

const KANBAN_COLUMNS = [
  { key: 'received', label: 'Submitted / Received', stages: ['not_yet_known', 'application_received'] },
  { key: 'review', label: 'Under Review / Screen', stages: ['under_review', 'screening_scheduled'] },
  { key: 'assessment', label: 'Assessment', stages: ['assessment_invited', 'assessment_completed'] },
  {
    key: 'interview',
    label: 'Interviewing',
    stages: ['interview_invited', 'interview_in_progress', 'interview_completed', 'final_round'],
  },
  { key: 'offer', label: 'Offer Extended', stages: ['offer_extended'] },
  {
    key: 'closed',
    label: 'Closed / Decided',
    stages: ['closed_rejected', 'closed_withdrawn', 'closed_expired', 'closed_job_removed'],
  },
];

export const ApplicationTrackingWorkspace: React.FC = () => {
  const location = useLocation();
  const queryClient = useQueryClient();
  const { addToast } = useToast();

  const tabFromPath = (path: string): string => {
    if (path.includes('/recruitment/pipeline')) return 'board';
    if (path.includes('/recruitment/submitted')) return 'applications';
    if (path.includes('/recruitment/history')) return 'applications';
    if (path.includes('/recruitment/analytics')) return 'analytics';
    return 'overview';
  };

  const [activeTab, setActiveTab] = useState<string>(tabFromPath(location.pathname));
  const [selectedRecordId, setSelectedRecordId] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [stageFilter, setStageFilter] = useState('');
  const [manualEmployer, setManualEmployer] = useState('');
  const [manualTitle, setManualTitle] = useState('');

  useEffect(() => {
    setActiveTab(tabFromPath(location.pathname));
  }, [location.pathname]);

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['application-tracking'] });
  };

  const { data: overview } = useQuery<TrackingAnalyticsOverviewData>({
    queryKey: ['application-tracking', 'overview'],
    queryFn: () => apiClient.getTrackingOverview(),
  });

  const { data: listResp } = useQuery<TrackingListResponseData>({
    queryKey: ['application-tracking', 'records', searchQuery, stageFilter],
    queryFn: () =>
      apiClient.listTrackingRecords({
        search: searchQuery || undefined,
        employer_stage: stageFilter || undefined,
        limit: 100,
      }),
  });

  const records = listResp?.items || [];
  const activeRecord = records.find((r) => r.id === selectedRecordId) || records[0] || null;

  const { data: detail } = useQuery<TrackingDetailData | null>({
    queryKey: ['application-tracking', 'detail', activeRecord?.id],
    queryFn: async () => (activeRecord ? apiClient.getTrackingRecordDetail(activeRecord.id) : null),
    enabled: Boolean(activeRecord?.id),
  });

  const { data: attentionItems = [] } = useQuery<TrackingAttentionItem[]>({
    queryKey: ['application-tracking', 'attention'],
    queryFn: () => apiClient.listTrackingAttention(),
  });

  const { data: followUps = [] } = useQuery<TrackingFollowUpItem[]>({
    queryKey: ['application-tracking', 'follow-ups'],
    queryFn: () => apiClient.listTrackingFollowUps(),
  });

  const { data: duplicates = [] } = useQuery<TrackingDuplicateItem[]>({
    queryKey: ['application-tracking', 'duplicates'],
    queryFn: () => apiClient.listTrackingDuplicates(),
  });

  const { data: funnelData } = useQuery({
    queryKey: ['application-tracking', 'funnel'],
    queryFn: () => apiClient.getTrackingAnalyticsFunnel(),
  });
  const { data: cohorts = [] } = useQuery({
    queryKey: ['application-tracking', 'cohorts'],
    queryFn: () => apiClient.getTrackingAnalyticsCohorts(),
  });
  const { data: employers = [] } = useQuery({
    queryKey: ['application-tracking', 'employers'],
    queryFn: () => apiClient.getTrackingAnalyticsDimension('employers'),
  });
  const { data: roles = [] } = useQuery({
    queryKey: ['application-tracking', 'roles'],
    queryFn: () => apiClient.getTrackingAnalyticsDimension('roles'),
  });
  const { data: sources = [] } = useQuery({
    queryKey: ['application-tracking', 'sources'],
    queryFn: () => apiClient.getTrackingAnalyticsDimension('sources'),
  });
  const { data: strategies = [] } = useQuery({
    queryKey: ['application-tracking', 'strategies'],
    queryFn: () => apiClient.getTrackingAnalyticsDimension('strategies'),
  });
  const { data: productivity } = useQuery({
    queryKey: ['application-tracking', 'productivity'],
    queryFn: () => apiClient.getTrackingAgentProductivity(),
  });
  const { data: aging } = useQuery({
    queryKey: ['application-tracking', 'aging'],
    queryFn: () => apiClient.getTrackingAging(),
  });
  const { data: settings } = useQuery<TrackingSettingsData>({
    queryKey: ['application-tracking', 'settings'],
    queryFn: () => apiClient.getTrackingSettings(),
  });
  const { data: diagnostics } = useQuery({
    queryKey: ['application-tracking', 'diagnostics'],
    queryFn: () => apiClient.getTrackingDiagnostics(),
  });

  const syncStage34Mut = useMutation({
    mutationFn: () => apiClient.syncStage34ToTracking(),
    onSuccess: (res) => {
      invalidateAll();
      addToast({
        title: 'Stage 34 Submissions Synced',
        message: `Synced ${String(res.synced_tracking_records ?? 0)} logical tracking record(s).`,
        type: 'success',
      });
    },
    onError: (e: Error) => addToast({ title: 'Sync failed', message: e.message, type: 'error' }),
  });

  const createManualMut = useMutation({
    mutationFn: () =>
      apiClient.createManualTrackingRecord({
        employer_name: manualEmployer.trim(),
        job_title: manualTitle.trim(),
        source_platform: 'manual',
      }),
    onSuccess: (rec) => {
      setManualEmployer('');
      setManualTitle('');
      setSelectedRecordId(rec.id);
      invalidateAll();
      addToast({ title: 'Application Added', message: `${rec.employer_name} — ${rec.job_title}`, type: 'success' });
    },
    onError: (e: Error) => addToast({ title: 'Creation failed', message: e.message, type: 'error' }),
  });

  const checkPortalsMut = useMutation({
    mutationFn: (recordIds?: string[]) => apiClient.checkPortalStatuses(recordIds),
    onSuccess: (res) => {
      invalidateAll();
      addToast({
        title: 'Read-Only Portal Check Complete',
        message: `Checked ${String(res.checked_count ?? 0)} record(s); updated ${String(res.updated_count ?? 0)}.`,
        type: 'info',
      });
    },
    onError: (e: Error) => addToast({ title: 'Portal check blocked/failed', message: e.message, type: 'error' }),
  });

  const updateSettingsMut = useMutation({
    mutationFn: (next: TrackingSettingsData) => apiClient.updateTrackingSettings(next),
    onSuccess: () => {
      invalidateAll();
      addToast({ title: 'Tracking Settings Updated', message: 'Settings persisted to SQLite.', type: 'success' });
    },
  });

  const tabs = [
    { id: 'overview', label: 'Overview', icon: Briefcase },
    { id: 'board', label: 'Pipeline Board', icon: Kanban, badge: records.length },
    { id: 'applications', label: 'All Applications', icon: ListChecks, badge: records.length },
    {
      id: 'attention',
      label: 'Attention & Follow-Ups',
      icon: ShieldAlert,
      badge: attentionItems.length + followUps.filter((f) => f.queue_status === 'queued').length,
    },
    { id: 'duplicates', label: 'Duplicates & Imports', icon: GitMerge, badge: duplicates.length },
    { id: 'analytics', label: 'Recruitment Analytics', icon: BarChart3 },
    { id: 'settings', label: 'Settings & Health', icon: Settings },
  ];

  const handleExport = async (format: 'json' | 'csv') => {
    const res = await apiClient.exportTrackingAnalytics(format);
    addToast({
      title: `Analytics Exported (${format.toUpperCase()})`,
      message: `Prepared ${String(res.record_count ?? 0)} logical application rows locally.`,
      type: 'success',
    });
  };

  return (
    <ModulePage>
      <ModuleHeader
        title="Application Tracking, Pipeline & Recruitment Analytics"
        description="Event-sourced post-submission tracking, read-only portal monitoring, outcomes, follow-up guardrails, and honest logical-grain analytics."
        icon={Kanban}
        stageTag="Stage 35"
        badgeLabel={
          overview?.status_conflicts_count
            ? `${overview.status_conflicts_count} Conflict(s)`
            : `${overview?.active_pipeline_count ?? 0} Active`
        }
        badgeVariant={overview?.status_conflicts_count ? 'warning' : 'cyan'}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="outline"
              onClick={() => syncStage34Mut.mutate()}
              disabled={syncStage34Mut.isPending}
            >
              <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
              Sync Stage 34 Submissions
            </Button>
            <Button
              size="sm"
              variant="primary"
              onClick={() => checkPortalsMut.mutate(undefined)}
              disabled={checkPortalsMut.isPending}
            >
              <Activity className="h-3.5 w-3.5 mr-1.5" />
              Run Read-Only Portal Sync
            </Button>
          </div>
        }
      />

      <ModuleTabs tabs={tabs} activeTab={activeTab} onTabChange={setActiveTab} />

      <div className="p-6 space-y-6">
        {activeTab === 'overview' && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              {[
                ['Logical Applications', overview?.logical_applications_total ?? 0],
                ['Confirmed Submitted', overview?.submitted_confirmed_count ?? 0],
                ['Uncertain Outcomes', overview?.submission_outcome_unknown_count ?? 0],
                ['Open Attention', overview?.open_attention_count ?? 0],
                ['Response Rate', overview?.response_rate?.display_value ?? 'Not Available'],
              ].map(([label, val]) => (
                <Card key={String(label)} className="bg-surface-secondary/40 border-border/60">
                  <CardContent className="p-4">
                    <div className="text-xs text-foreground-muted">{label}</div>
                    <div className="text-xl font-mono font-bold mt-1">{String(val)}</div>
                  </CardContent>
                </Card>
              ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <Card className="bg-surface-secondary/40 border-border/60">
                <CardHeader>
                  <CardTitle className="text-sm flex items-center gap-2">
                    <Plus className="h-4 w-4 text-accent-cyan" />
                    Log External / Manual Application
                  </CardTitle>
                  <CardDescription>
                    Track applications submitted outside AUTONOM (marked strictly with UserReported provenance).
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-wrap gap-2">
                  <input
                    type="text"
                    value={manualEmployer}
                    onChange={(e) => setManualEmployer(e.target.value)}
                    placeholder="Employer name"
                    className="flex-1 min-w-[140px] rounded border border-border bg-surface px-2.5 py-1.5 text-xs"
                  />
                  <input
                    type="text"
                    value={manualTitle}
                    onChange={(e) => setManualTitle(e.target.value)}
                    placeholder="Job title"
                    className="flex-1 min-w-[140px] rounded border border-border bg-surface px-2.5 py-1.5 text-xs"
                  />
                  <Button
                    size="sm"
                    disabled={!manualEmployer.trim() || !manualTitle.trim() || createManualMut.isPending}
                    onClick={() => createManualMut.mutate()}
                  >
                    Add Record
                  </Button>
                </CardContent>
              </Card>

              <Card className="bg-surface-secondary/40 border-border/60">
                <CardHeader>
                  <CardTitle className="text-sm">Phase 7 Boundary & Non-Fabrication Guarantee</CardTitle>
                  <CardDescription>
                    Stage 35 preserves separate operational, employer stage, outcome, and job closure dimensions. Silence never infers rejection, and automated outbound emails remain disabled (Stage 36 boundary).
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-wrap gap-2 text-xs">
                  <Badge variant="outline">Event-Sourced Ledger Active</Badge>
                  <Badge variant="outline">Zero Outbound Email Sending</Badge>
                  <Badge variant="outline">Zero Denominators = Not Available</Badge>
                </CardContent>
              </Card>
            </div>
          </div>
        )}

        {activeTab === 'board' && (
          <div className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-6 gap-3">
            {KANBAN_COLUMNS.map((col) => {
              const colItems = records.filter((r) => col.stages.includes(r.employer_stage));
              return (
                <Card key={col.key} className="bg-surface-secondary/40 border-border/60 flex flex-col">
                  <CardHeader className="p-3 border-b border-border/40 flex flex-row items-center justify-between">
                    <CardTitle className="text-xs font-semibold">{col.label}</CardTitle>
                    <Badge variant="neutral" className="text-[10px]">
                      {colItems.length}
                    </Badge>
                  </CardHeader>
                  <CardContent className="p-2.5 space-y-2 flex-1">
                    {colItems.length === 0 ? (
                      <p className="text-[11px] text-foreground-muted p-2">Empty column</p>
                    ) : (
                      colItems.map((item: TrackingRecordItem) => (
                        <button
                          key={item.id}
                          type="button"
                          onClick={() => {
                            setSelectedRecordId(item.id);
                            setActiveTab('applications');
                          }}
                          className="w-full text-left p-2.5 rounded border border-border/50 bg-background/50 hover:border-accent-cyan/60 transition-colors space-y-1"
                        >
                          <div className="text-xs font-semibold truncate">{item.job_title}</div>
                          <div className="text-[11px] text-foreground-muted truncate">{item.employer_name}</div>
                          <div className="flex flex-wrap gap-1 pt-1">
                            <Badge variant="outline" className="text-[9px]">
                              {item.provenance_status}
                            </Badge>
                            {item.has_status_conflict && (
                              <Badge variant="error" className="text-[9px]">
                                Conflict
                              </Badge>
                            )}
                          </div>
                        </button>
                      ))
                    )}
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}

        {activeTab === 'applications' && (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search employer, job title, or confirmation ID..."
                className="flex-1 min-w-[200px] rounded border border-border bg-surface px-3 py-1.5 text-xs"
              />
              <select
                value={stageFilter}
                onChange={(e) => setStageFilter(e.target.value)}
                className="rounded border border-border bg-surface px-2.5 py-1.5 text-xs"
              >
                <option value="">All Employer Stages</option>
                <option value="application_received">application_received</option>
                <option value="under_review">under_review</option>
                <option value="assessment_invited">assessment_invited</option>
                <option value="interview_invited">interview_invited</option>
                <option value="offer_extended">offer_extended</option>
                <option value="closed_rejected">closed_rejected</option>
              </select>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-5 space-y-2 max-h-[680px] overflow-y-auto pr-1">
                {records.length === 0 ? (
                  <Card className="bg-surface-secondary/40 border-border/60 p-4 text-xs text-foreground-muted">
                    No tracked applications match your filters yet. Sync Stage 34 submissions or add one manually.
                  </Card>
                ) : (
                  records.map((rec) => (
                    <button
                      key={rec.id}
                      type="button"
                      onClick={() => setSelectedRecordId(rec.id)}
                      className={`w-full text-left p-3 rounded-lg border transition-colors space-y-1.5 ${
                        activeRecord?.id === rec.id
                          ? 'border-accent-cyan bg-accent-cyan/10'
                          : 'border-border/50 bg-surface-secondary/40 hover:border-border'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold">{rec.job_title}</span>
                        <Badge variant="cyan" className="text-[10px]">
                          {rec.employer_stage}
                        </Badge>
                      </div>
                      <div className="text-[11px] text-foreground-muted flex items-center justify-between">
                        <span>{rec.employer_name}</span>
                        <span>{rec.application_outcome}</span>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        <Badge variant="outline" className="text-[9px]">
                          Op: {rec.operational_state}
                        </Badge>
                        <Badge variant="neutral" className="text-[9px]">
                          {rec.provenance_status}
                        </Badge>
                      </div>
                    </button>
                  ))
                )}
              </div>

              <div className="lg:col-span-7">
                {detail ? (
                  <TrackingDetailPanel
                    detail={detail}
                    onManualUpdate={async (p) => {
                      await apiClient.updateTrackingStatusManual(detail.record.id, p);
                      invalidateAll();
                      addToast({ title: 'Status Updated', message: p.reason, type: 'success' });
                    }}
                    onResolveConflict={async (p) => {
                      await apiClient.resolveTrackingConflict(detail.record.id, p);
                      invalidateAll();
                      addToast({ title: 'Conflict Resolved', message: p.reason, type: 'success' });
                    }}
                    onRebuildProjection={async () => {
                      await apiClient.rebuildTrackingProjection(detail.record.id);
                      invalidateAll();
                      addToast({ title: 'Projection Rebuilt', message: 'Replayed event ledger successfully.', type: 'success' });
                    }}
                    onRecordResponse={async (p) => {
                      await apiClient.recordTrackingEmployerResponse(detail.record.id, p);
                      invalidateAll();
                      addToast({ title: 'Employer Response Logged', message: p.summary, type: 'success' });
                    }}
                    onRecordAssessment={async (p) => {
                      await apiClient.recordTrackingAssessment(detail.record.id, p);
                      invalidateAll();
                      addToast({ title: 'Assessment Added', message: p.title, type: 'success' });
                    }}
                    onRecordInterview={async (p) => {
                      await apiClient.recordTrackingInterview(detail.record.id, p);
                      invalidateAll();
                      addToast({ title: 'Interview Round Added', message: p.title, type: 'success' });
                    }}
                    onRecordOffer={async (p) => {
                      await apiClient.recordTrackingOffer(detail.record.id, p);
                      invalidateAll();
                      addToast({ title: 'Offer Recorded', message: 'Pending explicit user decision.', type: 'success' });
                    }}
                    onDecideOffer={async (offerId, dec) => {
                      await apiClient.decideTrackingOffer(detail.record.id, offerId, dec);
                      invalidateAll();
                      addToast({ title: 'Offer Decision Recorded', message: dec, type: 'success' });
                    }}
                    onWithdraw={async (code, det) => {
                      await apiClient.withdrawTrackedApplication(detail.record.id, {
                        reason_code: code,
                        reason_detail: det,
                      });
                      invalidateAll();
                      addToast({ title: 'Application Withdrawn', message: 'Outcome updated cleanly.', type: 'info' });
                    }}
                    onAddNote={async (content) => {
                      await apiClient.addTrackingNote(detail.record.id, content);
                      invalidateAll();
                      addToast({ title: 'Note Saved', message: 'Local note attached.', type: 'success' });
                    }}
                    onRequestFollowUp={async () => {
                      try {
                        await apiClient.requestTrackingFollowUp(detail.record.id);
                        invalidateAll();
                        addToast({ title: 'Follow-Up Queued', message: 'Draft placed in Follow-Up review queue.', type: 'success' });
                      } catch (e: unknown) {
                        addToast({
                          title: 'Follow-Up Blocked',
                          message: e instanceof Error ? e.message : 'Follow-up ineligible',
                          type: 'error',
                        });
                      }
                    }}
                    onCheckPortal={() => checkPortalsMut.mutate([detail.record.id])}
                  />
                ) : (
                  <Card className="bg-surface-secondary/40 border-border/60 p-6 text-xs text-foreground-muted">
                    Select a tracking record to inspect its multi-dimensional state, Stage 34 submission links, and immutable event ledger.
                  </Card>
                )}
              </div>
            </div>
          </div>
        )}

        {activeTab === 'attention' && (
          <AttentionAndFollowUpsPanel
            attentionItems={attentionItems}
            followUps={followUps}
            onResolveAttention={async (id) => {
              await apiClient.resolveTrackingAttention(id);
              invalidateAll();
            }}
            onFollowUpAction={async (id, action) => {
              await apiClient.applyTrackingFollowUpAction(id, action);
              invalidateAll();
            }}
          />
        )}

        {activeTab === 'duplicates' && (
          <DuplicatesAndImportsPanel
            duplicates={duplicates}
            onScanDuplicates={async () => {
              await apiClient.scanTrackingDuplicates();
              invalidateAll();
            }}
            onResolveDuplicate={async (id, action) => {
              await apiClient.resolveTrackingDuplicate(id, action);
              invalidateAll();
            }}
            onPreviewImport={(fmt, content) => apiClient.previewTrackingImport(fmt, content)}
            onConfirmImport={async (batchId) => {
              const res = await apiClient.confirmTrackingImport(batchId);
              invalidateAll();
              addToast({
                title: 'Import Confirmed',
                message: `Imported ${String(res.imported_count ?? 0)} record(s).`,
                type: 'success',
              });
            }}
          />
        )}

        {activeTab === 'analytics' && (
          <TrackingAnalyticsPanels
            overview={overview}
            funnelData={funnelData}
            cohorts={cohorts}
            employers={employers}
            roles={roles}
            sources={sources}
            strategies={strategies}
            productivity={productivity}
            aging={aging}
            onExport={handleExport}
          />
        )}

        {activeTab === 'settings' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card className="bg-surface-secondary/40 border-border/60">
              <CardHeader>
                <CardTitle className="text-sm">Monitoring, Follow-Up & Privacy Preferences</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                {settings && (
                  <>
                    {[
                      ['portal_monitoring_enabled', 'Enable Read-Only Portal Status Monitoring'],
                      ['respect_rate_limits', 'Strictly Enforce HTTP 429 & Retry-After Cooldowns'],
                      ['notify_in_app', 'Enable In-App Status Change Notifications'],
                      ['privacy_sanitize_notifications', 'Sanitize Desktop Notifications (Hide Sensitive Employer/Role Details)'],
                    ].map(([field, label]) => (
                      <label key={field} className="flex items-center justify-between p-2 rounded border border-border/40 bg-background/40 cursor-pointer">
                        <span>{label}</span>
                        <input
                          type="checkbox"
                          checked={Boolean((settings as unknown as Record<string, unknown>)[field])}
                          onChange={(e) =>
                            updateSettingsMut.mutate({
                              ...settings,
                              [field]: e.target.checked,
                            })
                          }
                        />
                      </label>
                    ))}
                    <div className="grid grid-cols-2 gap-2 pt-2">
                      <div className="p-2 rounded border border-border/40 bg-background/40">
                        <div className="text-foreground-muted">Stale Application Days</div>
                        <div className="font-mono font-semibold mt-0.5">{settings.stale_application_days} days</div>
                      </div>
                      <div className="p-2 rounded border border-border/40 bg-background/40">
                        <div className="text-foreground-muted">Small-Sample Caution Threshold</div>
                        <div className="font-mono font-semibold mt-0.5">n &lt; {settings.small_sample_threshold}</div>
                      </div>
                    </div>
                  </>
                )}
              </CardContent>
            </Card>

            <Card className="bg-surface-secondary/40 border-border/60">
              <CardHeader>
                <CardTitle className="text-sm flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  Tracking System Diagnostics & Data Quality
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                <div>Open Quality Issues: {String(diagnostics?.open_quality_issues ?? 0)}</div>
                <div>Adapter Health Entries: {String((diagnostics?.source_health as Array<unknown> | undefined)?.length ?? 0)}</div>
                <div>Worker Checkpoints: {String((diagnostics?.worker_checkpoints as Array<unknown> | undefined)?.length ?? 0)}</div>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </ModulePage>
  );
};
