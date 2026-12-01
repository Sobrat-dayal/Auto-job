"""Cross-Strategy Duplicate Submission Prevention & Historical Application History Checker (Stage 34)."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Application as LegacyApplicationModel,
)
from app.db.models import (
    ApplicationSubmissionAttemptModel,
    ApplicationSubmissionDuplicateCheckModel,
    ApplicationSubmissionDuplicateRelationshipModel,
    ApplicationSubmissionIntentModel,
    ApplicationSubmissionReceiptModel,
    CanonicalJobRelationshipModel,
    JobDuplicateCandidateModel,
)
from app.recruitment.applications.preparation.intake.duplicate_risk import (
    duplicate_risk_checker,
)
from app.recruitment.applications.submission.contracts import (
    ExternalApplicationHistoryState,
    SubmissionOutcomeClassification,
)

logger = logging.getLogger("autonom.recruitment.applications.submission.duplicates.checker")


class DuplicateProtectionChecker:
    """Evaluates prior tracked/manual submissions, unknown outcomes, and Stage 27 duplicate clusters."""

    async def check_and_record(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        block_possible_duplicates: bool = True,
    ) -> ApplicationSubmissionDuplicateCheckModel:
        """Evaluates canonical job, cross-strategy attempts, unknown outcomes, and Stage 27 possible duplicates."""
        applicant_id = intent.applicant_profile_id
        job_id = intent.canonical_job_id
        dup_key = intent.duplicate_protection_key

        # 1. Check Stage 34 Receipts / Intents across ALL career strategies & watches for same applicant + job + cycle
        prior_receipt = (
            await session.execute(
                select(ApplicationSubmissionReceiptModel).where(
                    ApplicationSubmissionReceiptModel.applicant_profile_id == applicant_id,
                    ApplicationSubmissionReceiptModel.canonical_job_id == job_id,
                )
            )
        ).scalars().first()
        if prior_receipt:
            chk = ApplicationSubmissionDuplicateCheckModel(
                submission_intent_id=intent.id,
                applicant_profile_id=applicant_id,
                canonical_job_id=job_id,
                duplicate_protection_key=dup_key,
                history_classification=ExternalApplicationHistoryState.CONFIRMED_PREVIOUSLY_SUBMITTED.value,
                has_duplicate_blocker=True,
                related_job_ids_json=[job_id],
                related_attempt_ids_json=[prior_receipt.attempt_id],
                reason=(
                    f"Duplicate submission blocked: submission receipt '{prior_receipt.id}' already exists "
                    f"for applicant '{applicant_id}' and job '{job_id}'."
                ),
            )
            session.add(chk)
            await session.flush()
            return chk

        # 2. Check Stage 34 prior attempts across all intents matching duplicate_protection_key or applicant+job
        prior_attempts = (
            await session.execute(
                select(ApplicationSubmissionAttemptModel).where(
                    ApplicationSubmissionAttemptModel.applicant_profile_id == applicant_id,
                    ApplicationSubmissionAttemptModel.canonical_job_id == job_id,
                    ApplicationSubmissionAttemptModel.submission_intent_id != intent.id,
                )
            )
        ).scalars().all()
        blocking_attempts: list[str] = []
        unknown_attempts: list[str] = []
        for att in prior_attempts:
            if att.outcome_classification == SubmissionOutcomeClassification.CONFIRMED_SUBMITTED.value:
                blocking_attempts.append(att.id)
            elif att.outcome_classification in (
                SubmissionOutcomeClassification.OUTCOME_UNKNOWN.value,
                SubmissionOutcomeClassification.REQUIRES_RECONCILIATION.value,
                SubmissionOutcomeClassification.SUBMISSION_IN_PROGRESS.value,
            ) or att.dispatch_state == "dispatched_awaiting_outcome":
                unknown_attempts.append(att.id)

        if blocking_attempts:
            chk = ApplicationSubmissionDuplicateCheckModel(
                submission_intent_id=intent.id,
                applicant_profile_id=applicant_id,
                canonical_job_id=job_id,
                duplicate_protection_key=dup_key,
                history_classification=ExternalApplicationHistoryState.CONFIRMED_PREVIOUSLY_SUBMITTED.value,
                has_duplicate_blocker=True,
                related_job_ids_json=[job_id],
                related_attempt_ids_json=blocking_attempts,
                reason="Confirmed prior Stage 34 submission attempt already exists for this applicant and canonical job.",
            )
            session.add(chk)
            await session.flush()
            return chk

        if unknown_attempts:
            chk = ApplicationSubmissionDuplicateCheckModel(
                submission_intent_id=intent.id,
                applicant_profile_id=applicant_id,
                canonical_job_id=job_id,
                duplicate_protection_key=dup_key,
                history_classification=ExternalApplicationHistoryState.SUBMISSION_OUTCOME_UNKNOWN.value,
                has_duplicate_blocker=True,
                related_job_ids_json=[job_id],
                related_attempt_ids_json=unknown_attempts,
                reason="A previous attempt for this job has an OutcomeUnknown state awaiting reconciliation; duplicate risk blocked.",
            )
            session.add(chk)
            await session.flush()
            return chk

        # 3. Check Stage 31/historical Application table (manual or earlier external history)
        legacy_app = (
            await session.execute(
                select(LegacyApplicationModel).where(
                    LegacyApplicationModel.job_id == job_id,
                    LegacyApplicationModel.profile_id == applicant_id,
                )
            )
        ).scalars().first()
        if legacy_app and str(legacy_app.status).lower() in ("submitted", "interviewing", "offer"):
            chk = ApplicationSubmissionDuplicateCheckModel(
                submission_intent_id=intent.id,
                applicant_profile_id=applicant_id,
                canonical_job_id=job_id,
                duplicate_protection_key=dup_key,
                history_classification=ExternalApplicationHistoryState.POSSIBLE_EXTERNAL_SUBMISSION.value,
                has_duplicate_blocker=True,
                related_job_ids_json=[job_id],
                reason=f"Existing historical application record ({legacy_app.id}, status='{legacy_app.status}') prevents duplicate submission.",
            )
            session.add(chk)
            await session.flush()
            return chk

        # 4. Check Stage 27 PossibleDuplicate & CanonicalJobRelationship links (without merging canonical jobs!)
        s27_risk = await duplicate_risk_checker.check_duplicate_risk(session, applicant_id, job_id)
        related_set: set[str] = set(s27_risk.get("related_job_ids") or [])
        rel_rows = (
            await session.execute(
                select(CanonicalJobRelationshipModel).where(
                    (CanonicalJobRelationshipModel.canonical_job_id == job_id)
                    | (CanonicalJobRelationshipModel.related_job_id == job_id)
                )
            )
        ).scalars().all()
        for rr in rel_rows:
            other = rr.related_job_id if rr.canonical_job_id == job_id else rr.canonical_job_id
            if other and other != job_id:
                related_set.add(other)
        related_jobs = list(related_set)
        if related_jobs:
            # Check if applicant submitted or has unknown submission on any related cluster job
            rel_receipts = (
                await session.execute(
                    select(ApplicationSubmissionReceiptModel).where(
                        ApplicationSubmissionReceiptModel.applicant_profile_id == applicant_id,
                        ApplicationSubmissionReceiptModel.canonical_job_id.in_(related_jobs),
                    )
                )
            ).scalars().all()
            rel_attempts = (
                await session.execute(
                    select(ApplicationSubmissionAttemptModel).where(
                        ApplicationSubmissionAttemptModel.applicant_profile_id == applicant_id,
                        ApplicationSubmissionAttemptModel.canonical_job_id.in_(related_jobs),
                    )
                )
            ).scalars().all()
            cand_rows = (
                await session.execute(
                    select(JobDuplicateCandidateModel).where(
                        (JobDuplicateCandidateModel.left_job_id == job_id)
                        | (JobDuplicateCandidateModel.right_job_id == job_id)
                    )
                )
            ).scalars().all()

            has_rel_sub = bool(rel_receipts) or any(
                a.outcome_classification
                in (
                    SubmissionOutcomeClassification.CONFIRMED_SUBMITTED.value,
                    SubmissionOutcomeClassification.OUTCOME_UNKNOWN.value,
                    SubmissionOutcomeClassification.REQUIRES_RECONCILIATION.value,
                )
                for a in rel_attempts
            )
            blocker = bool(has_rel_sub or (block_possible_duplicates and cand_rows))
            chk = ApplicationSubmissionDuplicateCheckModel(
                submission_intent_id=intent.id,
                applicant_profile_id=applicant_id,
                canonical_job_id=job_id,
                duplicate_protection_key=dup_key,
                history_classification=(
                    ExternalApplicationHistoryState.POSSIBLE_EXTERNAL_SUBMISSION.value
                    if has_rel_sub
                    else ExternalApplicationHistoryState.NO_HISTORY_AVAILABLE.value
                ),
                has_duplicate_blocker=blocker,
                related_job_ids_json=related_jobs,
                related_attempt_ids_json=[a.id for a in rel_attempts],
                reason=(
                    "Canonical job is linked to unresolved Stage 27 PossibleDuplicate vacancy/vacancies with prior activity."
                    if blocker
                    else "Stage 27 linked jobs checked; no prior submissions found."
                ),
            )
            session.add(chk)
            await session.flush()
            for rj in related_jobs:
                session.add(
                    ApplicationSubmissionDuplicateRelationshipModel(
                        duplicate_check_id=chk.id,
                        source_canonical_job_id=job_id,
                        related_canonical_job_id=rj,
                        relationship_kind="stage27_possible_duplicate",
                        confidence=0.85 if has_rel_sub else 0.55,
                    )
                )
            await session.flush()
            return chk

        # 5. Clean state: note "no_history_available" or "confirmed_not_submitted" accurately!
        has_failed_only = any(
            a.outcome_classification == SubmissionOutcomeClassification.DEFINITIVELY_NOT_SUBMITTED.value
            for a in prior_attempts
        )
        history_cls = (
            ExternalApplicationHistoryState.CONFIRMED_NOT_SUBMITTED.value
            if has_failed_only
            else ExternalApplicationHistoryState.NO_HISTORY_AVAILABLE.value
        )
        chk = ApplicationSubmissionDuplicateCheckModel(
            submission_intent_id=intent.id,
            applicant_profile_id=applicant_id,
            canonical_job_id=job_id,
            duplicate_protection_key=dup_key,
            history_classification=history_cls,
            has_duplicate_blocker=False,
            related_job_ids_json=[],
            related_attempt_ids_json=[a.id for a in prior_attempts],
            reason="No prior confirmed or uncertain submission detected for applicant/canonical job/cycle.",
        )
        session.add(chk)
        await session.flush()
        return chk


duplicate_protection_checker = DuplicateProtectionChecker()
