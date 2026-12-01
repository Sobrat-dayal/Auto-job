"""Exact logical-grain recruitment analytics engine with strict provenance and denominator honesty."""

from __future__ import annotations

import csv
import io
import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationCompletionSessionModel,
    ApplicationIntentModel,
    ApplicationSubmissionAttemptModel,
    ApplicationWorkflowPlanModel,
    RecruitmentApplicationTrackingRecordModel,
    TrackingAssessmentModel,
    TrackingAttentionItemModel,
    TrackingEmployerResponseModel,
    TrackingFollowUpQueueModel,
    TrackingInterviewRoundModel,
    TrackingOfferModel,
    TrackingSettingsModel,
    TrackingSubmissionLinkModel,
)
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import (
    ApplicationOutcome,
    EmployerRecruitmentStage,
    MetricRateSchema,
    OperationalState,
    TrackingAnalyticsOverviewSchema,
)
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.states.transitions import TERMINAL_OUTCOMES

INTERVIEW_STAGES = {
    EmployerRecruitmentStage.INTERVIEW_INVITED.value,
    EmployerRecruitmentStage.INTERVIEW_IN_PROGRESS.value,
    EmployerRecruitmentStage.INTERVIEW_COMPLETED.value,
    EmployerRecruitmentStage.FINAL_ROUND.value,
    EmployerRecruitmentStage.OFFER_EXTENDED.value,
}

RESPONSE_STAGES = INTERVIEW_STAGES | {
    EmployerRecruitmentStage.UNDER_REVIEW.value,
    EmployerRecruitmentStage.SCREENING_SCHEDULED.value,
    EmployerRecruitmentStage.ASSESSMENT_INVITED.value,
    EmployerRecruitmentStage.ASSESSMENT_COMPLETED.value,
    EmployerRecruitmentStage.CLOSED_REJECTED.value,
}


def compute_metric_rate(
    numerator: int,
    denominator: int,
    *,
    formula_description: str,
    small_sample_threshold: int = 5,
) -> MetricRateSchema:
    if denominator <= 0:
        return MetricRateSchema(
            numerator=numerator,
            denominator=0,
            rate_percent=None,
            display_value="Not Available",
            formula_description=formula_description,
            is_small_sample=False,
            small_sample_threshold=small_sample_threshold,
            caveat="Denominator is zero; no percentage calculated.",
        )
    rate = round((numerator / denominator) * 100.0, 2)
    small = denominator < small_sample_threshold
    return MetricRateSchema(
        numerator=numerator,
        denominator=denominator,
        rate_percent=rate,
        display_value=f"{rate:.1f}%",
        formula_description=formula_description,
        is_small_sample=small,
        small_sample_threshold=small_sample_threshold,
        caveat=(
            f"Small sample size (n={denominator} < {small_sample_threshold}); interpret cautiously."
            if small
            else None
        ),
    )


class TrackingAnalyticsEngine:
    """Computes truthful recruitment KPIs, conversion funnels, cohorts, and productivity strictly from DB records."""

    async def _load_active_logical_records(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> tuple[list[RecruitmentApplicationTrackingRecordModel], int]:
        stmt = select(RecruitmentApplicationTrackingRecordModel)
        if applicant_profile_id:
            stmt = stmt.where(
                RecruitmentApplicationTrackingRecordModel.applicant_profile_id == applicant_profile_id
            )
        all_rows = list((await session.execute(stmt)).scalars().all())
        logical = [r for r in all_rows if not r.is_duplicate_superseded]
        superseded_count = sum(1 for r in all_rows if r.is_duplicate_superseded)
        return logical, superseded_count

    async def _load_small_sample_threshold(self, session: AsyncSession) -> int:
        settings = await session.get(TrackingSettingsModel, "default")
        return settings.small_sample_threshold if settings else 5

    async def get_overview(
        self,
        session: AsyncSession,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> TrackingAnalyticsOverviewSchema:
        threshold = await self._load_small_sample_threshold(session)
        records, superseded_count = await self._load_active_logical_records(
            session, applicant_profile_id=applicant_profile_id
        )
        rec_ids = {r.id for r in records}

        att_links_count = (
            await session.execute(
                select(func.count(TrackingSubmissionLinkModel.id)).where(
                    TrackingSubmissionLinkModel.attempt_id.is_not(None)
                )
            )
        ).scalar_one_or_none() or 0

        resp_rec_ids = set(
            r.tracking_record_id
            for r in (await session.execute(select(TrackingEmployerResponseModel))).scalars().all()
            if r.tracking_record_id in rec_ids
        )
        assess_rec_ids = set(
            a.tracking_record_id
            for a in (await session.execute(select(TrackingAssessmentModel))).scalars().all()
            if a.tracking_record_id in rec_ids
        )
        iv_rec_ids = set(
            iv.tracking_record_id
            for iv in (await session.execute(select(TrackingInterviewRoundModel))).scalars().all()
            if iv.tracking_record_id in rec_ids
        )
        offer_rows = [
            o
            for o in (await session.execute(select(TrackingOfferModel))).scalars().all()
            if o.tracking_record_id in rec_ids
        ]
        offer_rec_ids = {o.tracking_record_id for o in offer_rows}

        open_att_count = sum(
            1
            for it in (
                await session.execute(
                    select(TrackingAttentionItemModel).where(TrackingAttentionItemModel.status == "open")
                )
            )
            .scalars()
            .all()
            if it.tracking_record_id in rec_ids
        )
        pending_fu_count = sum(
            1
            for fu in (
                await session.execute(
                    select(TrackingFollowUpQueueModel).where(
                        TrackingFollowUpQueueModel.queue_status.in_(["queued", "snoozed"])
                    )
                )
            )
            .scalars()
            .all()
            if fu.tracking_record_id in rec_ids
        )

        confirmed = [
            r for r in records if r.operational_state == OperationalState.SUBMITTED_CONFIRMED.value
        ]
        ext_verified = [
            r
            for r in confirmed
            if r.provenance_status in {"externally_verified", "source_backed", "correction_applied"}
        ]
        user_rep = [
            r for r in confirmed if r.provenance_status in {"user_reported", "user_confirmed"}
        ]
        unknown_cnt = sum(
            1
            for r in records
            if r.operational_state
            in {
                OperationalState.SUBMISSION_OUTCOME_UNKNOWN.value,
                OperationalState.REQUIRES_MANUAL_RECONCILIATION.value,
            }
        )
        failed_cnt = sum(
            1 for r in records if r.operational_state == OperationalState.SUBMISSION_FAILED.value
        )

        # Response / Interview / Offer numerators computed strictly over confirmed logical applications!
        responded = [
            r
            for r in confirmed
            if r.id in resp_rec_ids or r.employer_stage in RESPONSE_STAGES
        ]
        interviewed = [
            r
            for r in confirmed
            if r.id in iv_rec_ids or r.employer_stage in INTERVIEW_STAGES
        ]
        offered = [
            r
            for r in confirmed
            if r.id in offer_rec_ids
            or r.employer_stage == EmployerRecruitmentStage.OFFER_EXTENDED.value
            or r.application_outcome
            in {
                ApplicationOutcome.OFFER_RECEIVED.value,
                ApplicationOutcome.OFFER_ACCEPTED.value,
                ApplicationOutcome.OFFER_DECLINED.value,
                ApplicationOutcome.HIRED_CONFIRMED.value,
            }
        ]
        verified_responded = [
            r
            for r in ext_verified
            if r.id in resp_rec_ids or r.employer_stage in RESPONSE_STAGES
        ]

        offers_accepted = sum(
            1
            for r in records
            if r.application_outcome
            in {ApplicationOutcome.OFFER_ACCEPTED.value, ApplicationOutcome.HIRED_CONFIRMED.value}
        )
        hired_confirmed = sum(
            1 for r in records if r.application_outcome == ApplicationOutcome.HIRED_CONFIRMED.value
        )
        rejected = sum(
            1 for r in records if r.application_outcome == ApplicationOutcome.REJECTED.value
        )
        withdrawn = sum(
            1
            for r in records
            if r.application_outcome == ApplicationOutcome.WITHDRAWN_BY_APPLICANT.value
        )
        active_pipeline = sum(
            1
            for r in records
            if r.application_outcome not in TERMINAL_OUTCOMES and not r.is_archived
        )
        conflicts_count = sum(1 for r in records if r.has_status_conflict)

        now = datetime.now(UTC)
        right_censored = sum(
            1
            for r in confirmed
            if r.submitted_at
            and (now - (r.submitted_at if r.submitted_at.tzinfo else r.submitted_at.replace(tzinfo=UTC)))
            < timedelta(days=7)
            and r.application_outcome == ApplicationOutcome.UNDECIDED.value
            and r.employer_stage
            in {
                EmployerRecruitmentStage.NOT_YET_KNOWN.value,
                EmployerRecruitmentStage.APPLICATION_RECEIVED.value,
            }
        )

        return TrackingAnalyticsOverviewSchema(
            logical_applications_total=len(records),
            superseded_duplicates_excluded=superseded_count,
            technical_attempts_total=int(att_links_count),
            submitted_confirmed_count=len(confirmed),
            externally_verified_submitted_count=len(ext_verified),
            user_reported_submitted_count=len(user_rep),
            submission_outcome_unknown_count=unknown_cnt,
            definitively_failed_count=failed_cnt,
            employer_responses_count=len(responded),
            assessments_count=len(assess_rec_ids),
            interviews_count=len(interviewed),
            offers_count=len(offered),
            offers_accepted_count=offers_accepted,
            hired_confirmed_count=hired_confirmed,
            rejected_count=rejected,
            withdrawn_count=withdrawn,
            active_pipeline_count=active_pipeline,
            open_attention_count=open_att_count,
            pending_follow_ups_count=pending_fu_count,
            status_conflicts_count=conflicts_count,
            response_rate=compute_metric_rate(
                len(responded),
                len(confirmed),
                formula_description="responded_logical_apps / confirmed_submitted_logical_apps",
                small_sample_threshold=threshold,
            ),
            interview_rate=compute_metric_rate(
                len(interviewed),
                len(confirmed),
                formula_description="interviewed_logical_apps / confirmed_submitted_logical_apps",
                small_sample_threshold=threshold,
            ),
            offer_rate=compute_metric_rate(
                len(offered),
                len(confirmed),
                formula_description="offered_logical_apps / confirmed_submitted_logical_apps",
                small_sample_threshold=threshold,
            ),
            acceptance_rate=compute_metric_rate(
                offers_accepted,
                len(offered),
                formula_description="offers_accepted_or_hired / total_offers_received",
                small_sample_threshold=threshold,
            ),
            verified_only_response_rate=compute_metric_rate(
                len(verified_responded),
                len(ext_verified),
                formula_description="verified_responded / externally_verified_or_source_backed_submissions",
                small_sample_threshold=threshold,
            ),
            right_censored_recent_count=right_censored,
        )

    async def get_funnel(
        self, session: AsyncSession, *, applicant_profile_id: Optional[str] = None
    ) -> dict[str, Any]:
        ov = await self.get_overview(session, applicant_profile_id=applicant_profile_id)
        records, _ = await self._load_active_logical_records(
            session, applicant_profile_id=applicant_profile_id
        )
        stage_counts: dict[str, int] = defaultdict(int)
        outcome_counts: dict[str, int] = defaultdict(int)
        op_counts: dict[str, int] = defaultdict(int)
        for r in records:
            stage_counts[r.employer_stage] += 1
            outcome_counts[r.application_outcome] += 1
            op_counts[r.operational_state] += 1

        return {
            "overview": ov.model_dump(mode="json"),
            "stages": dict(stage_counts),
            "outcomes": dict(outcome_counts),
            "operational_states": dict(op_counts),
            "funnel_steps": [
                {"step": "Logical Applications", "count": ov.logical_applications_total},
                {"step": "Confirmed Submitted", "count": ov.submitted_confirmed_count},
                {"step": "Employer Response", "count": ov.employer_responses_count},
                {"step": "Interview Stage", "count": ov.interviews_count},
                {"step": "Offer Extended", "count": ov.offers_count},
                {"step": "Offer Accepted / Hired", "count": ov.offers_accepted_count},
            ],
        }

    async def _group_breakdown(
        self,
        session: AsyncSession,
        records: list[RecruitmentApplicationTrackingRecordModel],
        key_fn: Any,
        label_name: str,
        threshold: int,
    ) -> list[dict[str, Any]]:
        groups: dict[str, list[RecruitmentApplicationTrackingRecordModel]] = defaultdict(list)
        for r in records:
            groups[key_fn(r)].append(r)

        out: list[dict[str, Any]] = []
        for grp_key, grp_records in sorted(groups.items(), key=lambda kv: len(kv[1]), reverse=True):
            confirmed = [x for x in grp_records if x.operational_state == OperationalState.SUBMITTED_CONFIRMED.value]
            resp = [x for x in confirmed if x.employer_stage in RESPONSE_STAGES]
            iv = [x for x in confirmed if x.employer_stage in INTERVIEW_STAGES]
            off = [
                x
                for x in confirmed
                if x.employer_stage == EmployerRecruitmentStage.OFFER_EXTENDED.value
                or x.application_outcome
                in {
                    ApplicationOutcome.OFFER_RECEIVED.value,
                    ApplicationOutcome.OFFER_ACCEPTED.value,
                    ApplicationOutcome.HIRED_CONFIRMED.value,
                }
            ]
            out.append(
                {
                    label_name: grp_key,
                    "logical_count": len(grp_records),
                    "confirmed_submitted": len(confirmed),
                    "responses": len(resp),
                    "interviews": len(iv),
                    "offers": len(off),
                    "response_rate": compute_metric_rate(
                        len(resp),
                        len(confirmed),
                        formula_description=f"{label_name} response rate",
                        small_sample_threshold=threshold,
                    ).model_dump(mode="json"),
                    "interview_rate": compute_metric_rate(
                        len(iv),
                        len(confirmed),
                        formula_description=f"{label_name} interview rate",
                        small_sample_threshold=threshold,
                    ).model_dump(mode="json"),
                }
            )
        return out

    async def get_cohorts(
        self, session: AsyncSession, *, applicant_profile_id: Optional[str] = None
    ) -> list[dict[str, Any]]:
        threshold = await self._load_small_sample_threshold(session)
        records, _ = await self._load_active_logical_records(
            session, applicant_profile_id=applicant_profile_id
        )
        now = datetime.now(UTC)
        cohorts: dict[str, list[RecruitmentApplicationTrackingRecordModel]] = defaultdict(list)
        for r in records:
            dt = r.submitted_at or r.created_at
            cohort_key = dt.strftime("%Y-%m")
            cohorts[cohort_key].append(r)

        result: list[dict[str, Any]] = []
        for ck, items in sorted(cohorts.items(), reverse=True):
            confirmed = [x for x in items if x.operational_state == OperationalState.SUBMITTED_CONFIRMED.value]
            resp = [x for x in confirmed if x.employer_stage in RESPONSE_STAGES]
            undecided_recent = sum(
                1
                for x in confirmed
                if x.application_outcome == ApplicationOutcome.UNDECIDED.value
                and x.submitted_at
                and (now - (x.submitted_at if x.submitted_at.tzinfo else x.submitted_at.replace(tzinfo=UTC)))
                < timedelta(days=14)
            )
            result.append(
                {
                    "cohort_month": ck,
                    "logical_count": len(items),
                    "confirmed_submitted": len(confirmed),
                    "responses": len(resp),
                    "right_censored_undecided_count": undecided_recent,
                    "is_immature_cohort": undecided_recent > 0,
                    "response_rate": compute_metric_rate(
                        len(resp),
                        len(confirmed),
                        formula_description="cohort response rate",
                        small_sample_threshold=threshold,
                    ).model_dump(mode="json"),
                }
            )
        return result

    async def get_dimension_metrics(
        self,
        session: AsyncSession,
        dimension: str,
        *,
        applicant_profile_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        threshold = await self._load_small_sample_threshold(session)
        records, _ = await self._load_active_logical_records(
            session, applicant_profile_id=applicant_profile_id
        )
        if dimension == "employers":
            return await self._group_breakdown(session, records, lambda r: r.employer_name, "employer_name", threshold)
        if dimension == "roles":
            return await self._group_breakdown(
                session, records, lambda r: r.role_family or r.job_title, "role_group", threshold
            )
        if dimension == "sources":
            return await self._group_breakdown(
                session, records, lambda r: r.source_platform or r.portal_id or "unknown", "source_platform", threshold
            )
        if dimension == "strategies":
            return await self._group_breakdown(
                session, records, lambda r: r.career_strategy_id or "default_unassigned", "career_strategy_id", threshold
            )
        return []

    async def get_agent_productivity(
        self, session: AsyncSession, *, applicant_profile_id: Optional[str] = None
    ) -> dict[str, Any]:
        plans_cnt = (await session.execute(select(func.count(ApplicationWorkflowPlanModel.id)))).scalar_one_or_none() or 0
        comp_cnt = (await session.execute(select(func.count(ApplicationCompletionSessionModel.id)))).scalar_one_or_none() or 0
        sub_att_cnt = (await session.execute(select(func.count(ApplicationSubmissionAttemptModel.id)))).scalar_one_or_none() or 0
        intents_cnt = (await session.execute(select(func.count(ApplicationIntentModel.id)))).scalar_one_or_none() or 0
        ov = await self.get_overview(session, applicant_profile_id=applicant_profile_id)
        return {
            "application_intents_total": intents_cnt,
            "workflow_plans_compiled": plans_cnt,
            "form_completion_sessions": comp_cnt,
            "submission_attempts_executed": sub_att_cnt,
            "confirmed_logical_submissions": ov.submitted_confirmed_count,
            "externally_verified_submissions": ov.externally_verified_submitted_count,
            "user_reported_submissions": ov.user_reported_submitted_count,
            "uncertain_submissions_pending": ov.submission_outcome_unknown_count,
        }

    async def get_aging_metrics(
        self, session: AsyncSession, *, applicant_profile_id: Optional[str] = None
    ) -> dict[str, Any]:
        records, _ = await self._load_active_logical_records(
            session, applicant_profile_id=applicant_profile_id
        )
        now = datetime.now(UTC)
        buckets = {"0_6_days": 0, "7_13_days": 0, "14_29_days": 0, "30_plus_days": 0}
        waiting = [
            r
            for r in records
            if r.operational_state == OperationalState.SUBMITTED_CONFIRMED.value
            and r.application_outcome == ApplicationOutcome.UNDECIDED.value
            and not r.is_archived
        ]
        for r in waiting:
            ref_dt = r.submitted_at or r.created_at
            if ref_dt.tzinfo is None:
                ref_dt = ref_dt.replace(tzinfo=UTC)
            days = max(0, (now - ref_dt).days)
            if days < 7:
                buckets["0_6_days"] += 1
            elif days < 14:
                buckets["7_13_days"] += 1
            elif days < 30:
                buckets["14_29_days"] += 1
            else:
                buckets["30_plus_days"] += 1
        return {"waiting_undecided_total": len(waiting), "age_buckets": buckets}

    async def export_report(
        self,
        session: AsyncSession,
        *,
        export_format: str = "json",
        applicant_profile_id: Optional[str] = None,
    ) -> dict[str, Any]:
        ov = await self.get_overview(session, applicant_profile_id=applicant_profile_id)
        funnel = await self.get_funnel(session, applicant_profile_id=applicant_profile_id)
        records, _ = await self._load_active_logical_records(
            session, applicant_profile_id=applicant_profile_id
        )

        fmt = export_format.strip().lower()
        if fmt == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(
                [
                    "id",
                    "employer_name",
                    "job_title",
                    "operational_state",
                    "employer_stage",
                    "application_outcome",
                    "provenance_status",
                    "job_posting_status",
                    "source_platform",
                    "submitted_at",
                ]
            )
            for r in records:
                writer.writerow(
                    [
                        r.id,
                        r.employer_name,
                        r.job_title,
                        r.operational_state,
                        r.employer_stage,
                        r.application_outcome,
                        r.provenance_status,
                        r.job_posting_status,
                        r.source_platform or "",
                        r.submitted_at.isoformat() if r.submitted_at else "",
                    ]
                )
            content = buf.getvalue()
        else:
            content = json.dumps(
                {
                    "generated_at": datetime.now(UTC).isoformat(),
                    "overview": ov.model_dump(mode="json"),
                    "funnel": funnel,
                    "records": [
                        {
                            "id": r.id,
                            "employer_name": r.employer_name,
                            "job_title": r.job_title,
                            "operational_state": r.operational_state,
                            "employer_stage": r.employer_stage,
                            "application_outcome": r.application_outcome,
                            "provenance_status": r.provenance_status,
                            "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
                        }
                        for r in records
                    ],
                },
                indent=2,
            )

        await tracking_event_ledger.publish_bus_event(
            EventType.RECRUITMENT_TRACKING_ANALYTICS_EXPORTED,
            {"format": fmt, "record_count": len(records)},
        )
        return {"format": fmt, "record_count": len(records), "content": content}


tracking_analytics_engine = TrackingAnalyticsEngine()
