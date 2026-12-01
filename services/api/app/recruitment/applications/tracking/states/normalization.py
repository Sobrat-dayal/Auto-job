"""Status normalization helpers mapping external/manual labels without conflation or fabrication."""

from __future__ import annotations

from typing import Optional

from app.recruitment.applications.tracking.contracts import (
    ApplicationOutcome,
    EmployerRecruitmentStage,
    EvidenceQuality,
    JobPostingStatus,
    OperationalState,
    StatusProvenance,
)


def normalize_stage34_outcome(
    submission_outcome: str,
    verification_state: str = "source_backed",
    is_user_reported: bool = False,
) -> tuple[OperationalState, EmployerRecruitmentStage, ApplicationOutcome, StatusProvenance, EvidenceQuality]:
    """Maps a Stage 34 SubmissionOutcomeClassification cleanly without assuming employer review."""
    norm = (submission_outcome or "").strip().lower()
    if norm == "confirmed_submitted":
        prov = (
            StatusProvenance.USER_REPORTED
            if is_user_reported
            else (
                StatusProvenance.EXTERNALLY_VERIFIED
                if verification_state in {"externally_verified", "verified"}
                else StatusProvenance.SOURCE_BACKED
            )
        )
        qual = EvidenceQuality.HIGH if prov == StatusProvenance.EXTERNALLY_VERIFIED else EvidenceQuality.MEDIUM
        return (
            OperationalState.SUBMITTED_CONFIRMED,
            EmployerRecruitmentStage.APPLICATION_RECEIVED,
            ApplicationOutcome.UNDECIDED,
            prov,
            qual,
        )

    if norm in {"outcome_unknown", "requires_reconciliation", "submission_in_progress", "awaiting_outcome"}:
        return (
            OperationalState.SUBMISSION_OUTCOME_UNKNOWN,
            EmployerRecruitmentStage.NOT_YET_KNOWN,
            ApplicationOutcome.UNDECIDED,
            StatusProvenance.UNKNOWN,
            EvidenceQuality.LOW,
        )

    if norm in {
        "definitively_not_submitted",
        "validation_rejected_before_submission",
        "access_rejected",
        "authentication_required",
        "failed_before_submission",
    }:
        return (
            OperationalState.SUBMISSION_FAILED,
            EmployerRecruitmentStage.NOT_YET_KNOWN,
            ApplicationOutcome.UNDECIDED,
            StatusProvenance.SOURCE_BACKED,
            EvidenceQuality.MEDIUM,
        )

    return (
        OperationalState.REQUIRES_MANUAL_RECONCILIATION,
        EmployerRecruitmentStage.NOT_YET_KNOWN,
        ApplicationOutcome.UNDECIDED,
        StatusProvenance.UNKNOWN,
        EvidenceQuality.LOW,
    )


_PORTAL_STAGE_MAP: dict[str, tuple[EmployerRecruitmentStage, Optional[ApplicationOutcome]]] = {
    "submitted": (EmployerRecruitmentStage.APPLICATION_RECEIVED, None),
    "received": (EmployerRecruitmentStage.APPLICATION_RECEIVED, None),
    "application received": (EmployerRecruitmentStage.APPLICATION_RECEIVED, None),
    "applied": (EmployerRecruitmentStage.APPLICATION_RECEIVED, None),
    "new": (EmployerRecruitmentStage.APPLICATION_RECEIVED, None),
    "in review": (EmployerRecruitmentStage.UNDER_REVIEW, None),
    "under review": (EmployerRecruitmentStage.UNDER_REVIEW, None),
    "reviewing": (EmployerRecruitmentStage.UNDER_REVIEW, None),
    "review": (EmployerRecruitmentStage.UNDER_REVIEW, None),
    "shortlisted": (EmployerRecruitmentStage.UNDER_REVIEW, None),
    "phone screen": (EmployerRecruitmentStage.SCREENING_SCHEDULED, None),
    "screening": (EmployerRecruitmentStage.SCREENING_SCHEDULED, None),
    "recruiter screen": (EmployerRecruitmentStage.SCREENING_SCHEDULED, None),
    "assessment": (EmployerRecruitmentStage.ASSESSMENT_INVITED, None),
    "assessment invited": (EmployerRecruitmentStage.ASSESSMENT_INVITED, None),
    "coding challenge": (EmployerRecruitmentStage.ASSESSMENT_INVITED, None),
    "assessment completed": (EmployerRecruitmentStage.ASSESSMENT_COMPLETED, None),
    "interview": (EmployerRecruitmentStage.INTERVIEW_INVITED, None),
    "interview invited": (EmployerRecruitmentStage.INTERVIEW_INVITED, None),
    "interviewing": (EmployerRecruitmentStage.INTERVIEW_IN_PROGRESS, None),
    "interview scheduled": (EmployerRecruitmentStage.INTERVIEW_IN_PROGRESS, None),
    "interview completed": (EmployerRecruitmentStage.INTERVIEW_COMPLETED, None),
    "final round": (EmployerRecruitmentStage.FINAL_ROUND, None),
    "onsite": (EmployerRecruitmentStage.FINAL_ROUND, None),
    "offer": (EmployerRecruitmentStage.OFFER_EXTENDED, ApplicationOutcome.OFFER_RECEIVED),
    "offer extended": (EmployerRecruitmentStage.OFFER_EXTENDED, ApplicationOutcome.OFFER_RECEIVED),
    "offer received": (EmployerRecruitmentStage.OFFER_EXTENDED, ApplicationOutcome.OFFER_RECEIVED),
    "rejected": (EmployerRecruitmentStage.CLOSED_REJECTED, ApplicationOutcome.REJECTED),
    "not selected": (EmployerRecruitmentStage.CLOSED_REJECTED, ApplicationOutcome.REJECTED),
    "declined by employer": (EmployerRecruitmentStage.CLOSED_REJECTED, ApplicationOutcome.REJECTED),
    "unsuccessful": (EmployerRecruitmentStage.CLOSED_REJECTED, ApplicationOutcome.REJECTED),
    "withdrawn": (EmployerRecruitmentStage.CLOSED_WITHDRAWN, ApplicationOutcome.WITHDRAWN_BY_APPLICANT),
    "archived": (EmployerRecruitmentStage.CLOSED_EXPIRED, ApplicationOutcome.EXPIRED_NO_OUTCOME),
    "closed": (EmployerRecruitmentStage.CLOSED_EXPIRED, None),
}


def normalize_external_status_label(
    raw_label: Optional[str],
) -> tuple[Optional[EmployerRecruitmentStage], Optional[ApplicationOutcome]]:
    """Maps raw portal/import text into structured stage & optional explicit outcome without guessing rejection."""
    if not raw_label:
        return None, None
    cleaned = " ".join(raw_label.strip().lower().replace("_", " ").replace("-", " ").split())
    if cleaned in _PORTAL_STAGE_MAP:
        return _PORTAL_STAGE_MAP[cleaned]

    # Exact safe substring fallbacks (never turn "job closed" into rejected)
    if "job closed" in cleaned or "position filled" in cleaned or "posting removed" in cleaned:
        return None, None
    if "offer" in cleaned and "declined" in cleaned:
        return EmployerRecruitmentStage.OFFER_EXTENDED, ApplicationOutcome.OFFER_DECLINED
    if "offer" in cleaned and "accepted" in cleaned:
        return EmployerRecruitmentStage.OFFER_EXTENDED, ApplicationOutcome.OFFER_ACCEPTED
    if "offer" in cleaned:
        return EmployerRecruitmentStage.OFFER_EXTENDED, ApplicationOutcome.OFFER_RECEIVED
    if "reject" in cleaned or "not selected" in cleaned or "no longer in consideration" in cleaned:
        return EmployerRecruitmentStage.CLOSED_REJECTED, ApplicationOutcome.REJECTED
    if "withdraw" in cleaned:
        return EmployerRecruitmentStage.CLOSED_WITHDRAWN, ApplicationOutcome.WITHDRAWN_BY_APPLICANT
    if "final round" in cleaned or "onsite" in cleaned:
        return EmployerRecruitmentStage.FINAL_ROUND, None
    if "interview" in cleaned:
        return EmployerRecruitmentStage.INTERVIEW_INVITED, None
    if "assessment" in cleaned or "take home" in cleaned or "coding challenge" in cleaned:
        return EmployerRecruitmentStage.ASSESSMENT_INVITED, None
    if "screen" in cleaned:
        return EmployerRecruitmentStage.SCREENING_SCHEDULED, None
    if "review" in cleaned or "shortlist" in cleaned:
        return EmployerRecruitmentStage.UNDER_REVIEW, None
    if "receiv" in cleaned or "submit" in cleaned or "appli" in cleaned:
        return EmployerRecruitmentStage.APPLICATION_RECEIVED, None
    return None, None


def normalize_job_posting_status(raw_status: Optional[str]) -> JobPostingStatus:
    norm = (raw_status or "").strip().lower()
    if norm in {"active", "open"}:
        return JobPostingStatus.ACTIVE
    if norm in {"closed", "removed", "inactive"}:
        return JobPostingStatus.CLOSED
    if norm == "reopened":
        return JobPostingStatus.REOPENED
    if norm == "expired":
        return JobPostingStatus.EXPIRED
    return JobPostingStatus.UNKNOWN
