import React, { useState } from 'react';
import { BarChart3, Download, Info, Layers, ShieldCheck, Users } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import type { MetricRateData, TrackingAnalyticsOverviewData } from '@autonom/shared-types';

const RateBadgeRow: React.FC<{ label: string; rate?: MetricRateData }> = ({ label, rate }) => {
  if (!rate) return null;
  return (
    <div className="p-3 rounded-lg border border-border/50 bg-background/40 space-y-1.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-foreground">{label}</span>
        <div className="flex items-center gap-1.5">
          {rate.is_small_sample && (
            <Badge variant="warning" className="text-[10px]">
              Small Sample (n={rate.denominator})
            </Badge>
          )}
          <Badge variant={rate.rate_percent === null ? 'neutral' : 'cyan'} className="font-mono text-xs">
            {rate.display_value}
          </Badge>
        </div>
      </div>
      <div className="text-[11px] text-foreground-muted flex items-center justify-between gap-2">
        <span className="flex items-center gap-1">
          <Info className="h-3 w-3 shrink-0" />
          {rate.formula_description}
        </span>
        <span className="font-mono">
          {rate.numerator} / {rate.denominator}
        </span>
      </div>
      {rate.caveat && <p className="text-[10px] text-amber-400/90">{rate.caveat}</p>}
    </div>
  );
};

export const TrackingAnalyticsPanels: React.FC<{
  overview?: TrackingAnalyticsOverviewData;
  funnelData?: Record<string, unknown>;
  cohorts?: Array<Record<string, unknown>>;
  employers?: Array<Record<string, unknown>>;
  roles?: Array<Record<string, unknown>>;
  sources?: Array<Record<string, unknown>>;
  strategies?: Array<Record<string, unknown>>;
  productivity?: Record<string, unknown>;
  aging?: Record<string, unknown>;
  onExport?: (format: 'json' | 'csv') => void;
}> = ({
  overview,
  funnelData,
  cohorts = [],
  employers = [],
  roles = [],
  sources = [],
  strategies = [],
  productivity,
  aging,
  onExport,
}) => {
  const [subView, setSubView] = useState<'funnel' | 'cohorts' | 'dimensions' | 'productivity'>('funnel');
  const funnelSteps = (funnelData?.funnel_steps as Array<{ step: string; count: number }>) || [];
  const ageBuckets = (aging?.age_buckets as Record<string, number>) || {};

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={subView === 'funnel' ? 'primary' : 'outline'}
            onClick={() => setSubView('funnel')}
          >
            <BarChart3 className="h-3.5 w-3.5 mr-1.5" />
            Conversion Funnel & Rates
          </Button>
          <Button
            size="sm"
            variant={subView === 'cohorts' ? 'primary' : 'outline'}
            onClick={() => setSubView('cohorts')}
          >
            <Layers className="h-3.5 w-3.5 mr-1.5" />
            Cohorts & Aging
          </Button>
          <Button
            size="sm"
            variant={subView === 'dimensions' ? 'primary' : 'outline'}
            onClick={() => setSubView('dimensions')}
          >
            <Users className="h-3.5 w-3.5 mr-1.5" />
            Employers, Roles & Sources
          </Button>
          <Button
            size="sm"
            variant={subView === 'productivity' ? 'primary' : 'outline'}
            onClick={() => setSubView('productivity')}
          >
            <ShieldCheck className="h-3.5 w-3.5 mr-1.5" />
            Agent & System Productivity
          </Button>
        </div>

        {onExport && (
          <div className="flex items-center gap-2">
            <Button size="sm" variant="outline" onClick={() => onExport('csv')}>
              <Download className="h-3.5 w-3.5 mr-1.5" />
              Export CSV
            </Button>
            <Button size="sm" variant="outline" onClick={() => onExport('json')}>
              <Download className="h-3.5 w-3.5 mr-1.5" />
              Export JSON
            </Button>
          </div>
        )}
      </div>

      {overview && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <Card className="bg-surface-secondary/40 border-border/60">
            <CardContent className="p-4">
              <div className="text-xs text-foreground-muted">Logical Applications</div>
              <div className="text-2xl font-bold font-mono mt-1">{overview.logical_applications_total}</div>
              <div className="text-[11px] text-foreground-muted mt-1">
                {overview.superseded_duplicates_excluded} superseded excluded · {overview.technical_attempts_total} attempts
              </div>
            </CardContent>
          </Card>
          <Card className="bg-surface-secondary/40 border-border/60">
            <CardContent className="p-4">
              <div className="text-xs text-foreground-muted">Confirmed Submitted</div>
              <div className="text-2xl font-bold font-mono mt-1 text-emerald-400">
                {overview.submitted_confirmed_count}
              </div>
              <div className="text-[11px] text-foreground-muted mt-1">
                Verified: {overview.externally_verified_submitted_count} · User-reported: {overview.user_reported_submitted_count}
              </div>
            </CardContent>
          </Card>
          <Card className="bg-surface-secondary/40 border-border/60">
            <CardContent className="p-4">
              <div className="text-xs text-foreground-muted">Interviews / Offers</div>
              <div className="text-2xl font-bold font-mono mt-1 text-accent-cyan">
                {overview.interviews_count} / {overview.offers_count}
              </div>
              <div className="text-[11px] text-foreground-muted mt-1">
                Accepted: {overview.offers_accepted_count} · Hired Confirmed: {overview.hired_confirmed_count}
              </div>
            </CardContent>
          </Card>
          <Card className="bg-surface-secondary/40 border-border/60">
            <CardContent className="p-4">
              <div className="text-xs text-foreground-muted">Recent Right-Censored</div>
              <div className="text-2xl font-bold font-mono mt-1 text-amber-400">
                {overview.right_censored_recent_count}
              </div>
              <div className="text-[11px] text-foreground-muted mt-1">
                Submitted within 7 days & awaiting response
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {subView === 'funnel' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Card className="bg-surface-secondary/40 border-border/60">
            <CardHeader>
              <CardTitle className="text-sm">Logical Application Funnel</CardTitle>
              <CardDescription>
                Strictly computed at deduplicated logical-application grain (retries & unknown outcomes never inflate conversion rates).
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {funnelSteps.length === 0 ? (
                <p className="text-xs text-foreground-muted">No tracked applications recorded yet.</p>
              ) : (
                funnelSteps.map((s) => {
                  const maxCount = Math.max(1, funnelSteps[0]?.count || 1);
                  const pct = Math.min(100, Math.round((s.count / maxCount) * 100));
                  return (
                    <div key={s.step} className="space-y-1">
                      <div className="flex justify-between text-xs">
                        <span>{s.step}</span>
                        <span className="font-mono font-semibold">{s.count}</span>
                      </div>
                      <div className="h-2 rounded-full bg-surface-elevated overflow-hidden">
                        <div
                          className="h-full bg-accent-cyan/80 rounded-full transition-all"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })
              )}
            </CardContent>
          </Card>

          <Card className="bg-surface-secondary/40 border-border/60">
            <CardHeader>
              <CardTitle className="text-sm">Conversion Rate Formulas & Caveats</CardTitle>
              <CardDescription>
                Zero denominators display &ldquo;Not Available&rdquo; rather than synthetic percentages.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <RateBadgeRow label="Employer Response Rate" rate={overview?.response_rate} />
              <RateBadgeRow label="Verified-Only Response Rate" rate={overview?.verified_only_response_rate} />
              <RateBadgeRow label="Interview Conversion Rate" rate={overview?.interview_rate} />
              <RateBadgeRow label="Offer Rate" rate={overview?.offer_rate} />
              <RateBadgeRow label="Offer Acceptance Rate" rate={overview?.acceptance_rate} />
            </CardContent>
          </Card>
        </div>
      )}

      {subView === 'cohorts' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Card className="bg-surface-secondary/40 border-border/60">
            <CardHeader>
              <CardTitle className="text-sm">Monthly Submission Cohorts</CardTitle>
              <CardDescription>Recent cohorts (&lt;14d) are annotated as immature / right-censored.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {cohorts.length === 0 ? (
                <p className="text-xs text-foreground-muted">No cohort data available yet.</p>
              ) : (
                cohorts.map((c) => (
                  <div
                    key={String(c.cohort_month)}
                    className="flex items-center justify-between p-2.5 rounded border border-border/50 bg-background/40 text-xs"
                  >
                    <div>
                      <span className="font-mono font-semibold">{String(c.cohort_month)}</span>
                      <span className="ml-2 text-foreground-muted">
                        Confirmed: {String(c.confirmed_submitted)} · Responses: {String(c.responses)}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      {Boolean(c.is_immature_cohort) && (
                        <Badge variant="warning" className="text-[10px]">
                          Right-Censored ({String(c.right_censored_undecided_count)})
                        </Badge>
                      )}
                      <Badge variant="outline" className="font-mono">
                        {String((c.response_rate as Record<string, unknown>)?.display_value || 'Not Available')}
                      </Badge>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card className="bg-surface-secondary/40 border-border/60">
            <CardHeader>
              <CardTitle className="text-sm">Waiting Application Aging Buckets</CardTitle>
              <CardDescription>Undecided confirmed applications (silence never triggers automatic rejection).</CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-2 gap-2">
              {[
                ['0–6 days', ageBuckets['0_6_days'] ?? 0],
                ['7–13 days', ageBuckets['7_13_days'] ?? 0],
                ['14–29 days', ageBuckets['14_29_days'] ?? 0],
                ['30+ days', ageBuckets['30_plus_days'] ?? 0],
              ].map(([lbl, cnt]) => (
                <div key={String(lbl)} className="p-3 rounded border border-border/50 bg-background/40">
                  <div className="text-[11px] text-foreground-muted">{lbl}</div>
                  <div className="text-lg font-mono font-bold mt-0.5">{String(cnt)}</div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {subView === 'dimensions' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[
            ['By Employer', employers, 'employer_name'],
            ['By Role / Title', roles, 'role_group'],
            ['By Source / Portal', sources, 'source_platform'],
            ['By Career Strategy', strategies, 'career_strategy_id'],
          ].map(([title, rows, keyName]) => (
            <Card key={String(title)} className="bg-surface-secondary/40 border-border/60">
              <CardHeader>
                <CardTitle className="text-sm">{String(title)}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {(rows as Array<Record<string, unknown>>).length === 0 ? (
                  <p className="text-xs text-foreground-muted">No records in this dimension.</p>
                ) : (
                  (rows as Array<Record<string, unknown>>).map((row) => (
                    <div
                      key={String(row[String(keyName)])}
                      className="flex items-center justify-between p-2 rounded border border-border/40 bg-background/40 text-xs"
                    >
                      <div>
                        <div className="font-medium">{String(row[String(keyName)])}</div>
                        <div className="text-[11px] text-foreground-muted">
                          Confirmed: {String(row.confirmed_submitted)} · Responses: {String(row.responses)} · Interviews:{' '}
                          {String(row.interviews)} · Offers: {String(row.offers)}
                        </div>
                      </div>
                      <Badge variant="outline" className="font-mono">
                        {String((row.response_rate as Record<string, unknown>)?.display_value || 'Not Available')}
                      </Badge>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {subView === 'productivity' && productivity && (
        <Card className="bg-surface-secondary/40 border-border/60">
          <CardHeader>
            <CardTitle className="text-sm">Autonomous Pipeline Execution Productivity (Stages 31–35)</CardTitle>
            <CardDescription>Real SQLite execution counts across preparation, completion, submission, and tracking.</CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {Object.entries(productivity).map(([k, v]) => (
              <div key={k} className="p-3 rounded border border-border/50 bg-background/40">
                <div className="text-[11px] text-foreground-muted capitalize">{k.replace(/_/g, ' ')}</div>
                <div className="text-xl font-mono font-bold mt-1">{String(v)}</div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
};
