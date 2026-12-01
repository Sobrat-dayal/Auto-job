import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileCheck2,
  Lock,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import type {
  DuplicateCheckItem,
  ReconciliationCaseItem,
  SubmissionApprovalItem,
  SubmissionAttemptItem,
  SubmissionBudgetSnapshotData,
  SubmissionPreflightReportData,
  SubmissionReceiptItem,
} from '@autonom/shared-types';

export const FinalPreflightReportPanel: React.FC<{
  report?: SubmissionPreflightReportData | null;
}> = ({ report }) => {
  if (!report) {
    return (
      <Card className="bg-surface-secondary/40 border-border/60">
        <CardHeader>
          <CardTitle className="text-sm font-medium">24-Point Final Submission Preflight</CardTitle>
          <CardDescription>
            Select a submission intent and run Final Preflight to verify job status, form drift, files, grants, duplicate history, and budgets.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const passedAll = report.outcome === 'passed' || report.outcome === 'passed_with_warnings';
  return (
    <Card className="bg-surface-secondary/40 border-border/60">
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between gap-3">
          <div>
            <CardTitle className="text-base flex items-center gap-2">
              {passedAll ? (
                <ShieldCheck className="h-4 w-4 text-emerald-400" />
              ) : (
                <ShieldAlert className="h-4 w-4 text-amber-400" />
              )}
              Final Preflight Report
            </CardTitle>
            <CardDescription className="mt-1">{report.summary}</CardDescription>
          </div>
          <Badge variant={passedAll ? 'success' : 'warning'}>{report.outcome}</Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-3 gap-3 text-xs">
          <div className="rounded-md bg-background/50 p-2.5 border border-border/40">
            <div className="text-text-secondary">Checks Passed</div>
            <div className="text-lg font-semibold text-emerald-400">{report.passed_checks_count}</div>
          </div>
          <div className="rounded-md bg-background/50 p-2.5 border border-border/40">
            <div className="text-text-secondary">Checks Failed</div>
            <div className="text-lg font-semibold text-rose-400">{report.failed_checks_count}</div>
          </div>
          <div className="rounded-md bg-background/50 p-2.5 border border-border/40">
            <div className="text-text-secondary">Bindings</div>
            <div className="text-xs font-mono text-accent-cyan mt-1">
              Dossier v{String(report.version_bindings?.dossier_version ?? 1)} / Form v
              {String(report.version_bindings?.form_version ?? 1)}
            </div>
          </div>
        </div>

        <div className="space-y-1.5 max-h-[340px] overflow-y-auto pr-1">
          {report.checks.map((chk) => (
            <div
              key={chk.check_number}
              className="flex items-start justify-between gap-3 rounded-md bg-background/40 px-3 py-2 border border-border/30 text-xs"
            >
              <div className="flex items-start gap-2">
                {chk.passed ? (
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 mt-0.5 shrink-0" />
                ) : (
                  <XCircle className="h-3.5 w-3.5 text-rose-400 mt-0.5 shrink-0" />
                )}
                <div>
                  <div className="font-medium text-text-primary">
                    {chk.check_number}. {chk.title}
                  </div>
                  <div className="text-text-secondary">{chk.evidence_summary}</div>
                </div>
              </div>
              <Badge variant={chk.passed ? 'neutral' : 'error'} className="shrink-0">
                {chk.outcome_code}
              </Badge>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
};

export const SubmissionApprovalsPanel: React.FC<{
  approvals: SubmissionApprovalItem[];
  onDecide: (approvalId: string, decision: 'approved' | 'rejected' | 'revoked') => void;
}> = ({ approvals, onDecide }) => (
  <Card className="bg-surface-secondary/40 border-border/60">
    <CardHeader>
      <CardTitle className="text-base flex items-center gap-2">
        <Lock className="h-4 w-4 text-accent-cyan" />
        Submission Authorization & Approval Center
      </CardTitle>
      <CardDescription>
        Explicit per-application approvals, standing grant scope checks, and sensitive/legal attestation gates.
      </CardDescription>
    </CardHeader>
    <CardContent className="space-y-2.5">
      {approvals.length === 0 ? (
        <div className="text-xs text-text-secondary py-6 text-center">
          No pending or recorded explicit submission approval links yet.
        </div>
      ) : (
        approvals.map((ap) => (
          <div
            key={ap.id}
            className="flex flex-wrap items-center justify-between gap-3 rounded-md bg-background/50 p-3 border border-border/40 text-xs"
          >
            <div>
              <div className="font-medium text-text-primary">
                {ap.employer_name} — <span className="font-mono text-accent-cyan">{ap.portal_origin}</span>
              </div>
              <div className="text-text-secondary mt-0.5">
                Mode: {ap.authorization_mode} · Dossier v{ap.dossier_version} · Decision:{' '}
                <span className="font-semibold text-text-primary">{ap.decision}</span>
              </div>
            </div>
            <div className="flex items-center gap-2">
              {ap.decision === 'pending' && (
                <>
                  <Button
                    size="sm"
                    variant="primary"
                    onClick={() => onDecide(ap.id, 'approved')}
                  >
                    Approve Exact Submission
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => onDecide(ap.id, 'rejected')}
                  >
                    Reject
                  </Button>
                </>
              )}
              {ap.decision === 'approved' && !ap.is_revoked && (
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={() => onDecide(ap.id, 'revoked')}
                >
                  Revoke Grant
                </Button>
              )}
            </div>
          </div>
        ))
      )}
    </CardContent>
  </Card>
);

export const ReceiptsAndEvidencePanel: React.FC<{
  receipts: SubmissionReceiptItem[];
  attempts: SubmissionAttemptItem[];
}> = ({ receipts, attempts }) => (
  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
    <Card className="bg-surface-secondary/40 border-border/60">
      <CardHeader>
        <CardTitle className="text-base flex items-center gap-2">
          <FileCheck2 className="h-4 w-4 text-emerald-400" />
          Verified Submission Receipts & Stage 35 Handoff
        </CardTitle>
        <CardDescription>
          Authoritative receipts distinguish externally verified confirmations from user-reported entries.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2.5">
        {receipts.length === 0 ? (
          <div className="text-xs text-text-secondary py-6 text-center">No confirmed submission receipts yet.</div>
        ) : (
          receipts.map((rec) => (
            <div key={rec.id} className="rounded-md bg-background/50 p-3 border border-border/40 text-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-medium text-text-primary">{rec.employer_name}</span>
                <Badge variant={rec.is_user_reported ? 'warning' : 'success'}>
                  {rec.is_user_reported ? 'UserReported' : 'ExternallyVerified'}
                </Badge>
              </div>
              <div className="text-text-secondary">{rec.report_summary}</div>
              <div className="font-mono text-[11px] text-accent-cyan">
                Confirmation ID: {rec.confirmation_id || 'IdentifierAbsent (Confirmed via Portal Message)'}
              </div>
              <div className="text-[11px] text-text-secondary">
                Stage 35 Contract v{rec.stage35_handoff?.contract_version || '34.1.0'} · Attempt {rec.attempt_id}
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>

    <Card className="bg-surface-secondary/40 border-border/60">
      <CardHeader>
        <CardTitle className="text-base">Write-Ahead Submission Attempts</CardTitle>
        <CardDescription>
          Immutable dispatch state ledger distinguishing NotDispatched from OutcomeUnknown and ConfirmedSubmitted.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2.5">
        {attempts.length === 0 ? (
          <div className="text-xs text-text-secondary py-6 text-center">No submission attempts executed yet.</div>
        ) : (
          attempts.map((a) => (
            <div key={a.id} className="rounded-md bg-background/50 p-3 border border-border/40 text-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-medium text-text-primary">
                  Attempt #{a.attempt_number} — {a.employer_name}
                </span>
                <Badge
                  variant={
                    a.outcome_classification === 'confirmed_submitted'
                      ? 'success'
                      : a.outcome_classification === 'outcome_unknown'
                      ? 'warning'
                      : 'neutral'
                  }
                >
                  {a.outcome_classification || a.current_state}
                </Badge>
              </div>
              <div className="text-text-secondary">
                Method: {a.execution_method} · Dispatch: <span className="font-mono">{a.dispatch_state}</span>
              </div>
              {a.outcome_summary && <div className="text-text-secondary">{a.outcome_summary}</div>}
            </div>
          ))
        )}
      </CardContent>
    </Card>
  </div>
);

export const ReconciliationAndRecoveryPanel: React.FC<{
  cases: ReconciliationCaseItem[];
  onReconcile: (
    caseId: string,
    payload: { manual_outcome?: string; portal_dashboard_html?: string; notes?: string }
  ) => void;
}> = ({ cases, onReconcile }) => {
  const [dashboardInput, setDashboardInput] = useState<Record<string, string>>({});

  return (
    <Card className="bg-surface-secondary/40 border-border/60">
      <CardHeader>
        <CardTitle className="text-base flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-amber-400" />
          Unknown Outcomes, Crash Recovery & Reconciliation Center
        </CardTitle>
        <CardDescription>
          OutcomeUnknown attempts are NEVER silently retried. Inspect portal status or confirm non-submission before any retry is allowed.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {cases.length === 0 ? (
          <div className="text-xs text-text-secondary py-6 text-center">
            No uncertain submission outcomes or reconciliation cases open.
          </div>
        ) : (
          cases.map((c) => (
            <div key={c.id} className="rounded-md bg-background/50 p-3.5 border border-amber-500/30 text-xs space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium text-text-primary flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5 text-amber-400" />
                  Case {c.id.slice(0, 8)} — Attempt {c.attempt_id.slice(0, 8)}
                </span>
                <Badge variant="warning">{c.result_state}</Badge>
              </div>
              <div className="text-text-secondary">{c.uncertainty_reason}</div>
              <div className="text-[11px] font-mono text-accent-cyan">
                Last Known Action: {c.last_known_action} · Next Permitted: {c.next_permitted_action}
              </div>

              {(c.result_state === 'still_unknown' || c.result_state === 'needs_user_review') && (
                <div className="pt-2 space-y-2 border-t border-border/40">
                  <input
                    type="text"
                    placeholder="Optional portal dashboard HTML snippet to verify receipt..."
                    value={dashboardInput[c.id] || ''}
                    onChange={(e) => setDashboardInput((prev) => ({ ...prev, [c.id]: e.target.value }))}
                    className="w-full rounded bg-surface-primary px-2.5 py-1.5 text-xs border border-border/60"
                  />
                  <div className="flex flex-wrap gap-2">
                    {dashboardInput[c.id] && (
                      <Button
                        size="sm"
                        onClick={() =>
                          onReconcile(c.id, { portal_dashboard_html: dashboardInput[c.id] })
                        }
                      >
                        Verify Portal Dashboard
                      </Button>
                    )}
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() =>
                        onReconcile(c.id, {
                          manual_outcome: 'confirmed_submitted',
                          notes: 'User verified employer portal receipt',
                        })
                      }
                    >
                      Mark Received (UserReported)
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        onReconcile(c.id, {
                          manual_outcome: 'confirmed_not_submitted',
                          notes: 'User verified portal shows zero application on file',
                        })
                      }
                    >
                      Confirm Not Submitted (Unlock Safe Retry)
                    </Button>
                  </div>
                </div>
              )}
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
};

export const DuplicatesAndBudgetsPanel: React.FC<{
  duplicates: DuplicateCheckItem[];
  budgets?: SubmissionBudgetSnapshotData | null;
}> = ({ duplicates, budgets }) => (
  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
    <Card className="bg-surface-secondary/40 border-border/60">
      <CardHeader>
        <CardTitle className="text-base">Duplicate Prevention Audit</CardTitle>
        <CardDescription>
          Protects against same-job, canonical cluster, and concurrent multi-agent double submissions.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        {duplicates.length === 0 ? (
          <div className="text-xs text-text-secondary py-6 text-center">No duplicate check records yet.</div>
        ) : (
          duplicates.map((d) => (
            <div key={d.id} className="rounded-md bg-background/50 p-2.5 border border-border/40 text-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-mono text-text-primary">{d.canonical_job_id}</span>
                <Badge variant={d.has_duplicate_blocker ? 'error' : 'neutral'}>
                  {d.history_classification}
                </Badge>
              </div>
              <div className="text-text-secondary">{d.reason}</div>
            </div>
          ))
        )}
      </CardContent>
    </Card>

    <Card className="bg-surface-secondary/40 border-border/60">
      <CardHeader>
        <CardTitle className="text-base">Submission Budgets & Cooldowns</CardTitle>
        <CardDescription>
          Daily, weekly, per-employer, and per-platform limits; OutcomeUnknown intentionally retains budget capacity.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {budgets ? (
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-md bg-background/50 p-3 border border-border/40">
              <div className="text-text-secondary">Daily Remaining</div>
              <div className="text-lg font-semibold text-accent-cyan">
                {budgets.daily_remaining} / {budgets.daily_limit}
              </div>
            </div>
            <div className="rounded-md bg-background/50 p-3 border border-border/40">
              <div className="text-text-secondary">Weekly Remaining</div>
              <div className="text-lg font-semibold text-accent-cyan">
                {budgets.weekly_remaining} / {budgets.weekly_limit}
              </div>
            </div>
            <div className="rounded-md bg-background/50 p-3 border border-border/40">
              <div className="text-text-secondary">Per-Employer Cap</div>
              <div className="text-lg font-semibold text-text-primary">{budgets.employer_limit}</div>
            </div>
            <div className="rounded-md bg-background/50 p-3 border border-border/40">
              <div className="text-text-secondary">OutcomeUnknown Holding Slot</div>
              <div className="text-lg font-semibold text-amber-400">
                {budgets.unknown_outcomes_holding_budget}
              </div>
            </div>
          </div>
        ) : (
          <div className="text-xs text-text-secondary">Loading budget snapshot...</div>
        )}
      </CardContent>
    </Card>
  </div>
);
