import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  ScanSearch,
  Globe,
  Layers,
  GitBranch,
  FileCheck2,
  Eye,
  Activity,
  Settings,
  RefreshCw,
  Lock,
} from 'lucide-react';
import { apiClient } from '@/lib/api-client';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { ModulePage, ModuleHeader, ModuleTabs } from '@/components/module';
import { useToast } from '@/components/feedback/Toast';
import {
  ApplicantMappingTablePanel,
  FieldInspectorPanel,
  FormStructureTreePanel,
  Stage33ReadinessPanel,
} from './components/FormInspectionSubPanels';
import type {
  FormFieldMappingItem,
  FormInspectionMode,
  FormInspectionSummary,
  FormIntelligenceSettingsData,
  FormMappingConflictItem,
  FormMissingInfoItem,
  FormOverviewStats,
  FormReadinessReportData,
  FormReviewQueueItem,
  FormSensitiveQuestionItem,
  FormSnapshotData,
  IntentResponse,
  PortalAdapterDescriptor,
} from '@autonom/shared-types';

export const FormIntelligenceWorkspace: React.FC = () => {
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const [activeTab, setActiveTab] = useState<string>('overview');
  const [selectedInspectionId, setSelectedInspectionId] = useState<string | null>(null);
  const [selectedFieldId, setSelectedFieldId] = useState<string | null>(null);
  const [selectedIntentId, setSelectedIntentId] = useState<string>('');
  const [selectedMode, setSelectedMode] = useState<FormInspectionMode>('hybrid');
  const [fixtureHtml, setFixtureHtml] = useState<string>('');

  // Queries
  const { data: overview } = useQuery<FormOverviewStats>({
    queryKey: ['application-forms', 'overview'],
    queryFn: () => apiClient.getFormIntelligenceStatus(),
    refetchInterval: 5000,
  });

  const { data: portals = [] } = useQuery<PortalAdapterDescriptor[]>({
    queryKey: ['application-forms', 'portals'],
    queryFn: () => apiClient.listApplicationPortals(),
  });

  const { data: inspections = [] } = useQuery<FormInspectionSummary[]>({
    queryKey: ['application-forms', 'inspections'],
    queryFn: () => apiClient.listFormInspections(),
  });

  const { data: intentsData } = useQuery<{ items: IntentResponse[] }>({
    queryKey: ['application-preparation', 'intents'],
    queryFn: () => apiClient.listIntents(),
  });

  const { data: reviewQueue = [] } = useQuery<FormReviewQueueItem[]>({
    queryKey: ['application-forms', 'review-queue'],
    queryFn: () => apiClient.getFormReviewQueue(),
  });

  const { data: diagnostics } = useQuery<Record<string, unknown>>({
    queryKey: ['application-forms', 'diagnostics'],
    queryFn: () => apiClient.getFormDiagnostics(),
  });

  const { data: settings } = useQuery<FormIntelligenceSettingsData>({
    queryKey: ['application-forms', 'settings'],
    queryFn: () => apiClient.getFormIntelligenceSettings(),
  });

  const activeInspection = React.useMemo(() => {
    if (selectedInspectionId) {
      return inspections.find((i) => i.id === selectedInspectionId) || inspections[0] || null;
    }
    return inspections[0] || null;
  }, [inspections, selectedInspectionId]);

  const activeSnapshotId = activeInspection?.active_snapshot_id || null;

  const { data: snapshot } = useQuery<FormSnapshotData>({
    queryKey: ['application-forms', 'snapshot', activeSnapshotId],
    queryFn: () => apiClient.getFormSnapshot(activeSnapshotId!),
    enabled: !!activeSnapshotId,
  });

  const { data: mappings = [] } = useQuery<FormFieldMappingItem[]>({
    queryKey: ['application-forms', 'mappings', activeSnapshotId],
    queryFn: () => apiClient.getFormMappings(activeSnapshotId!),
    enabled: !!activeSnapshotId,
  });

  const { data: conflicts = [] } = useQuery<FormMappingConflictItem[]>({
    queryKey: ['application-forms', 'conflicts', activeSnapshotId],
    queryFn: () => apiClient.getFormMappingConflicts(activeSnapshotId!),
    enabled: !!activeSnapshotId,
  });

  const { data: missingInfo = [] } = useQuery<FormMissingInfoItem[]>({
    queryKey: ['application-forms', 'missing', activeSnapshotId],
    queryFn: () => apiClient.getFormMissingInformation(activeSnapshotId!),
    enabled: !!activeSnapshotId,
  });

  const { data: sensitiveQuestions = [] } = useQuery<FormSensitiveQuestionItem[]>({
    queryKey: ['application-forms', 'sensitive', activeSnapshotId],
    queryFn: () => apiClient.getFormSensitiveQuestions(activeSnapshotId!),
    enabled: !!activeSnapshotId,
  });

  const { data: readiness } = useQuery<FormReadinessReportData | null>({
    queryKey: ['application-forms', 'readiness', activeSnapshotId],
    queryFn: () => apiClient.getFormReadinessReport(activeSnapshotId!),
    enabled: !!activeSnapshotId,
  });

  const selectedField = React.useMemo(() => {
    if (!snapshot || !snapshot.fields.length) return null;
    return snapshot.fields.find((f) => f.id === selectedFieldId) || snapshot.fields[0];
  }, [snapshot, selectedFieldId]);

  // Mutations
  const inspectMutation = useMutation({
    mutationFn: () => {
      const targetIntent = selectedIntentId || intentsData?.items?.[0]?.id;
      if (!targetIntent) throw new Error('Select or create a Stage 31 Application Intent first.');
      return apiClient.inspectApplicationForm(targetIntent, {
        inspection_mode: selectedMode,
        html_fixture_content: selectedMode === 'fixture_test' && fixtureHtml ? fixtureHtml : undefined,
        capture_screenshots: true,
      });
    },
    onSuccess: (summary) => {
      setSelectedInspectionId(summary.id);
      addToast({
        title: 'Form Inspection Finished',
        message: `Status: ${summary.status} • Readiness: ${summary.readiness_state} • Zero fields filled.`,
        type: 'success',
      });
      queryClient.invalidateQueries({ queryKey: ['application-forms'] });
    },
    onError: (err: Error) => {
      addToast({
        title: 'Inspection Blocked or Failed',
        message: err.message,
        type: 'error',
      });
    },
  });

  const cancelMutation = useMutation({
    mutationFn: (id: string) => apiClient.cancelFormInspection(id, 'User requested cancellation'),
    onSuccess: () => {
      addToast({ title: 'Inspection Cancelled', message: 'Local observations preserved.', type: 'success' });
      queryClient.invalidateQueries({ queryKey: ['application-forms'] });
    },
  });

  const reviewMappingMutation = useMutation({
    mutationFn: ({ mappingId, decision }: { mappingId: string; decision: string }) =>
      apiClient.reviewFormMapping(mappingId, { decision }),
    onSuccess: () => {
      addToast({ title: 'Mapping Review Recorded', message: 'Mapping revision saved cleanly.', type: 'success' });
      queryClient.invalidateQueries({ queryKey: ['application-forms'] });
    },
  });

  const tabs = [
    { id: 'overview', label: 'Overview & Portals', icon: ScanSearch },
    { id: 'structure', label: 'Form Structure & Fields', icon: Layers, badge: snapshot?.fields.length },
    { id: 'visual', label: 'Visual Grounding & Locators', icon: Eye },
    { id: 'mapping', label: 'Applicant Data Mapping', icon: FileCheck2, badge: mappings.length },
    { id: 'readiness', label: 'Readiness & Stage 33', icon: GitBranch },
    { id: 'diagnostics', label: 'Review Queue & Diagnostics', icon: Activity, badge: reviewQueue.length },
  ];

  return (
    <ModulePage>
      <ModuleHeader
        title="Application Form Understanding & Mapping"
        description="Hybrid DOM, Accessibility & Visual Form Inspection Engine — Read-Only Analysis & Stage 33 Contracts"
        icon={ScanSearch}
        stageTag="Stage 32"
        badgeLabel={`Forms Filled: ${overview?.forms_filled_count ?? 0} (Prohibited)`}
        badgeVariant="outline"
        actions={
          <div className="flex items-center gap-2">
            <Badge variant="outline" className="border-cyan-500/40 text-accent-cyan">
              <Lock className="h-3 w-3 mr-1" /> Submissions: {overview?.submissions_executed_count ?? 0} (Stage 34 Boundary)
            </Badge>
            <Button
              size="sm"
              variant="outline"
              onClick={() => queryClient.invalidateQueries({ queryKey: ['application-forms'] })}
            >
              <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
              Refresh
            </Button>
          </div>
        }
      />

      <ModuleTabs tabs={tabs} activeTab={activeTab} onTabChange={setActiveTab} />

      <div className="mt-4 space-y-4">
        {/* TAB 1: Overview & Portals */}
        {activeTab === 'overview' && (
          <div className="space-y-4">
            {/* KPI Grid */}
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Inspected Forms</span>
                  <div className="text-xl font-bold font-mono text-foreground mt-1">
                    {overview?.forms_inspected ?? 0}
                    <span className="text-xs font-normal text-foreground-muted ml-1">
                      (+{overview?.forms_partially_inspected ?? 0} partial)
                    </span>
                  </div>
                </CardContent>
              </Card>
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Fields Recognized</span>
                  <div className="text-xl font-bold font-mono text-accent-cyan mt-1">
                    {overview?.total_fields_recognized ?? 0}
                  </div>
                </CardContent>
              </Card>
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Unmapped / Missing</span>
                  <div className="text-xl font-bold font-mono text-amber-400 mt-1">
                    {overview?.unmapped_fields_count ?? 0}
                  </div>
                </CardContent>
              </Card>
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Sensitive Questions</span>
                  <div className="text-xl font-bold font-mono text-rose-400 mt-1">
                    {overview?.sensitive_questions_count ?? 0}
                  </div>
                </CardContent>
              </Card>
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="p-3">
                  <span className="text-[11px] text-foreground-muted">Pending Reviews</span>
                  <div className="text-xl font-bold font-mono text-accent-primary mt-1">
                    {overview?.pending_review_requests ?? 0}
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Trigger Authorized Inspection & Inspection History */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <Card className="lg:col-span-5 border-border/60 bg-surface/60">
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-semibold">Run Safe Form Inspection</CardTitle>
                  <CardDescription className="text-xs">
                    Bind a Stage 31 intent and inspect DOM, AX, and layout without filling fields.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div>
                    <label className="block text-foreground-muted mb-1">Stage 31 Application Intent</label>
                    <select
                      className="w-full rounded border border-border/60 bg-background px-2.5 py-1.5 text-xs"
                      value={selectedIntentId || intentsData?.items?.[0]?.id || ''}
                      onChange={(e) => setSelectedIntentId(e.target.value)}
                    >
                      {(intentsData?.items || []).map((intent) => (
                        <option key={intent.id} value={intent.id}>
                          {intent.id.slice(0, 12)}... ({intent.status})
                        </option>
                      ))}
                      {(!intentsData?.items || intentsData.items.length === 0) && (
                        <option value="">No Stage 31 Intents Found</option>
                      )}
                    </select>
                  </div>
                  <div>
                    <label className="block text-foreground-muted mb-1">Observation Mode</label>
                    <select
                      className="w-full rounded border border-border/60 bg-background px-2.5 py-1.5 text-xs"
                      value={selectedMode}
                      onChange={(e) => setSelectedMode(e.target.value as FormInspectionMode)}
                    >
                      <option value="hybrid">Hybrid Mode (DOM + AX + Visual)</option>
                      <option value="structural">Structural Mode (DOM + AX)</option>
                      <option value="visual">Visual Mode</option>
                      <option value="restricted_read_only">Restricted Read-Only Mode</option>
                      <option value="fixture_test">Local Fixture Test Mode</option>
                    </select>
                  </div>
                  {selectedMode === 'fixture_test' && (
                    <div>
                      <label className="block text-foreground-muted mb-1">Local Synthetic HTML Fixture</label>
                      <textarea
                        rows={4}
                        className="w-full rounded border border-border/60 bg-background p-2 font-mono text-[11px]"
                        placeholder="<form><label for='email'>Email</label><input id='email' type='email' required/></form>"
                        value={fixtureHtml}
                        onChange={(e) => setFixtureHtml(e.target.value)}
                      />
                    </div>
                  )}
                  <Button
                    size="sm"
                    className="w-full"
                    disabled={inspectMutation.isPending}
                    onClick={() => inspectMutation.mutate()}
                  >
                    <ScanSearch className="h-3.5 w-3.5 mr-1.5" />
                    {inspectMutation.isPending ? 'Inspecting Portal...' : 'Inspect Application Form'}
                  </Button>
                </CardContent>
              </Card>

              <Card className="lg:col-span-7 border-border/60 bg-surface/60">
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-semibold">Recent Inspection Runs ({inspections.length})</CardTitle>
                  <CardDescription className="text-xs">
                    Select an inspection to browse its observed form tree, mappings, and readiness.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2 max-h-[300px] overflow-y-auto text-xs">
                  {inspections.map((insp) => (
                    <div
                      key={insp.id}
                      onClick={() => {
                        setSelectedInspectionId(insp.id);
                        setSelectedFieldId(null);
                      }}
                      className={`p-2.5 rounded border cursor-pointer flex items-center justify-between gap-2 ${
                        activeInspection?.id === insp.id
                          ? 'bg-accent-primary/15 border-accent-primary/50'
                          : 'bg-background/40 border-border/40 hover:border-border/70'
                      }`}
                    >
                      <div className="min-w-0 flex-1">
                        <div className="font-medium truncate">{insp.target_url}</div>
                        <div className="text-[11px] text-foreground-muted">
                          Mode: {insp.inspection_mode} • Coverage: {insp.coverage_state} • Fields: {insp.mapped_fields_count}/{insp.total_fields_count}
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <Badge variant="outline" className="text-[10px]">{insp.status}</Badge>
                        {!insp.is_cancelled && insp.status !== 'completed' && insp.status !== 'cancelled' && (
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-6 px-2 text-rose-400"
                            onClick={(e) => {
                              e.stopPropagation();
                              cancelMutation.mutate(insp.id);
                            }}
                          >
                            Cancel
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                  {inspections.length === 0 && (
                    <div className="text-center py-6 text-foreground-muted">
                      No application form inspections recorded yet.
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>

            {/* Application Portal Registry */}
            <Card className="border-border/60 bg-surface/60">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-semibold flex items-center gap-2">
                  <Globe className="h-4 w-4 text-accent-cyan" />
                  Application Portal Registry ({portals.length})
                </CardTitle>
              </CardHeader>
              <CardContent className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
                {portals.map((p) => (
                  <div key={p.id} className="p-2.5 rounded border border-border/40 bg-background/40 space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-foreground">{p.display_name}</span>
                      <Badge variant="outline" className="text-[9px]">{p.support_category}</Badge>
                    </div>
                    <div className="text-[11px] text-foreground-muted font-mono truncate">
                      {p.host_patterns.join(', ')}
                    </div>
                    <div className="text-[10px] text-foreground-secondary">
                      Auth: {p.auth_requirement}
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        )}

        {/* TAB 2: Form Structure & Field Inspector */}
        {activeTab === 'structure' && (
          <div>
            {snapshot ? (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                <div className="lg:col-span-5">
                  <FormStructureTreePanel
                    snapshot={snapshot}
                    selectedFieldId={selectedField?.id || null}
                    onSelectField={setSelectedFieldId}
                  />
                </div>
                <div className="lg:col-span-7">
                  <FieldInspectorPanel field={selectedField} />
                </div>
              </div>
            ) : (
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="py-12 text-center text-xs text-foreground-muted">
                  Run or select a form inspection to explore observed form controls and validation constraints.
                </CardContent>
              </Card>
            )}
          </div>
        )}

        {/* TAB 3: Visual Grounding & Coordinate System */}
        {activeTab === 'visual' && (
          <Card className="border-border/60 bg-surface/60">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-semibold">Visual Grounding & Coordinate System Metadata</CardTitle>
              <CardDescription className="text-xs">
                Explicit viewport, DPR, zoom, scroll, and bounding box grounding evidence. Coordinates auto-invalidate upon layout shifts.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {snapshot ? (
                snapshot.fields
                  .filter((f) => f.visual_evidence.length > 0)
                  .map((f) => {
                    const ve = f.visual_evidence[0];
                    return (
                      <div key={f.id} className="p-2.5 rounded border border-border/50 bg-background/40 flex items-center justify-between gap-2">
                        <div>
                          <div className="font-semibold">{f.question_text || f.field_key}</div>
                          <div className="text-[11px] font-mono text-foreground-muted">
                            Box: ({ve.bounding_box.left}, {ve.bounding_box.top}, {ve.bounding_box.width}x{ve.bounding_box.height}) • Viewport: {ve.coordinates_meta.viewport_width}x{ve.coordinates_meta.viewport_height} @ DPR {ve.coordinates_meta.device_pixel_ratio}
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge variant="outline" className="text-[10px]">
                            {ve.grounding_confidence}
                          </Badge>
                          {ve.is_stale && (
                            <Badge variant="outline" className="text-[10px] border-rose-500/40 text-rose-400">
                              Stale Coords
                            </Badge>
                          )}
                        </div>
                      </div>
                    );
                  })
              ) : (
                <div className="text-foreground-muted py-6 text-center">No visual observation snapshot selected.</div>
              )}
            </CardContent>
          </Card>
        )}

        {/* TAB 4: Applicant Data Mapping */}
        {activeTab === 'mapping' && (
          <div>
            {snapshot ? (
              <ApplicantMappingTablePanel
                snapshot={snapshot}
                mappings={mappings}
                conflicts={conflicts}
                missingInfo={missingInfo}
                onReviewMapping={(mappingId, decision) =>
                  reviewMappingMutation.mutate({ mappingId, decision })
                }
              />
            ) : (
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="py-12 text-center text-xs text-foreground-muted">
                  Inspect a form to evaluate applicant field mappings, missing data, and conflicts.
                </CardContent>
              </Card>
            )}
          </div>
        )}

        {/* TAB 5: Form Readiness & Stage 33 Handoff */}
        {activeTab === 'readiness' && (
          <div>
            {snapshot ? (
              <Stage33ReadinessPanel
                readiness={readiness || null}
                sensitiveQuestions={sensitiveQuestions}
                snapshot={snapshot}
              />
            ) : (
              <Card className="border-border/60 bg-surface/60">
                <CardContent className="py-12 text-center text-xs text-foreground-muted">
                  Select an inspected snapshot to inspect Stage 33 handoff readiness.
                </CardContent>
              </Card>
            )}
          </div>
        )}

        {/* TAB 6: Review Queue, Diagnostics & Settings */}
        {activeTab === 'diagnostics' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card className="border-border/60 bg-surface/60">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-semibold">Pending Human Review Queue ({reviewQueue.length})</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs max-h-[360px] overflow-y-auto">
                {reviewQueue.map((rv) => (
                  <div key={rv.id} className="p-2.5 rounded border border-border/50 bg-background/40 space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">{rv.title}</span>
                      <Badge variant="outline" className="text-[10px]">{rv.priority}</Badge>
                    </div>
                    <div className="text-[11px] text-foreground-secondary">{rv.details}</div>
                  </div>
                ))}
                {reviewQueue.length === 0 && (
                  <div className="text-foreground-muted py-4 text-center">Review queue is empty.</div>
                )}
              </CardContent>
            </Card>

            <Card className="border-border/60 bg-surface/60">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-semibold flex items-center gap-2">
                  <Settings className="h-4 w-4 text-accent-cyan" />
                  Engine Diagnostics & Guardrails
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                <div className="p-2 rounded bg-background/40 border border-border/40 flex justify-between">
                  <span className="text-foreground-muted">Passive Portal Enforcement</span>
                  <span className="font-mono text-emerald-400">
                    {settings?.passive_portal_mode_enforced ? 'ENABLED (Read-Only Live Sites)' : 'TRUE'}
                  </span>
                </div>
                <div className="p-2 rounded bg-background/40 border border-border/40 flex justify-between">
                  <span className="text-foreground-muted">Stage Boundary</span>
                  <span className="font-mono text-accent-cyan">
                    {String(diagnostics?.stage_boundary || 'stage_32_read_only_inspection_only')}
                  </span>
                </div>
                <div className="text-[11px] font-semibold text-foreground-muted pt-2">Recent Security & Audit Events</div>
                <div className="space-y-1 max-h-[200px] overflow-y-auto">
                  {((diagnostics?.recent_audit_events as Array<Record<string, unknown>>) || []).slice(0, 8).map((ev) => (
                    <div key={String(ev.id)} className="px-2 py-1 rounded bg-background/30 border border-border/30 flex justify-between gap-2">
                      <span className="truncate">{String(ev.message)}</span>
                      <Badge variant="outline" className="text-[9px] shrink-0">{String(ev.severity)}</Badge>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </ModulePage>
  );
};
