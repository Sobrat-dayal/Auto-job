"""Form Readiness Evaluator and Stage 33 Execution Handoff Contract generator (Stage 32)."""

from __future__ import annotations

from typing import Any, Optional

from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FormCoverageState,
    MappingConfidence,
    Stage33HandoffContract,
    Stage33ReadinessState,
)


class FormReadinessEvaluator:
    """Evaluates inspected forms honestly and generates typed Stage 33 contracts."""

    def evaluate(
        self,
        intent: Any,
        portal_id: str,
        form_session_id: str,
        approved_origin: str,
        snapshot: Any,
        coverage_state: FormCoverageState,
        observed_steps: list[dict[str, Any]],
        fields: list[Any],
        mappings: list[Any],
        missing_info: list[Any],
        sensitive_questions: list[Any],
        conflicts: list[Any],
        conditions: list[Any],
        checkpoint_refs: list[str],
        grant_ref: Optional[str] = None,
    ) -> dict[str, Any]:
        input_fields = [
            f for f in fields
            if f.control_type not in (ControlType.NAVIGATION_BUTTON.value, ControlType.SUBMISSION_CONTROL.value)
        ]
        required_fields = [
            f for f in input_fields
            if f.requiredness in ("explicitly_required", "conditionally_required", "required_by_observed_validation")
        ]

        total_observed = len(input_fields)
        required_count = len(required_fields)
        mapped_ok_count = sum(
            1 for m in mappings
            if m.mapping_confidence in (MappingConfidence.EXACT_VERIFIED.value, MappingConfidence.VALIDATED_EQUIVALENT.value)
            and m.review_status in ("approved", "corrected")
        )
        missing_count = len(missing_info)
        sensitive_count = len(sensitive_questions)
        unknown_controls = sum(1 for f in input_fields if f.control_type == ControlType.UNKNOWN.value)

        all_locators = [loc for f in input_fields for loc in (f.locators or [])]
        stale_locators = any(loc.is_stale for loc in all_locators)
        locators_valid = not stale_locators

        outstanding_reviews = sum(1 for m in mappings if m.requires_human_review and m.review_status == "pending")
        unresolved_conflicts = len([c for c in conflicts if c.resolution_status == "unresolved"])

        unobserved_steps_exist = coverage_state in (
            FormCoverageState.ADDITIONAL_STEPS_UNKNOWN,
            FormCoverageState.CONDITIONAL_BRANCHES_UNOBSERVED,
            FormCoverageState.NAVIGATION_BLOCKED,
            FormCoverageState.AUTHENTICATION_REQUIRED,
        )

        blockers: list[str] = []
        if stale_locators:
            blockers.append("One or more field locators or visual grounding coordinates are stale.")
        if coverage_state == FormCoverageState.AUTHENTICATION_REQUIRED:
            blockers.append("Portal requires authentication/MFA/CAPTCHA resolution.")
        if missing_count > 0:
            blockers.append(f"{missing_count} form field(s) missing verified applicant information.")
        if unresolved_conflicts > 0:
            blockers.append(f"{unresolved_conflicts} field mapping conflict(s) unresolved.")
        if sensitive_count > 0:
            blockers.append(f"{sensitive_count} sensitive/legal declaration(s) require explicit user approval.")
        if unknown_controls > 0 or outstanding_reviews > 0:
            blockers.append(f"{outstanding_reviews} field(s) awaiting human mapping review.")
        if unobserved_steps_exist:
            blockers.append("Subsequent multi-step screens were not explored passively in Stage 32.")

        # Determine Stage 33 Readiness honestly
        if coverage_state == FormCoverageState.AUTHENTICATION_REQUIRED:
            state = Stage33ReadinessState.PORTAL_ACCESS_BLOCKED
        elif stale_locators:
            state = Stage33ReadinessState.LOCATORS_STALE
        elif missing_count > 0:
            state = Stage33ReadinessState.NEEDS_APPLICANT_INFORMATION
        elif unresolved_conflicts > 0 or unknown_controls > 0:
            state = Stage33ReadinessState.NEEDS_FORM_REVIEW
        elif sensitive_count > 0 and any(sq.resolution_status == "unresolved" for sq in sensitive_questions):
            state = Stage33ReadinessState.NEEDS_SENSITIVE_APPROVAL
        elif outstanding_reviews > 0:
            state = Stage33ReadinessState.NEEDS_FORM_REVIEW
        elif unobserved_steps_exist:
            state = Stage33ReadinessState.READY_FOR_PARTIAL_COMPLETION
        elif total_observed > 0:
            state = Stage33ReadinessState.READY_FOR_AUTHORIZED_COMPLETION
        else:
            state = Stage33ReadinessState.FORM_STRUCTURE_INCOMPLETE

        visual_refs = [
            ve.id for f in fields for ve in (getattr(f, "visual_evidence", []) or [])
        ]
        answer_refs = [m.approved_answer_id for m in mappings if m.approved_answer_id]
        doc_refs = [m.artifact_id for m in mappings if m.artifact_id]
        sens_reqs = [str(sq.sensitivity_category) for sq in sensitive_questions]
        missing_ids = [mi.id for mi in missing_info]

        handoff = Stage33HandoffContract(
            intent_id=intent.id,
            dossier_id=intent.active_dossier_id,
            canonical_job_id=intent.canonical_job_id,
            canonical_job_version=intent.canonical_job_version,
            portal_session_id=form_session_id,
            portal_id=portal_id,
            approved_origin=approved_origin,
            form_snapshot_id=snapshot.id,
            form_version=snapshot.version_number,
            current_step_key=snapshot.current_step_key,
            observed_step_graph={"steps": observed_steps},
            coverage_state=coverage_state,
            field_count=total_observed,
            required_field_count=required_count,
            mapped_field_count=mapped_ok_count,
            locator_candidates_count=len(all_locators),
            visual_grounding_refs=visual_refs,
            approved_answer_refs=answer_refs,
            document_artifact_refs=doc_refs,
            sensitive_approval_requirements=sens_reqs,
            missing_information_ids=missing_ids,
            unresolved_conflicts_count=unresolved_conflicts,
            readiness_state=state,
            authorization_grant_ref=grant_ref,
            checkpoint_refs=checkpoint_refs,
            requires_live_revalidation_in_stage33=True,
            submission_authorized_in_stage32=False,
            completion_executed_in_stage32=False,
        )

        return {
            "readiness_state": state,
            "coverage_state": coverage_state,
            "observed_step_count": len(observed_steps),
            "unobserved_steps_exist": unobserved_steps_exist,
            "total_observed_fields": total_observed,
            "required_observed_fields": required_count,
            "mapped_fields_count": mapped_ok_count,
            "missing_fields_count": missing_count,
            "sensitive_questions_count": sensitive_count,
            "conditional_branches_count": len(conditions),
            "unknown_controls_count": unknown_controls,
            "locators_valid": locators_valid,
            "outstanding_reviews_count": outstanding_reviews,
            "blockers": blockers,
            "stage33_handoff_contract": handoff,
            "submission_confirmed": False,
            "completion_executed": False,
        }


form_readiness_evaluator = FormReadinessEvaluator()
