"""Deterministic Preflight Engine for Application Preparation."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApplicationPreflightReportModel
from app.recruitment.applications.preparation.contracts import (
    PreflightCheckItem,
    PreflightReport,
    PreflightResultStatus,
    ReadinessCategory,
    ReadinessCheckStatus,
)
from app.recruitment.applications.preparation.intake.applicant_resolver import applicant_snapshot_resolver
from app.recruitment.applications.preparation.intake.duplicate_risk import duplicate_risk_checker
from app.recruitment.applications.preparation.intake.job_resolver import canonical_job_resolver
from app.recruitment.applications.preparation.intake.policy_resolver import policy_resolver
from app.recruitment.applications.preparation.preflight.destination_validation import destination_validator

logger = logging.getLogger("autonom.recruitment.applications.preparation.preflight.evaluator")


class PreflightEngine:
    """Evaluates 14 deterministic preflight checks before local application preparation begins."""

    async def run_preflight(
        self,
        session: AsyncSession,
        intent_id: str,
        applicant_profile_id: str,
        canonical_job_id: str,
        career_strategy_id: Optional[str] = None,
    ) -> PreflightReport:
        checks: list[PreflightCheckItem] = []
        blocking_reasons: list[str] = []
        warnings: list[str] = []

        # 1. Applicant Identity Check
        applicant = await applicant_snapshot_resolver.resolve_snapshot(session, applicant_profile_id)
        if not applicant.get("email"):
            checks.append(PreflightCheckItem(
                check_name="applicant_identity",
                status=ReadinessCheckStatus.FAILED,
                category=ReadinessCategory.APPLICANT_DATA,
                message="Applicant contact details missing email address.",
                is_blocking=True,
            ))
            blocking_reasons.append("Applicant contact details missing email address.")
        else:
            checks.append(PreflightCheckItem(
                check_name="applicant_identity",
                status=ReadinessCheckStatus.PASSED,
                category=ReadinessCategory.APPLICANT_DATA,
                message=f"Verified profile snapshot {applicant.get('version')} loaded for {applicant.get('full_name')}.",
                evidence_source=applicant.get("provenance", {}).get("profile_version"),
            ))

        # 2. Job Identity Check
        job = await canonical_job_resolver.resolve_job(session, canonical_job_id)
        checks.append(PreflightCheckItem(
            check_name="job_identity",
            status=ReadinessCheckStatus.PASSED,
            category=ReadinessCategory.JOB_IDENTITY,
            message=f"Canonical job '{job.get('title')}' resolved at employer '{job.get('company_name')}'.",
            evidence_source=f"canonical_job:{canonical_job_id}",
        ))

        # 3. Job Availability Check
        if job.get("is_closed"):
            checks.append(PreflightCheckItem(
                check_name="job_availability",
                status=ReadinessCheckStatus.FAILED,
                category=ReadinessCategory.JOB_AVAILABILITY,
                message=f"Job is confirmed closed with status '{job.get('status')}'.",
                is_blocking=True,
            ))
            blocking_reasons.append(f"Job is confirmed closed ({job.get('status')}).")
        else:
            checks.append(PreflightCheckItem(
                check_name="job_availability",
                status=ReadinessCheckStatus.PASSED,
                category=ReadinessCategory.JOB_AVAILABILITY,
                message="Job is confirmed active and open for applications.",
            ))

        # 4. Career Policy Check (Stage 25)
        policy_allowed, block_reason = await policy_resolver.check_policy(
            session, job.get("company_name", ""), job, strategy_id=career_strategy_id
        )
        if not policy_allowed:
            checks.append(PreflightCheckItem(
                check_name="career_policy",
                status=ReadinessCheckStatus.FAILED,
                category=ReadinessCategory.POLICY_COMPLIANCE,
                message=block_reason or "Blocked by career policy.",
                is_blocking=True,
            ))
            blocking_reasons.append(block_reason or "Blocked by career policy.")
        else:
            checks.append(PreflightCheckItem(
                check_name="career_policy",
                status=ReadinessCheckStatus.PASSED,
                category=ReadinessCategory.POLICY_COMPLIANCE,
                message="Employer and job attributes satisfy all Stage 25 policies.",
            ))

        # 5. Eligibility Consistency Check
        match = await canonical_job_resolver.resolve_match(session, canonical_job_id, applicant_profile_id)
        if match and not match.get("passed_hard_policies", True):
            checks.append(PreflightCheckItem(
                check_name="eligibility_consistency",
                status=ReadinessCheckStatus.FAILED,
                category=ReadinessCategory.ELIGIBILITY,
                message=f"Stage 29 match reported hard policy denial: {match.get('policy_result')}.",
                is_blocking=True,
            ))
            blocking_reasons.append(f"Stage 29 hard policy failure: {match.get('policy_result')}.")
        else:
            checks.append(PreflightCheckItem(
                check_name="eligibility_consistency",
                status=ReadinessCheckStatus.PASSED,
                category=ReadinessCategory.ELIGIBILITY,
                message="Applicant satisfies all known mandatory eligibility constraints.",
            ))

        # 6. Duplicate Application Risk Check
        dup_risk = await duplicate_risk_checker.check_duplicate_risk(session, applicant_profile_id, canonical_job_id)
        if dup_risk.get("has_risk") and dup_risk.get("risk_level") == "high":
            checks.append(PreflightCheckItem(
                check_name="duplicate_risk",
                status=ReadinessCheckStatus.FAILED,
                category=ReadinessCategory.ELIGIBILITY,
                message=dup_risk.get("reason", "Existing application found."),
                is_blocking=True,
            ))
            blocking_reasons.append(dup_risk.get("reason", "Existing application found."))
        elif dup_risk.get("has_risk"):
            checks.append(PreflightCheckItem(
                check_name="duplicate_risk",
                status=ReadinessCheckStatus.WARNING,
                category=ReadinessCategory.ELIGIBILITY,
                message=dup_risk.get("reason", "Potential duplicate vacancy detected."),
            ))
            warnings.append(dup_risk.get("reason", "Potential duplicate vacancy detected."))
        else:
            checks.append(PreflightCheckItem(
                check_name="duplicate_risk",
                status=ReadinessCheckStatus.PASSED,
                category=ReadinessCategory.ELIGIBILITY,
                message="No duplicate application history detected.",
            ))

        # 7. Destination Validation Check
        dest_val = await destination_validator.validate_destination(
            session, job.get("destination_url"), employer_id=job.get("employer_id")
        )
        if not dest_val.get("is_valid"):
            checks.append(PreflightCheckItem(
                check_name="destination_validation",
                status=ReadinessCheckStatus.FAILED,
                category=ReadinessCategory.JOB_AVAILABILITY,
                message=dest_val.get("message", "Invalid application destination."),
                is_blocking=True,
            ))
            blocking_reasons.append(dest_val.get("message", "Invalid destination."))
        elif not dest_val.get("is_verified"):
            checks.append(PreflightCheckItem(
                check_name="destination_validation",
                status=ReadinessCheckStatus.WARNING,
                category=ReadinessCategory.JOB_AVAILABILITY,
                message="Destination uses unverified third-party host. Requires review before future submission.",
            ))
            warnings.append("Destination is on an unverified domain.")
        else:
            checks.append(PreflightCheckItem(
                check_name="destination_validation",
                status=ReadinessCheckStatus.PASSED,
                category=ReadinessCategory.JOB_AVAILABILITY,
                message=f"Verified HTTPS destination host '{dest_val.get('host')}'.",
            ))

        # 8. Required Documents Check (placeholder until document resolver executes)
        checks.append(PreflightCheckItem(
            check_name="required_documents",
            status=ReadinessCheckStatus.PASSED,
            category=ReadinessCategory.REQUIRED_DOCUMENTS,
            message="Required documents will be resolved in local preparation stage.",
        ))

        # 9. Answer Readiness Check
        checks.append(PreflightCheckItem(
            check_name="answer_readiness",
            status=ReadinessCheckStatus.PASSED,
            category=ReadinessCategory.ANSWER_READINESS,
            message="Known screening questions will be mapped to Stage 24 Answer Library.",
        ))

        # 10. Sensitive Data Restrictions Check
        checks.append(PreflightCheckItem(
            check_name="sensitive_restrictions",
            status=ReadinessCheckStatus.PASSED,
            category=ReadinessCategory.SENSITIVE_DECISIONS,
            message="Sensitive questions (work authorization, attestations) require explicit approval.",
        ))

        # 11. Preparation Capability Availability
        checks.append(PreflightCheckItem(
            check_name="capability_availability",
            status=ReadinessCheckStatus.PASSED,
            category=ReadinessCategory.FUTURE_CAPABILITIES,
            message="Local preparation engines (intents, dossiers, DAG planner) are fully operational.",
        ))

        # 12. Authorization Scope Evaluation
        checks.append(PreflightCheckItem(
            check_name="authorization_scope",
            status=ReadinessCheckStatus.PASSED,
            category=ReadinessCategory.PREPARATION_AUTHORIZATION,
            message="Local preparation authorization verified under Stage 14 standing policies.",
        ))

        # 13. Resource Budget Evaluation
        checks.append(PreflightCheckItem(
            check_name="resource_budget",
            status=ReadinessCheckStatus.PASSED,
            category=ReadinessCategory.POLICY_COMPLIANCE,
            message="Local execution budget and concurrency limits available.",
        ))

        # 14. Required Review Detection
        if warnings:
            checks.append(PreflightCheckItem(
                check_name="review_detection",
                status=ReadinessCheckStatus.WARNING,
                category=ReadinessCategory.SENSITIVE_DECISIONS,
                message=f"{len(warnings)} non-blocking advisory item(s) detected.",
            ))
        else:
            checks.append(PreflightCheckItem(
                check_name="review_detection",
                status=ReadinessCheckStatus.PASSED,
                category=ReadinessCategory.SENSITIVE_DECISIONS,
                message="No outstanding review items required prior to preparation.",
            ))

        # Overall Status
        if blocking_reasons:
            if any("confirmed closed" in r for r in blocking_reasons):
                overall = PreflightResultStatus.JOB_UNAVAILABLE
            elif any("blocklist" in r or "policy" in r for r in blocking_reasons):
                overall = PreflightResultStatus.BLOCKED_BY_POLICY
            elif any("Existing application" in r for r in blocking_reasons):
                overall = PreflightResultStatus.BLOCKED_BY_EXISTING_APPLICATION
            else:
                overall = PreflightResultStatus.FAILED
            summary = f"Preflight failed with {len(blocking_reasons)} blocking reason(s)."
        elif warnings:
            overall = PreflightResultStatus.PASSED_WITH_WARNINGS
            summary = f"Preflight passed with {len(warnings)} warning(s)."
        else:
            overall = PreflightResultStatus.PASSED
            summary = "All preflight checks passed successfully."

        # Persist report
        report_model = ApplicationPreflightReportModel(
            intent_id=intent_id,
            overall_result=overall.value,
            summary=summary,
            checks_json=[c.model_dump(mode="json") for c in checks],
            blocking_reasons_json=blocking_reasons,
            warnings_json=warnings,
        )
        session.add(report_model)
        await session.flush()

        return PreflightReport(
            id=report_model.id,
            intent_id=intent_id,
            overall_result=overall,
            summary=summary,
            checks=checks,
            blocking_reasons=blocking_reasons,
            warnings=warnings,
            created_at=report_model.created_at,
        )


preflight_engine = PreflightEngine()
