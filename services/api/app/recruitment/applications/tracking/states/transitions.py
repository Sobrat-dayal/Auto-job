"""Multi-dimensional state projection & conflict detection for Stage 35 event replay."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Optional

from app.recruitment.applications.tracking.contracts import (
    ApplicationOutcome,
    EmployerRecruitmentStage,
    JobPostingStatus,
    OperationalState,
    StatusProvenance,
)


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)

TERMINAL_OUTCOMES = {
    ApplicationOutcome.REJECTED.value,
    ApplicationOutcome.WITHDRAWN_BY_APPLICANT.value,
    ApplicationOutcome.HIRED_CONFIRMED.value,
    ApplicationOutcome.OFFER_DECLINED.value,
    ApplicationOutcome.EXPIRED_NO_OUTCOME.value,
    ApplicationOutcome.DUPLICATE_SUPERSEDED.value,
}

PROVENANCE_RANK: dict[str, int] = {
    StatusProvenance.USER_CONFIRMED.value: 5,
    StatusProvenance.CORRECTION_APPLIED.value: 5,
    StatusProvenance.EXTERNALLY_VERIFIED.value: 4,
    StatusProvenance.SOURCE_BACKED.value: 3,
    StatusProvenance.USER_REPORTED.value: 2,
    StatusProvenance.CONFLICTED.value: 1,
    StatusProvenance.UNKNOWN.value: 0,
}


@dataclass
class ProjectionState:
    operational_state: str = OperationalState.SUBMITTED_CONFIRMED.value
    employer_stage: str = EmployerRecruitmentStage.NOT_YET_KNOWN.value
    application_outcome: str = ApplicationOutcome.UNDECIDED.value
    job_posting_status: str = JobPostingStatus.ACTIVE.value
    provenance_status: str = StatusProvenance.UNKNOWN.value
    evidence_quality: str = "medium"
    has_status_conflict: bool = False
    conflicts: list[dict[str, Any]] = field(default_factory=list)
    stage_transitions: list[dict[str, Any]] = field(default_factory=list)
    events_applied_count: int = 0
    out_of_order_events_count: int = 0
    last_event_id: Optional[str] = None
    last_event_timestamp: Optional[datetime] = None
    latest_employer_update_at: Optional[datetime] = None
    outcome_decided_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    stage_provenance_map: dict[str, tuple[str, str]] = field(default_factory=dict)


def reduce_events_to_projection(
    events: list[Any],
    invalidated_event_ids: set[str] | None = None,
    corrections_by_target: dict[str, list[Any]] | None = None,
    initial_operational_state: str = OperationalState.SUBMITTED_CONFIRMED.value,
    initial_employer_stage: str = EmployerRecruitmentStage.NOT_YET_KNOWN.value,
    initial_outcome: str = ApplicationOutcome.UNDECIDED.value,
) -> ProjectionState:
    """
    Rebuilds complete multi-dimensional state deterministically by sorting immutable events
    chronologically by `(event_timestamp, ingested_at, sequence_number)`.
    Handles out-of-order arrival, conflict preservation, and job-closure isolation.
    """
    state = ProjectionState(
        operational_state=initial_operational_state,
        employer_stage=initial_employer_stage,
        application_outcome=initial_outcome,
    )
    invalidated = invalidated_event_ids or set()
    corr_map = corrections_by_target or {}

    if not events:
        return state

    # Track out-of-order arrivals relative to sequence order
    last_seq_ts: Optional[datetime] = None
    for ev in sorted(events, key=lambda x: x.sequence_number):
        ev_ts = _as_utc(ev.event_timestamp)
        if last_seq_ts and ev_ts and ev_ts < last_seq_ts:
            state.out_of_order_events_count += 1
        last_seq_ts = ev_ts

    ordered = sorted(
        events,
        key=lambda e: (_as_utc(e.event_timestamp) or datetime.min.replace(tzinfo=UTC), _as_utc(e.ingested_at) or datetime.min.replace(tzinfo=UTC), e.sequence_number),
    )

    last_stage_source: Optional[str] = None
    last_stage_prov: Optional[str] = None
    active_resolved = False

    for ev in ordered:
        if ev.id in invalidated:
            continue

        target_corrs = corr_map.get(ev.id, [])
        op_after = ev.operational_state_after
        stg_after = ev.employer_stage_after
        out_after = ev.outcome_after
        job_after = ev.job_posting_status_after
        prov = ev.provenance
        resolve_flag = False

        for c in target_corrs:
            vals = c.corrected_values_json or {}
            if vals.get("operational_state"):
                op_after = vals["operational_state"]
            if vals.get("employer_stage"):
                stg_after = vals["employer_stage"]
            if vals.get("application_outcome"):
                out_after = vals["application_outcome"]
            if c.correction_type == "resolve_conflict":
                resolve_flag = True
            prov = StatusProvenance.CORRECTION_APPLIED.value

        if ev.event_type in {"recruitment.tracking.conflict_resolved", "conflict_resolved"}:
            resolve_flag = True

        # Check conflict across different sources with incompatible outcomes or regressive external vs manual conflict
        is_conflict = False
        if (
            stg_after
            and stg_after != state.employer_stage
            and state.employer_stage not in {EmployerRecruitmentStage.NOT_YET_KNOWN.value, stg_after}
            and last_stage_source
            and ev.source_kind != last_stage_source
            and not resolve_flag
            and not active_resolved
        ):
            # Conflicting terminal vs non-terminal signal across independent sources
            existing_terminal = state.application_outcome in TERMINAL_OUTCOMES
            new_terminal = out_after in TERMINAL_OUTCOMES if out_after else False
            if existing_terminal and not new_terminal:
                is_conflict = True
                state.has_status_conflict = True
                state.conflicts.append(
                    {
                        "event_id": ev.id,
                        "dimension": "employer_stage",
                        "existing_value": state.employer_stage,
                        "existing_source": last_stage_source,
                        "existing_provenance": last_stage_prov,
                        "incoming_value": stg_after,
                        "incoming_source": ev.source_kind,
                        "incoming_provenance": prov,
                        "effective_at": ev.event_timestamp.isoformat(),
                    }
                )
            elif (
                stg_after == EmployerRecruitmentStage.CLOSED_REJECTED.value
                and state.employer_stage
                in {
                    EmployerRecruitmentStage.INTERVIEW_INVITED.value,
                    EmployerRecruitmentStage.INTERVIEW_IN_PROGRESS.value,
                    EmployerRecruitmentStage.FINAL_ROUND.value,
                    EmployerRecruitmentStage.OFFER_EXTENDED.value,
                }
                and last_stage_source in {"user_manual", "user_import"}
                and ev.source_kind == "ats_portal"
            ):
                # Preserve conflict explicitly while surfacing externally verified signal
                is_conflict = True
                state.has_status_conflict = True
                state.conflicts.append(
                    {
                        "event_id": ev.id,
                        "dimension": "employer_stage",
                        "existing_value": state.employer_stage,
                        "existing_source": last_stage_source,
                        "existing_provenance": last_stage_prov,
                        "incoming_value": stg_after,
                        "incoming_source": ev.source_kind,
                        "incoming_provenance": prov,
                        "effective_at": ev.event_timestamp.isoformat(),
                    }
                )

        if resolve_flag:
            state.has_status_conflict = False
            state.conflicts = []
            active_resolved = True

        # Apply Operational State independently (never erase submitted_confirmed on job closure)
        if op_after and op_after != state.operational_state:
            state.stage_transitions.append(
                {
                    "dimension": "operational_state",
                    "from_value": state.operational_state,
                    "to_value": op_after,
                    "provenance": prov,
                    "source_event_id": ev.id,
                    "is_conflict_flagged": is_conflict,
                    "effective_at": ev.event_timestamp,
                }
            )
            state.operational_state = op_after

        if state.operational_state == OperationalState.SUBMITTED_CONFIRMED.value and not state.submitted_at:
            payload = ev.payload_json or {}
            sub_ts = payload.get("actual_submission_timestamp")
            if isinstance(sub_ts, str):
                try:
                    state.submitted_at = datetime.fromisoformat(sub_ts)
                except ValueError:
                    state.submitted_at = ev.event_timestamp
            else:
                state.submitted_at = ev.event_timestamp

        # Apply Employer Recruitment Stage unless blocked by higher-rank conflict resolution
        if stg_after and stg_after != state.employer_stage:
            state.stage_transitions.append(
                {
                    "dimension": "employer_stage",
                    "from_value": state.employer_stage,
                    "to_value": stg_after,
                    "provenance": prov,
                    "source_event_id": ev.id,
                    "is_conflict_flagged": is_conflict,
                    "effective_at": ev.event_timestamp,
                }
            )
            state.employer_stage = stg_after
            last_stage_source = ev.source_kind
            last_stage_prov = prov
            if ev.source_kind in {"ats_portal", "stage36_future_email_contract", "user_manual"}:
                state.latest_employer_update_at = ev.event_timestamp
            if stg_after != EmployerRecruitmentStage.CLOSED_REJECTED.value:
                active_resolved = False

        # Apply Application Outcome (Strictly never inferred from job_posting_status == closed!)
        if out_after and out_after != state.application_outcome:
            state.stage_transitions.append(
                {
                    "dimension": "application_outcome",
                    "from_value": state.application_outcome,
                    "to_value": out_after,
                    "provenance": prov,
                    "source_event_id": ev.id,
                    "is_conflict_flagged": is_conflict,
                    "effective_at": ev.event_timestamp,
                }
            )
            state.application_outcome = out_after
            if out_after in TERMINAL_OUTCOMES or out_after == ApplicationOutcome.OFFER_ACCEPTED.value:
                state.outcome_decided_at = ev.event_timestamp

        # Apply Job Posting Status independently!
        if job_after and job_after != state.job_posting_status:
            state.stage_transitions.append(
                {
                    "dimension": "job_posting_status",
                    "from_value": state.job_posting_status,
                    "to_value": job_after,
                    "provenance": prov,
                    "source_event_id": ev.id,
                    "is_conflict_flagged": False,
                    "effective_at": ev.event_timestamp,
                }
            )
            state.job_posting_status = job_after

        # Provenance tracking
        if state.has_status_conflict:
            state.provenance_status = StatusProvenance.CONFLICTED.value
        elif PROVENANCE_RANK.get(prov, 0) >= PROVENANCE_RANK.get(state.provenance_status, 0) or resolve_flag:
            state.provenance_status = prov
            state.evidence_quality = ev.evidence_quality

        state.events_applied_count += 1
        state.last_event_id = ev.id
        state.last_event_timestamp = ev.event_timestamp

    return state
