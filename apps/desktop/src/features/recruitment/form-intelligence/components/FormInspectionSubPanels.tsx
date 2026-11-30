import React from 'react';
import {
  AlertTriangle,
  FileText,
  GitBranch,
  Lock,
  ShieldAlert,
  Target,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import type {
  FormFieldItem,
  FormFieldMappingItem,
  FormMappingConflictItem,
  FormMissingInfoItem,
  FormReadinessReportData,
  FormSensitiveQuestionItem,
  FormSnapshotData,
} from '@autonom/shared-types';

interface StructureTreeProps {
  snapshot: FormSnapshotData;
  selectedFieldId: string | null;
  onSelectField: (fieldId: string) => void;
}

export const FormStructureTreePanel: React.FC<StructureTreeProps> = ({
  snapshot,
  selectedFieldId,
  onSelectField,
}) => {
  const sections = React.useMemo(() => {
    const groups: Record<string, FormFieldItem[]> = {};
    for (const f of snapshot.fields) {
      const sec = f.section_name || 'Primary Application Controls';
      if (!groups[sec]) groups[sec] = [];
      groups[sec].push(f);
    }
    return Object.entries(groups);
  }, [snapshot.fields]);

  return (
    <Card className="border-border/60 bg-surface/60">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between gap-2">
          <div>
            <CardTitle className="text-sm font-semibold">Observed Form Structure</CardTitle>
            <CardDescription className="text-xs">
              Step: {snapshot.current_step_key} • Fingerprint: {snapshot.form_fingerprint.slice(0, 12)}...
            </CardDescription>
          </div>
          <Badge variant="outline" className="text-[10px]">
            v{snapshot.version_number} • {snapshot.coverage_state}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-3 max-h-[540px] overflow-y-auto">
        {sections.map(([sectionName, fields]) => (
          <div key={sectionName} className="rounded-md border border-border/50 bg-background/40 p-2.5 space-y-1.5">
            <div className="text-xs font-semibold text-accent-cyan flex items-center justify-between">
              <span>{sectionName}</span>
              <span className="text-[10px] text-foreground-muted">{fields.length} controls</span>
            </div>
            <div className="space-y-1">
              {fields.map((f) => {
                const isSelected = f.id === selectedFieldId;
                return (
                  <button
                    key={f.id}
                    type="button"
                    onClick={() => onSelectField(f.id)}
                    className={`w-full text-left px-2.5 py-1.5 rounded text-xs transition-colors flex items-center justify-between gap-2 border ${
                      isSelected
                        ? 'bg-accent-primary/15 border-accent-primary/50 text-foreground'
                        : 'bg-surface/40 border-transparent hover:border-border/60 text-foreground-secondary'
                    }`}
                  >
                    <div className="truncate flex-1">
                      <span className="font-medium text-foreground">
                        {f.question_text || f.field_key}
                      </span>
                      <span className="ml-2 text-[10px] font-mono text-foreground-muted">
                        [{f.control_type}]
                      </span>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      {f.is_sensitive && (
                        <Badge variant="outline" className="text-[9px] border-rose-500/40 text-rose-400">
                          Sensitive
                        </Badge>
                      )}
                      {f.is_submission_control && (
                        <Badge variant="outline" className="text-[9px] border-amber-500/40 text-amber-400">
                          Submit Boundary
                        </Badge>
                      )}
                      {(f.requiredness === 'explicitly_required' ||
                        f.requiredness === 'conditionally_required' ||
                        f.requiredness === 'required_by_observed_validation') && (
                        <Badge variant="outline" className="text-[9px] border-cyan-500/40 text-cyan-400">
                          Required
                        </Badge>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
};

export const FieldInspectorPanel: React.FC<{ field: FormFieldItem | null }> = ({ field }) => {
  if (!field) {
    return (
      <Card className="border-border/60 bg-surface/60">
        <CardContent className="py-12 text-center text-xs text-foreground-muted">
          Select an observed control on the left to inspect labels, validation constraints, locators, and AX/visual evidence.
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="border-border/60 bg-surface/60">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between gap-2">
          <div>
            <CardTitle className="text-sm font-semibold">{field.question_text || field.field_key}</CardTitle>
            <CardDescription className="text-xs font-mono">
              ID: {field.field_key} • Category: {field.semantic_category} • Tag: &lt;{field.original_tag}&gt;
            </CardDescription>
          </div>
          <Badge variant="outline" className="text-[10px] text-accent-cyan border-accent-cyan/40">
            {field.hybrid_confidence}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-3 text-xs max-h-[540px] overflow-y-auto">
        <div className="grid grid-cols-2 gap-2 p-2.5 rounded bg-background/50 border border-border/40">
          <div>
            <span className="text-foreground-muted block text-[10px]">Control Type</span>
            <span className="font-mono font-medium">{field.control_type}</span>
          </div>
          <div>
            <span className="text-foreground-muted block text-[10px]">Requiredness</span>
            <span className="font-mono font-medium">{field.requiredness}</span>
          </div>
          <div>
            <span className="text-foreground-muted block text-[10px]">Side-Effect Risk</span>
            <span className="font-mono font-medium">{field.side_effect_risk}</span>
          </div>
          <div>
            <span className="text-foreground-muted block text-[10px]">Context Isolation</span>
            <span className="font-mono font-medium">
              {field.is_in_shadow_dom
                ? field.shadow_host_accessible
                  ? 'Open Shadow DOM'
                  : 'Closed Shadow (Limited)'
                : field.iframe_origin
                ? `Iframe: ${field.iframe_origin}`
                : 'Top Document'}
            </span>
          </div>
        </div>

        {/* Resolved Labels */}
        <div>
          <h4 className="text-[11px] font-semibold uppercase tracking-wider text-foreground-muted mb-1">
            Label Provenance
          </h4>
          <div className="space-y-1">
            {field.labels.map((l) => (
              <div key={l.id} className="flex items-center justify-between px-2 py-1 rounded bg-background/40 border border-border/30">
                <span className="truncate">{l.label_text}</span>
                <Badge variant="outline" className="text-[9px]">
                  {l.resolution_source}
                </Badge>
              </div>
            ))}
          </div>
        </div>

        {/* Options if select/radio/combobox */}
        {field.options.length > 0 && (
          <div>
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-foreground-muted mb-1">
              Observed Options ({field.options.length})
            </h4>
            <div className="flex flex-wrap gap-1.5">
              {field.options.slice(0, 12).map((opt) => (
                <Badge key={opt.id} variant="outline" className="text-[10px] font-normal">
                  {opt.option_label}
                </Badge>
              ))}
            </div>
          </div>
        )}

        {/* Validation Rules */}
        {field.validation_rules.length > 0 && (
          <div>
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-foreground-muted mb-1">
              Validation Rules
            </h4>
            <div className="space-y-1">
              {field.validation_rules.map((vr) => (
                <div key={vr.id} className="flex items-center justify-between px-2 py-1 rounded bg-background/40 border border-border/30 font-mono text-[11px]">
                  <span>{vr.rule_type}</span>
                  <span className="text-accent-cyan">{vr.rule_value || 'true'} ({vr.source_attribute})</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Prioritized Locators */}
        <div>
          <h4 className="text-[11px] font-semibold uppercase tracking-wider text-foreground-muted mb-1">
            Prioritized Locator Candidates
          </h4>
          <div className="space-y-1">
            {field.locators.map((loc) => (
              <div key={loc.id} className="px-2 py-1.5 rounded bg-background/40 border border-border/30 flex items-center justify-between gap-2">
                <div className="truncate font-mono text-[11px]">
                  <span className="text-foreground-muted mr-1.5">#{loc.priority_rank}</span>
                  <span>[{loc.locator_strategy}]</span>{' '}
                  <span className="text-accent-primary">{loc.locator_value}</span>
                </div>
                <Badge
                  variant="outline"
                  className={`text-[9px] ${
                    loc.is_stale
                      ? 'border-rose-500/40 text-rose-400'
                      : loc.validation_state === 'ambiguous'
                      ? 'border-amber-500/40 text-amber-400'
                      : 'border-emerald-500/40 text-emerald-400'
                  }`}
                >
                  {loc.validation_state} (matches: {loc.match_count})
                </Badge>
              </div>
            ))}
          </div>
        </div>

        {/* Accessibility & Visual Grounding */}
        {field.structural_evidence.length > 0 && (
          <div>
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-foreground-muted mb-1">
              Accessibility Reconciliation
            </h4>
            {field.structural_evidence.map((se) => (
              <div key={se.id} className="p-2 rounded bg-background/40 border border-border/30 space-y-1 text-[11px]">
                <div>Role: <span className="font-mono">{se.aria_role || 'none'}</span> • AX Name: <span className="font-medium">{se.accessible_name || 'none'}</span></div>
                {se.has_contradiction && (
                  <div className="text-amber-400 flex items-center gap-1">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    <span>Contradiction: {se.contradiction_notes}</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
};

interface MappingReviewTableProps {
  snapshot: FormSnapshotData;
  mappings: FormFieldMappingItem[];
  conflicts: FormMappingConflictItem[];
  missingInfo: FormMissingInfoItem[];
  onReviewMapping: (mappingId: string, decision: string) => void;
}

export const ApplicantMappingTablePanel: React.FC<MappingReviewTableProps> = ({
  snapshot,
  mappings,
  conflicts,
  missingInfo,
  onReviewMapping,
}) => {
  const fieldById = React.useMemo(() => {
    const map: Record<string, FormFieldItem> = {};
    for (const f of snapshot.fields) map[f.id] = f;
    return map;
  }, [snapshot.fields]);

  return (
    <div className="space-y-4">
      {conflicts.length > 0 && (
        <Card className="border-amber-500/40 bg-amber-950/10">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-semibold text-amber-300 flex items-center gap-2">
              <AlertTriangle className="h-4 w-4" />
              Detected Applicant Data Conflicts ({conflicts.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {conflicts.map((c) => (
              <div key={c.id} className="p-2 rounded bg-background/60 border border-amber-500/30 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-amber-200">{c.conflict_type}</span>: {c.description}
                </div>
                <Badge variant="outline" className="text-[10px] border-amber-500/40 text-amber-300">
                  {c.resolution_status}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {missingInfo.length > 0 && (
        <Card className="border-cyan-500/30 bg-surface/60">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <FileText className="h-4 w-4 text-accent-cyan" />
              Missing Applicant Information ({missingInfo.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {missingInfo.map((mi) => (
              <div key={mi.id} className="p-2 rounded bg-background/40 border border-border/40 flex items-center justify-between gap-2">
                <div>
                  <div className="font-medium text-foreground">{mi.question_text}</div>
                  <div className="text-[11px] text-foreground-muted">{mi.suggested_resolution}</div>
                </div>
                <Badge variant="outline" className="text-[10px]">
                  {mi.workflow_link_path}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <Card className="border-border/60 bg-surface/60">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-semibold">Observed Field to Applicant Data Provenance Map</CardTitle>
          <CardDescription className="text-xs">
            All values mapped locally with strict provenance. Zero browser fields modified or uploaded.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-2">
            {mappings.map((m) => {
              const f = fieldById[m.field_id];
              return (
                <div
                  key={m.id}
                  className="p-2.5 rounded border border-border/50 bg-background/40 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                >
                  <div className="space-y-0.5 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-foreground">{f?.question_text || f?.field_key || m.field_id}</span>
                      <Badge variant="outline" className="text-[10px] font-mono">
                        {m.mapping_type}
                      </Badge>
                      <Badge
                        variant="outline"
                        className={`text-[10px] ${
                          m.mapping_confidence === 'exact_verified' || m.mapping_confidence === 'validated_equivalent'
                            ? 'border-emerald-500/40 text-emerald-400'
                            : m.mapping_confidence === 'restricted' || m.mapping_confidence === 'conflicted'
                            ? 'border-rose-500/40 text-rose-400'
                            : 'border-amber-500/40 text-amber-400'
                        }`}
                      >
                        {m.mapping_confidence}
                      </Badge>
                    </div>
                    <div className="text-[11px] text-foreground-muted">
                      Source: {m.source_system || 'none'} {m.redacted_preview ? `• Preview: ${m.redacted_preview}` : ''}
                    </div>
                    <div className="text-[11px] text-foreground-secondary">{m.explanation}</div>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {m.requires_human_review && m.review_status === 'pending' && (
                      <>
                        <Button size="sm" variant="outline" className="h-7 text-[11px]" onClick={() => onReviewMapping(m.id, 'approve')}>
                          Approve
                        </Button>
                        <Button size="sm" variant="outline" className="h-7 text-[11px] text-rose-400" onClick={() => onReviewMapping(m.id, 'reject')}>
                          Reject
                        </Button>
                      </>
                    )}
                    <Badge variant="outline" className="text-[10px]">
                      {m.review_status}
                    </Badge>
                  </div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export const Stage33ReadinessPanel: React.FC<{
  readiness: FormReadinessReportData | null;
  sensitiveQuestions: FormSensitiveQuestionItem[];
  snapshot: FormSnapshotData;
}> = ({ readiness, sensitiveQuestions, snapshot }) => {
  return (
    <div className="space-y-4">
      <Card className="border-border/60 bg-surface/60">
        <CardHeader className="pb-2">
          <div className="flex items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm font-semibold flex items-center gap-2">
                <Target className="h-4 w-4 text-accent-primary" />
                Stage 33 Readiness & Handoff Verification
              </CardTitle>
              <CardDescription className="text-xs">
                Honest readiness state accounting for unobserved steps, missing facts, and sensitive approvals.
              </CardDescription>
            </div>
            {readiness && (
              <Badge variant="outline" className="text-xs border-accent-cyan/40 text-accent-cyan">
                {readiness.readiness_state}
              </Badge>
            )}
          </div>
        </CardHeader>
        <CardContent className="space-y-3 text-xs">
          {readiness ? (
            <>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                <div className="p-2 rounded bg-background/50 border border-border/40">
                  <span className="text-[10px] text-foreground-muted block">Coverage</span>
                  <span className="font-mono font-semibold">{readiness.coverage_state}</span>
                </div>
                <div className="p-2 rounded bg-background/50 border border-border/40">
                  <span className="text-[10px] text-foreground-muted block">Mapped / Observed</span>
                  <span className="font-mono font-semibold">
                    {readiness.mapped_fields_count} / {readiness.total_observed_fields}
                  </span>
                </div>
                <div className="p-2 rounded bg-background/50 border border-border/40">
                  <span className="text-[10px] text-foreground-muted block">Missing / Sensitive</span>
                  <span className="font-mono font-semibold">
                    {readiness.missing_fields_count} / {readiness.sensitive_questions_count}
                  </span>
                </div>
                <div className="p-2 rounded bg-background/50 border border-border/40">
                  <span className="text-[10px] text-foreground-muted block">Submission Boundary</span>
                  <span className="font-mono font-semibold text-emerald-400">
                    {readiness.submission_confirmed ? 'ERROR' : 'False (Blocked Stage 32)'}
                  </span>
                </div>
              </div>

              {readiness.blockers.length > 0 && (
                <div className="p-2.5 rounded border border-amber-500/30 bg-amber-950/10 space-y-1">
                  <div className="font-semibold text-amber-300 text-[11px]">Stage 33 Readiness Blockers</div>
                  {readiness.blockers.map((b, i) => (
                    <div key={i} className="text-amber-200/90 text-[11px]">• {b}</div>
                  ))}
                </div>
              )}

              <div>
                <h4 className="text-[11px] font-semibold uppercase tracking-wider text-foreground-muted mb-1">
                  Multi-Step & Conditional Summary ({snapshot.steps.length} step node(s), {snapshot.conditions.length} condition edge(s))
                </h4>
                <div className="space-y-1">
                  {snapshot.steps.map((st) => (
                    <div key={st.id} className="px-2.5 py-1.5 rounded bg-background/40 border border-border/30 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <GitBranch className="h-3.5 w-3.5 text-accent-cyan" />
                        <span>
                          #{st.step_order} {st.step_name}
                        </span>
                      </div>
                      <Badge variant="outline" className="text-[10px]">
                        {st.is_observed ? 'Observed' : 'Unobserved / Unknown'}
                      </Badge>
                    </div>
                  ))}
                </div>
              </div>

              {sensitiveQuestions.length > 0 && (
                <div>
                  <h4 className="text-[11px] font-semibold uppercase tracking-wider text-rose-400 mb-1 flex items-center gap-1.5">
                    <ShieldAlert className="h-3.5 w-3.5" />
                    Sensitive / Consent / Legal Questions ({sensitiveQuestions.length})
                  </h4>
                  <div className="space-y-1">
                    {sensitiveQuestions.map((sq) => (
                      <div key={sq.id} className="px-2.5 py-1.5 rounded bg-rose-950/10 border border-rose-500/30 flex items-center justify-between">
                        <span>
                          [{sq.sensitivity_category}] {sq.is_legal_attestation ? 'Legal Attestation' : sq.is_voluntary_disclosure ? 'Voluntary Disclosure' : 'Protected Eligibility'}
                        </span>
                        <Badge variant="outline" className="text-[10px] border-rose-500/40 text-rose-300">
                          <Lock className="h-3 w-3 mr-1" /> Auto-Fill Blocked
                        </Badge>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="text-foreground-muted">No readiness report available for selected snapshot.</div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
