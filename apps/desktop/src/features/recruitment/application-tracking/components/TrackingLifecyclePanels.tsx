import React, { useState } from 'react';
import {
  AlertTriangle,
  Award,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  GitMerge,
  MessageSquare,
  RefreshCw,
  ShieldAlert,
  Upload,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import type {
  TrackingAttentionItem,
  TrackingDetailData,
  TrackingDuplicateItem,
  TrackingFollowUpItem,
} from '@autonom/shared-types';

export const TrackingDetailPanel: React.FC<{
  detail: TrackingDetailData;
  onManualUpdate: (payload: {
    employer_stage?: string;
    application_outcome?: string;
    reason: string;
  }) => void;
  onResolveConflict: (payload: {
    chosen_employer_stage: string;
    chosen_outcome?: string;
    reason: string;
  }) => void;
  onRebuildProjection: () => void;
  onRecordResponse: (payload: { response_type: string; summary: string }) => void;
  onRecordAssessment: (payload: { title: string; due_at?: string }) => void;
  onRecordInterview: (payload: { title: string; round_type: string; round_number: number }) => void;
  onRecordOffer: (payload: { base_salary?: number; currency: string; notes?: string }) => void;
  onDecideOffer: (offerId: string, decision: string) => void;
  onWithdraw: (reasonCode: string, detail?: string) => void;
  onAddNote: (content: string) => void;
  onRequestFollowUp: () => void;
  onCheckPortal: () => void;
}> = ({
  detail,
  onManualUpdate,
  onResolveConflict,
  onRebuildProjection,
  onRecordResponse,
  onRecordAssessment,
  onRecordInterview,
  onRecordOffer,
  onDecideOffer,
  onWithdraw,
  onAddNote,
  onRequestFollowUp,
  onCheckPortal,
}) => {
  const { record } = detail;
  const [stageInput, setStageInput] = useState(record.employer_stage);
  const [outcomeInput, setOutcomeInput] = useState(record.application_outcome);
  const [reasonInput, setReasonInput] = useState('Manual update via desktop workspace');
  const [noteText, setNoteText] = useState('');
  const [respText, setRespText] = useState('');
  const [assessTitle, setAssessTitle] = useState('');
  const [ivTitle, setIvTitle] = useState('');
  const [offerSalary, setOfferSalary] = useState('160000');

  return (
    <Card className="bg-surface-secondary/40 border-border/60">
      <CardHeader className="pb-3 border-b border-border/40">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <CardTitle className="text-base">{record.job_title}</CardTitle>
            <CardDescription className="mt-0.5">
              {record.employer_name} · Source: {record.source_platform || record.portal_id || 'manual'} · ID: {record.id.slice(0, 8)}
            </CardDescription>
          </div>
          <div className="flex flex-wrap gap-1.5">
            <Badge variant={record.operational_state === 'submitted_confirmed' ? 'success' : 'warning'}>
              Op: {record.operational_state}
            </Badge>
            <Badge variant="cyan">Stage: {record.employer_stage}</Badge>
            <Badge variant={record.application_outcome === 'rejected' ? 'error' : 'outline'}>
              Outcome: {record.application_outcome}
            </Badge>
            <Badge variant="neutral">Job: {record.job_posting_status}</Badge>
            <Badge variant={record.has_status_conflict ? 'error' : 'outline'}>
              Provenance: {record.provenance_status}
            </Badge>
          </div>
        </div>
      </CardHeader>

      <CardContent className="p-4 space-y-5">
        {record.has_status_conflict && (
          <div className="p-3 rounded-lg border border-red-500/40 bg-red-500/10 space-y-2 text-xs">
            <div className="flex items-center gap-2 font-semibold text-red-300">
              <ShieldAlert className="h-4 w-4" />
              Status Conflict Detected Across Sources
            </div>
            <p className="text-foreground-secondary">
              Incompatible stage/outcome signals were preserved in the immutable event ledger. Resolve explicitly below:
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() =>
                  onResolveConflict({
                    chosen_employer_stage: stageInput,
                    chosen_outcome: outcomeInput,
                    reason: reasonInput || 'User confirmed winning status',
                  })
                }
              >
                Resolve Conflict Using Selected Stage & Outcome
              </Button>
            </div>
          </div>
        )}

        {/* Quick Actions Bar */}
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={onCheckPortal}>
            <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
            Read-Only Portal Check
          </Button>
          <Button size="sm" variant="outline" onClick={onRebuildProjection}>
            <ClipboardCheck className="h-3.5 w-3.5 mr-1.5" />
            Rebuild Projection ({detail.events.length} events)
          </Button>
          <Button size="sm" variant="outline" onClick={onRequestFollowUp}>
            <MessageSquare className="h-3.5 w-3.5 mr-1.5" />
            Evaluate Follow-Up
          </Button>
          <Button size="sm" variant="destructive" onClick={() => onWithdraw('applicant_withdrew', 'Withdrawn from tracking drawer')}>
            Withdraw Application
          </Button>
        </div>

        {/* Manual Status / Outcome Update */}
        <div className="p-3 rounded-lg border border-border/50 bg-background/40 space-y-2">
          <div className="text-xs font-semibold">Manual Stage & Outcome Update (UserReported Provenance)</div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-2">
            <select
              className="rounded border border-border bg-surface px-2 py-1.5 text-xs"
              value={stageInput}
              onChange={(e) => setStageInput(e.target.value)}
            >
              {[
                'not_yet_known',
                'application_received',
                'under_review',
                'screening_scheduled',
                'assessment_invited',
                'assessment_completed',
                'interview_invited',
                'interview_in_progress',
                'interview_completed',
                'final_round',
                'offer_extended',
                'closed_rejected',
                'closed_withdrawn',
              ].map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
            <select
              className="rounded border border-border bg-surface px-2 py-1.5 text-xs"
              value={outcomeInput}
              onChange={(e) => setOutcomeInput(e.target.value)}
            >
              {[
                'undecided',
                'offer_received',
                'offer_accepted',
                'offer_declined',
                'hired_confirmed',
                'rejected',
                'withdrawn_by_applicant',
                'expired_no_outcome',
              ].map((out) => (
                <option key={out} value={out}>
                  {out}
                </option>
              ))}
            </select>
            <input
              type="text"
              value={reasonInput}
              onChange={(e) => setReasonInput(e.target.value)}
              placeholder="Reason for update"
              className="rounded border border-border bg-surface px-2 py-1.5 text-xs"
            />
            <Button
              size="sm"
              onClick={() =>
                onManualUpdate({
                  employer_stage: stageInput,
                  application_outcome: outcomeInput,
                  reason: reasonInput,
                })
              }
            >
              Apply Update
            </Button>
          </div>
        </div>

        {/* Lifecycle Event Logging (Response / Assessment / Interview / Offer) */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          <div className="p-3 rounded border border-border/50 bg-background/40 space-y-2">
            <div className="font-semibold">Log Employer Response / Assessment</div>
            <div className="flex gap-2">
              <input
                type="text"
                value={respText}
                onChange={(e) => setRespText(e.target.value)}
                placeholder="Recruiter outreach / acknowledgment summary"
                className="flex-1 rounded border border-border bg-surface px-2 py-1"
              />
              <Button
                size="sm"
                variant="outline"
                disabled={!respText.trim()}
                onClick={() => {
                  onRecordResponse({ response_type: 'recruiter_outreach', summary: respText });
                  setRespText('');
                }}
              >
                Log Response
              </Button>
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={assessTitle}
                onChange={(e) => setAssessTitle(e.target.value)}
                placeholder="Assessment title (e.g. Take-home)"
                className="flex-1 rounded border border-border bg-surface px-2 py-1"
              />
              <Button
                size="sm"
                variant="outline"
                disabled={!assessTitle.trim()}
                onClick={() => {
                  onRecordAssessment({ title: assessTitle });
                  setAssessTitle('');
                }}
              >
                Add Assessment
              </Button>
            </div>
          </div>

          <div className="p-3 rounded border border-border/50 bg-background/40 space-y-2">
            <div className="font-semibold">Log Interview Round / Offer</div>
            <div className="flex gap-2">
              <input
                type="text"
                value={ivTitle}
                onChange={(e) => setIvTitle(e.target.value)}
                placeholder="Interview round title (e.g. Systems Design)"
                className="flex-1 rounded border border-border bg-surface px-2 py-1"
              />
              <Button
                size="sm"
                variant="outline"
                disabled={!ivTitle.trim()}
                onClick={() => {
                  onRecordInterview({
                    title: ivTitle,
                    round_type: 'technical',
                    round_number: detail.interviews.length + 1,
                  });
                  setIvTitle('');
                }}
              >
                Add Interview
              </Button>
            </div>
            <div className="flex gap-2">
              <input
                type="number"
                value={offerSalary}
                onChange={(e) => setOfferSalary(e.target.value)}
                placeholder="Base salary"
                className="flex-1 rounded border border-border bg-surface px-2 py-1"
              />
              <Button
                size="sm"
                variant="outline"
                onClick={() =>
                  onRecordOffer({ base_salary: Number(offerSalary) || undefined, currency: 'USD' })
                }
              >
                Record Offer
              </Button>
            </div>
          </div>
        </div>

        {/* Recorded Offers with explicit Accept vs Confirm Hired controls */}
        {detail.offers.length > 0 && (
          <div className="space-y-2">
            <div className="text-xs font-semibold flex items-center gap-1.5">
              <Award className="h-3.5 w-3.5 text-emerald-400" />
              Offers ({detail.offers.length})
            </div>
            {detail.offers.map((off) => (
              <div
                key={String(off.id)}
                className="p-2.5 rounded border border-border/50 bg-background/40 flex flex-wrap items-center justify-between gap-2 text-xs"
              >
                <div>
                  <span className="font-mono font-semibold">
                    {off.base_salary ? `${String(off.currency)} ${String(off.base_salary)}` : 'Compensation recorded'}
                  </span>
                  <Badge variant="outline" className="ml-2 text-[10px]">
                    {String(off.offer_status)}
                  </Badge>
                </div>
                <div className="flex gap-1.5">
                  <Button size="sm" variant="outline" onClick={() => onDecideOffer(String(off.id), 'accepted')}>
                    Accept Offer
                  </Button>
                  <Button size="sm" variant="primary" onClick={() => onDecideOffer(String(off.id), 'confirm_hired')}>
                    Confirm Hired
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => onDecideOffer(String(off.id), 'declined')}>
                    Decline
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Notes */}
        <div className="space-y-2">
          <div className="text-xs font-semibold">Local Applicant Notes ({detail.notes.length})</div>
          <div className="flex gap-2">
            <input
              type="text"
              value={noteText}
              onChange={(e) => setNoteText(e.target.value)}
              placeholder="Add interview prep or status note..."
              className="flex-1 rounded border border-border bg-surface px-2 py-1 text-xs"
            />
            <Button
              size="sm"
              variant="outline"
              disabled={!noteText.trim()}
              onClick={() => {
                onAddNote(noteText);
                setNoteText('');
              }}
            >
              Add Note
            </Button>
          </div>
        </div>

        {/* Immutable Event & History Timeline */}
        <div className="space-y-2">
          <div className="text-xs font-semibold flex items-center gap-1.5">
            <Clock className="h-3.5 w-3.5 text-accent-cyan" />
            Append-Only Tracking Event Ledger ({detail.events.length})
          </div>
          <div className="max-h-56 overflow-y-auto space-y-1.5 pr-1">
            {detail.events.map((ev) => (
              <div
                key={ev.id}
                className="p-2 rounded border border-border/40 bg-background/30 text-[11px] flex items-start justify-between gap-2"
              >
                <div>
                  <span className="font-mono font-semibold text-accent-cyan">#{ev.sequence_number} {ev.event_type}</span>
                  <div className="text-foreground-muted">
                    Source: {ev.source_kind} · Provenance: {ev.provenance}
                    {ev.employer_stage_after ? ` · Stage -> ${ev.employer_stage_after}` : ''}
                    {ev.outcome_after ? ` · Outcome -> ${ev.outcome_after}` : ''}
                  </div>
                </div>
                <span className="font-mono text-[10px] text-foreground-muted shrink-0">
                  {new Date(ev.event_timestamp).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        </div>
      </CardContent>
    </Card>
  );
};

export const AttentionAndFollowUpsPanel: React.FC<{
  attentionItems: TrackingAttentionItem[];
  followUps: TrackingFollowUpItem[];
  onResolveAttention: (itemId: string) => void;
  onFollowUpAction: (id: string, action: string) => void;
}> = ({ attentionItems, followUps, onResolveAttention, onFollowUpAction }) => (
  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
    <Card className="bg-surface-secondary/40 border-border/60">
      <CardHeader>
        <CardTitle className="text-sm flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-amber-400" />
          Needs Attention Queue ({attentionItems.length})
        </CardTitle>
        <CardDescription>Uncertain submissions, status conflicts, due deadlines, and portal auth blocks.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2.5">
        {attentionItems.length === 0 ? (
          <p className="text-xs text-foreground-muted">No open attention items.</p>
        ) : (
          attentionItems.map((it) => (
            <div key={it.id} className="p-3 rounded border border-border/50 bg-background/40 space-y-1.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold">{it.title}</span>
                <Badge variant={it.priority === 'urgent' ? 'error' : 'warning'}>{it.priority}</Badge>
              </div>
              <p className="text-foreground-muted">{it.reason}</p>
              <div className="flex justify-end">
                <Button size="sm" variant="outline" onClick={() => onResolveAttention(it.id)}>
                  <CheckCircle2 className="h-3 w-3 mr-1" />
                  Mark Resolved
                </Button>
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>

    <Card className="bg-surface-secondary/40 border-border/60">
      <CardHeader>
        <CardTitle className="text-sm flex items-center gap-2">
          <Calendar className="h-4 w-4 text-accent-cyan" />
          Follow-Up Review Queue ({followUps.length})
        </CardTitle>
        <CardDescription>
          Strict safety rules block follow-ups for Rejected, Withdrawn, Accepted/Hired, and Do-Not-Contact records. Automated outbound sending is disabled in Stage 35.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2.5">
        {followUps.length === 0 ? (
          <p className="text-xs text-foreground-muted">No queued follow-up drafts.</p>
        ) : (
          followUps.map((fu) => (
            <div key={fu.id} className="p-3 rounded border border-border/50 bg-background/40 space-y-2 text-xs">
              <div className="flex items-center justify-between gap-2">
                <Badge variant="cyan">{fu.eligibility_state}</Badge>
                <Badge variant="outline">{fu.queue_status}</Badge>
              </div>
              <p className="text-foreground-muted">{fu.reason}</p>
              {fu.suggested_message_draft && (
                <pre className="whitespace-pre-wrap text-[11px] bg-surface p-2 rounded border border-border/40">
                  {fu.suggested_message_draft}
                </pre>
              )}
              <div className="flex flex-wrap gap-1.5">
                <Button size="sm" variant="outline" onClick={() => onFollowUpAction(fu.id, 'snooze')}>
                  Snooze 5d
                </Button>
                <Button size="sm" variant="primary" onClick={() => onFollowUpAction(fu.id, 'complete')}>
                  Mark Sent Manually
                </Button>
                <Button size="sm" variant="ghost" onClick={() => onFollowUpAction(fu.id, 'cancel')}>
                  Cancel
                </Button>
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  </div>
);

export const DuplicatesAndImportsPanel: React.FC<{
  duplicates: TrackingDuplicateItem[];
  onScanDuplicates: () => void;
  onResolveDuplicate: (relId: string, action: string) => void;
  onPreviewImport: (format: 'csv' | 'json', content: string) => Promise<Record<string, unknown>>;
  onConfirmImport: (batchId: string) => void;
}> = ({ duplicates, onScanDuplicates, onResolveDuplicate, onPreviewImport, onConfirmImport }) => {
  const [importFormat, setImportFormat] = useState<'csv' | 'json'>('csv');
  const [importText, setImportText] = useState(
    'employer_name,job_title,status,submitted_at\nExample Corp,Backend Engineer,Submitted,2026-03-01'
  );
  const [previewBatch, setPreviewBatch] = useState<Record<string, unknown> | null>(null);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <Card className="bg-surface-secondary/40 border-border/60">
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-sm flex items-center gap-2">
              <GitMerge className="h-4 w-4 text-accent-cyan" />
              Duplicate Application Clusters ({duplicates.length})
            </CardTitle>
            <CardDescription>Superseding excludes duplicates from analytics while preserving Stage 34 receipts.</CardDescription>
          </div>
          <Button size="sm" variant="outline" onClick={onScanDuplicates}>
            Scan Now
          </Button>
        </CardHeader>
        <CardContent className="space-y-2.5">
          {duplicates.length === 0 ? (
            <p className="text-xs text-foreground-muted">No duplicate application records detected.</p>
          ) : (
            duplicates.map((d) => (
              <div key={d.id} className="p-3 rounded border border-border/50 bg-background/40 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <Badge variant="outline">{d.relationship_type}</Badge>
                  <Badge variant={d.resolution_state === 'pending_review' ? 'warning' : 'success'}>
                    {d.resolution_state}
                  </Badge>
                </div>
                <p className="text-foreground-muted">{d.detection_reason}</p>
                {d.resolution_state === 'pending_review' && (
                  <div className="flex gap-2">
                    <Button size="sm" variant="primary" onClick={() => onResolveDuplicate(d.id, 'supersede')}>
                      Supersede Duplicate
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => onResolveDuplicate(d.id, 'keep_separate')}>
                      Keep Separate
                    </Button>
                  </div>
                )}
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Card className="bg-surface-secondary/40 border-border/60">
        <CardHeader>
          <CardTitle className="text-sm flex items-center gap-2">
            <Upload className="h-4 w-4 text-accent-primary" />
            Import External Applications (CSV / JSON)
          </CardTitle>
          <CardDescription>Imported logs require preview validation and keep UserReported provenance.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-xs">
          <div className="flex gap-2">
            <select
              value={importFormat}
              onChange={(e) => setImportFormat(e.target.value as 'csv' | 'json')}
              className="rounded border border-border bg-surface px-2 py-1"
            >
              <option value="csv">CSV</option>
              <option value="json">JSON</option>
            </select>
            <Button
              size="sm"
              variant="outline"
              onClick={async () => {
                const res = await onPreviewImport(importFormat, importText);
                setPreviewBatch(res);
              }}
            >
              Preview Import
            </Button>
            {Boolean(previewBatch?.batch_id) && previewBatch && (
              <Button
                size="sm"
                variant="primary"
                onClick={() => {
                  onConfirmImport(String(previewBatch.batch_id));
                  setPreviewBatch(null);
                }}
              >
                Confirm Import ({String(previewBatch.valid_rows)} valid)
              </Button>
            )}
          </div>
          <textarea
            rows={5}
            value={importText}
            onChange={(e) => setImportText(e.target.value)}
            className="w-full rounded border border-border bg-surface p-2 font-mono text-[11px]"
          />
          {previewBatch && (
            <div className="p-2 rounded border border-border/50 bg-background/40">
              Preview: {String(previewBatch.valid_rows)} valid · {String(previewBatch.duplicate_rows)} duplicates ·{' '}
              {String(previewBatch.invalid_rows)} invalid
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
