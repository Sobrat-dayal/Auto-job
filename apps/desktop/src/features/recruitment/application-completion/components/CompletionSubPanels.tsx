import React from 'react';
import {
  CheckCircle2,
  XCircle,
  AlertTriangle,
  ShieldAlert,
  Lock,
  FileText,
  Eye,
  GitBranch,
  History,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import type {
  CompletionFieldActionItem,
  DocumentAttachmentRecordItem,
  PreSubmissionReportData,
  SideEffectLedgerItem,
  CompletionValidationErrorItem,
  CompletionCheckpointItem,
} from '@autonom/shared-types';

export const FieldCompletionInspectorPanel: React.FC<{
  fields: CompletionFieldActionItem[];
  validationErrors: CompletionValidationErrorItem[];
}> = ({ fields, validationErrors }) => {
  if (fields.length === 0) {
    return (
      <Card className="border-border/60 bg-surface/50">
        <CardContent className="p-6 text-center text-xs text-foreground-muted">
          No field execution records yet. Create and start a completion session to inspect live DOM/AX/Visual field executions.
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <Card className="border-border/60 bg-surface/60">
        <CardHeader className="p-4 pb-2">
          <CardTitle className="text-sm">Field Execution & Readback Inspector ({fields.length})</CardTitle>
          <CardDescription className="text-xs">
            Every entered field is verified via live DOM/accessibility readback or post-action visual grounding.
          </CardDescription>
        </CardHeader>
        <CardContent className="p-4 pt-2">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="border-b border-border/60 text-foreground-muted">
                <tr>
                  <th className="py-2 pr-3">Field / Question</th>
                  <th className="py-2 pr-3">Control</th>
                  <th className="py-2 pr-3">Value Source & Preview</th>
                  <th className="py-2 pr-3">Method & Locator</th>
                  <th className="py-2 pr-3">Action Status</th>
                  <th className="py-2">Readback Verification</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/40">
                {fields.map((f) => (
                  <tr key={f.id} className="hover:bg-surface-elevated/30">
                    <td className="py-2.5 pr-3">
                      <div className="font-medium text-foreground">{f.field_label}</div>
                      <div className="text-[10px] font-mono text-foreground-muted">
                        {f.field_key} • {f.semantic_category}
                      </div>
                    </td>
                    <td className="py-2.5 pr-3">
                      <Badge variant="outline" className="text-[10px]">{f.control_type}</Badge>
                    </td>
                    <td className="py-2.5 pr-3">
                      <div className="font-mono text-[11px] text-accent-cyan">
                        {f.redacted_value_preview || '—'}
                      </div>
                      <div className="text-[10px] text-foreground-muted">
                        src: {f.value_source_system}
                      </div>
                    </td>
                    <td className="py-2.5 pr-3">
                      <div className="text-[11px]">{f.execution_method}</div>
                      <div className="text-[10px] font-mono text-foreground-muted truncate max-w-[180px]">
                        {f.selected_locator || '—'}
                      </div>
                    </td>
                    <td className="py-2.5 pr-3">
                      <Badge
                        variant={f.status === 'verified' ? 'cyan' : f.requires_review ? 'warning' : 'outline'}
                        className="text-[10px]"
                      >
                        {f.status}
                      </Badge>
                      {f.review_reason && (
                        <div className="text-[10px] text-amber-400 mt-0.5 max-w-[200px]">
                          {f.review_reason}
                        </div>
                      )}
                    </td>
                    <td className="py-2.5">
                      <Badge
                        variant={f.verification_state.startsWith('verified') || f.verification_state === 'visually_supported' ? 'cyan' : 'outline'}
                        className="text-[10px]"
                      >
                        {f.verification_state}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {validationErrors.length > 0 && (
        <Card className="border-amber-500/40 bg-amber-950/10">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="text-sm flex items-center gap-2 text-amber-300">
              <AlertTriangle className="h-4 w-4" /> Portal Validation Errors ({validationErrors.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-2 space-y-2">
            {validationErrors.map((err) => (
              <div key={err.id} className="p-2 rounded border border-border/50 bg-surface/60 text-xs flex justify-between">
                <div>
                  <span className="font-mono text-amber-300">[{err.error_category}]</span>{' '}
                  <span>{err.raw_error_message}</span>
                </div>
                <Badge variant={err.is_resolved ? 'cyan' : 'warning'} className="text-[10px]">
                  {err.is_resolved ? 'Resolved' : 'Unresolved'}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
};

export const DocumentAttachmentPanel: React.FC<{
  attachments: DocumentAttachmentRecordItem[];
}> = ({ attachments }) => {
  return (
    <Card className="border-border/60 bg-surface/60">
      <CardHeader className="p-4 pb-2">
        <CardTitle className="text-sm flex items-center gap-2">
          <FileText className="h-4 w-4 text-accent-cyan" /> Approved Document Attachment Manager ({attachments.length})
        </CardTitle>
        <CardDescription className="text-xs">
          Displays only confirmed local artifacts verified by SHA-256 checksum and exact intent/profile scope. Never reports Upload Complete without portal evidence.
        </CardDescription>
      </CardHeader>
      <CardContent className="p-4 pt-2 space-y-2">
        {attachments.length === 0 ? (
          <div className="p-4 text-center text-xs text-foreground-muted">
            No document attachments executed yet for this session.
          </div>
        ) : (
          attachments.map((att) => (
            <div key={att.id} className="p-3 rounded-lg border border-border/60 bg-surface-elevated/30 flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="font-medium text-xs text-foreground">
                  {att.filename}{' '}
                  <Badge variant="outline" className="ml-1 text-[10px]">{att.document_type}</Badge>
                  <Badge variant="outline" className="ml-1 text-[10px] uppercase">{att.file_format}</Badge>
                </div>
                <div className="text-[10px] font-mono text-foreground-muted mt-1">
                  Artifact: {att.artifact_id} ({att.artifact_version}) • Size: {att.file_size_bytes} bytes • SHA256: {(att.actual_sha256 || att.expected_sha256 || 'pending').slice(0, 16)}...
                </div>
                {att.error_message && (
                  <div className="text-[11px] text-rose-400 mt-1">{att.error_message}</div>
                )}
              </div>
              <Badge
                variant={
                  att.upload_status === 'upload_completed_where_confirmed' || att.upload_status === 'file_selected_locally'
                    ? 'cyan'
                    : att.upload_status === 'outcome_unknown' || att.upload_status === 'blocked'
                      ? 'warning'
                      : 'outline'
                }
                className="text-[10px]"
              >
                {att.upload_status}
              </Badge>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
};

export const PreSubmissionReportPanel: React.FC<{
  report: PreSubmissionReportData | null;
  onRunVerify: () => void;
  isVerifying: boolean;
}> = ({ report, onRunVerify, isVerifying }) => {
  return (
    <div className="space-y-4">
      <Card className="border-cyan-500/40 bg-surface/70">
        <CardHeader className="p-4 pb-2 flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-sm flex items-center gap-2">
              <Lock className="h-4 w-4 text-accent-cyan" /> Stage 34 Submission Boundary & Pre-Submission Verification
            </CardTitle>
            <CardDescription className="text-xs">
              20-point verification report. Stage 33 prepares and verifies the portal form cleanly and halts strictly before clicking Submit.
            </CardDescription>
          </div>
          <Button size="sm" variant="outline" onClick={onRunVerify} disabled={isVerifying}>
            <Eye className="h-3.5 w-3.5 mr-1.5" /> Re-Verify Pre-Submission
          </Button>
        </CardHeader>
        <CardContent className="p-4 pt-2 space-y-3">
          {report ? (
            <>
              <div className="p-3 rounded-lg border border-border/60 bg-surface-elevated/40 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-xs font-semibold text-foreground">
                    {report.readiness_state === 'ready_for_stage34_review'
                      ? 'Ready for Stage 34 submission review'
                      : `Handoff Blocked: ${report.readiness_state}`}
                  </div>
                  <div className="text-[11px] font-mono text-foreground-muted mt-0.5">
                    {report.current_portal_url} • Step: {report.current_step_key} • Submitted in Stage 33: {String(report.submission_executed)}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={report.readiness_state === 'ready_for_stage34_review' ? 'cyan' : 'warning'}>
                    {report.readiness_state}
                  </Badge>
                  <Badge variant="outline" className="border-cyan-500/40 text-accent-cyan">
                    Boundary Locked: No Submit Button in Stage 33
                  </Badge>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {report.checks.map((chk) => (
                  <div key={chk.check_number} className="p-2 rounded border border-border/50 bg-surface/50 text-xs flex items-start gap-2">
                    {chk.passed ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0 mt-0.5" />
                    ) : (
                      <XCircle className="h-3.5 w-3.5 text-amber-400 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <div className="font-medium text-foreground">
                        #{chk.check_number} {chk.title}
                      </div>
                      <div className="text-[10px] text-foreground-muted">{chk.evidence_summary}</div>
                    </div>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="text-xs text-foreground-muted p-4 text-center">
              Click "Re-Verify Pre-Submission" or start the completion session to run all 20 Stage 33 checks.
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};

export const SideEffectAndRecoveryPanel: React.FC<{
  sideEffects: SideEffectLedgerItem[];
  checkpoints: CompletionCheckpointItem[];
  onResumeRecovery: () => void;
}> = ({ sideEffects, checkpoints, onResumeRecovery }) => {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <Card className="border-border/60 bg-surface/60">
        <CardHeader className="p-4 pb-2">
          <CardTitle className="text-sm flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-accent-cyan" /> External Side-Effect Ledger ({sideEffects.length})
          </CardTitle>
          <CardDescription className="text-xs">
            Tracks attempted, completed, failed, and uncertain (OutcomeUnknown) external portal mutations.
          </CardDescription>
        </CardHeader>
        <CardContent className="p-4 pt-2 space-y-2 max-h-[340px] overflow-y-auto">
          {sideEffects.length === 0 ? (
            <div className="text-xs text-foreground-muted">No side effects recorded yet.</div>
          ) : (
            sideEffects.map((se) => (
              <div key={se.id} className="p-2 rounded border border-border/50 bg-surface-elevated/30 text-xs flex justify-between items-start">
                <div>
                  <div className="font-mono text-foreground">{se.action_type}</div>
                  <div className="text-[10px] text-foreground-muted">
                    {se.side_effect_classification} • Grant: {se.authorization_ref || 'none'}
                  </div>
                  {se.verification_evidence && (
                    <div className="text-[10px] text-foreground-secondary mt-0.5">{se.verification_evidence}</div>
                  )}
                </div>
                <Badge variant={se.outcome === 'completed' ? 'cyan' : se.outcome === 'outcome_unknown' ? 'warning' : 'outline'} className="text-[10px]">
                  {se.outcome}
                </Badge>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Card className="border-border/60 bg-surface/60">
        <CardHeader className="p-4 pb-2 flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-sm flex items-center gap-2">
              <History className="h-4 w-4 text-accent-primary" /> Durable Checkpoints ({checkpoints.length})
            </CardTitle>
            <CardDescription className="text-xs">
              Crash recovery reconciles live DOM state before resuming pending work.
            </CardDescription>
          </div>
          <Button size="sm" variant="outline" onClick={onResumeRecovery}>
            <GitBranch className="h-3.5 w-3.5 mr-1.5" /> Recover & Reconcile
          </Button>
        </CardHeader>
        <CardContent className="p-4 pt-2 space-y-2 max-h-[340px] overflow-y-auto">
          {checkpoints.length === 0 ? (
            <div className="text-xs text-foreground-muted">No checkpoints captured yet.</div>
          ) : (
            checkpoints.map((c) => (
              <div key={c.id} className="p-2 rounded border border-border/50 bg-surface-elevated/30 text-xs flex justify-between items-center">
                <div>
                  <div className="font-medium text-foreground">
                    #{c.sequence_index} {c.milestone_name}
                  </div>
                  <div className="text-[10px] font-mono text-foreground-muted">
                    Step: {c.current_step_key} • Hash: {c.state_hash.slice(0, 14)}...
                  </div>
                </div>
                <Badge variant="outline" className="text-[10px]">v{c.form_schema_version}</Badge>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
};
