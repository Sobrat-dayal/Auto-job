"""Verified Field Value & Screening Answer Resolver for Stage 33 Completion."""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FieldMappingSchema,
    FieldRequiredness,
    FormFieldSchema,
    MappingConfidence,
    MappingType,
    SemanticCategory,
)

logger = logging.getLogger("autonom.recruitment.applications.completion.execution.field_handlers")


class CompletionFieldValueResolver:
    """Resolves verified, truthful field payloads enforcing Stage 21/24/31/32 anti-fabrication rules."""

    PAID_EXP_RE = re.compile(
        r"\b(paid\s+professional|full[\s\-]*time\s+professional|commercial\s+experience|industry\s+experience)\b",
        re.I,
    )

    def resolve_field_value(
        self,
        *,
        field: FormFieldSchema,
        mapping: Optional[FieldMappingSchema],
        applicant_ctx: dict[str, Any],
    ) -> dict[str, Any]:
        """Returns resolution bundle: {status, value, value_source_system, value_source_ref, issue, max_length_exceeded, shorter_variant_used}."""
        # 1. File uploads handled cleanly by AttachmentManager
        if field.control_type in (ControlType.FILE_UPLOAD, ControlType.CUSTOM_DROPZONE):
            return {
                "status": "attachment_required",
                "value": None,
                "value_source_system": "stage31_document_manifest",
                "value_source_ref": mapping.artifact_id if mapping else None,
            }

        # 2. Check existing Stage 32 mapping for blocks / missing / conflicts
        if mapping:
            if mapping.mapping_type in (MappingType.SENSITIVE_ANSWER_REQUIRED,) or field.is_sensitive or field.is_legal_attestation or field.is_voluntary_disclosure:
                val = self._extract_value_from_mapping_or_ctx(field, mapping, applicant_ctx)
                return {
                    "status": "sensitive_approval_required",
                    "value": val,
                    "value_source_system": mapping.source_system or "stage21_applicant_profile",
                    "value_source_ref": mapping.source_record_id,
                    "issue": "Sensitive question, legal attestation, or voluntary disclosure requires explicit approval.",
                }

            if mapping.mapping_confidence == MappingConfidence.CONFLICTED:
                return {
                    "status": "missing_or_conflicted",
                    "value": None,
                    "value_source_system": mapping.source_system,
                    "value_source_ref": mapping.source_record_id,
                    "issue": mapping.explanation,
                }

            if mapping.mapping_confidence == MappingConfidence.MISSING or mapping.mapping_type == MappingType.UNSUPPORTED:
                fallback_val = self._extract_value_from_mapping_or_ctx(field, None, applicant_ctx)
                if fallback_val is None or str(fallback_val).strip() == "":
                    return {
                        "status": "missing_or_conflicted",
                        "value": None,
                        "value_source_system": mapping.source_system or "missing",
                        "value_source_ref": mapping.source_record_id,
                        "issue": mapping.explanation or f"Missing verified applicant data for '{field.question_text}'.",
                    }

        # 3. Specialized domain guards directly over applicant_ctx
        sem = field.semantic_category

        # 3a. Paid / Full-time professional experience check (NEVER inflate academic projects or internships!)
        q_lower = (field.question_text or "").lower()
        if ("years" in q_lower or "experience" in q_lower) and self.PAID_EXP_RE.search(q_lower):
            employments = applicant_ctx.get("employments") or []
            paid_full_time = [
                e for e in employments
                if str(e.get("employment_type", "")).lower() in ("full_time", "full-time", "regular")
            ]
            if not paid_full_time:
                return {
                    "status": "missing_or_conflicted",
                    "value": None,
                    "value_source_system": "stage21_employment_history",
                    "value_source_ref": None,
                    "issue": (
                        "Paid/full-time professional experience cannot be computed from academic projects "
                        "or short-term internships without explicit full-time employment records."
                    ),
                }

        # 3b. Education completion vs currently enrolled status guard
        if (
            sem == SemanticCategory.EDUCATION
            or "enrollment" in q_lower
            or "graduat" in q_lower
            or "degree" in q_lower
        ):
            educations = applicant_ctx.get("educations") or []
            if "status" in q_lower or "enrolled" in q_lower:
                if educations:
                    st = str(educations[0].get("academic_status", "")).lower()
                    if "enrolled" in st or "in_progress" in st or "current" in st:
                        # Pick matching option in field.options cleanly
                        for opt in field.options:
                            if any(w in opt.option_label.lower() for w in ("enrolled", "current", "in progress", "student")):
                                return {
                                    "status": "resolved",
                                    "value": opt.option_value or opt.option_label,
                                    "value_source_system": "stage21_education",
                                    "value_source_ref": educations[0].get("id"),
                                }
            if "graduat" in q_lower and ("date" in q_lower or "year" in q_lower or field.control_type == ControlType.DATE_INPUT):
                if educations:
                    ed = educations[0]
                    st = str(ed.get("academic_status", "")).lower()
                    if ("enrolled" in st or "in_progress" in st) and "completed" in q_lower and "expected" not in q_lower:
                        return {
                            "status": "missing_or_conflicted",
                            "value": None,
                            "value_source_system": "stage21_education",
                            "value_source_ref": ed.get("id"),
                            "issue": "Applicant is currently enrolled; refusing to assert a completed graduation date.",
                        }
                    exp_val = ed.get("expected_completion") if ("enrolled" in st or not ed.get("end_date")) else ed.get("end_date")
                    if exp_val:
                        return {
                            "status": "resolved",
                            "value": str(exp_val),
                            "value_source_system": "stage21_education",
                            "value_source_ref": ed.get("id"),
                        }

        # 4. Extract direct value from Stage 32 value_ref or Stage 21/24 context
        resolved_val = self._extract_value_from_mapping_or_ctx(field, mapping, applicant_ctx)
        if resolved_val is None or str(resolved_val).strip() == "":
            # Optional fields without value may be safely skipped; required fields escalate to MissingInformation
            if field.requiredness in (
                FieldRequiredness.EXPLICITLY_REQUIRED,
                FieldRequiredness.CONDITIONALLY_REQUIRED,
                FieldRequiredness.REQUIRED_BY_OBSERVED_VALIDATION,
            ):
                return {
                    "status": "missing_or_conflicted",
                    "value": None,
                    "value_source_system": "missing",
                    "value_source_ref": None,
                    "issue": f"No verified applicant value available for required field '{field.question_text}'.",
                }
            return {
                "status": "optional_skipped",
                "value": None,
                "value_source_system": "optional",
                "value_source_ref": None,
            }

        # 5. Enforce character length rules without blind truncation (Section 42!)
        max_len = self._get_max_length(field)
        val_str = str(resolved_val)
        shorter_used = False
        if max_len is not None and len(val_str) > max_len:
            short_variant = self._find_shorter_approved_variant(mapping, applicant_ctx, max_len)
            if short_variant is not None:
                val_str = short_variant
                shorter_used = True
            else:
                return {
                    "status": "missing_or_conflicted",
                    "value": None,
                    "value_source_system": mapping.source_system if mapping else "stage24_writing",
                    "value_source_ref": mapping.approved_answer_id if mapping else None,
                    "issue": (
                        f"Approved answer ({len(val_str)} chars) exceeds portal limit ({max_len} chars) "
                        "and no shorter approved variant exists; refusing blind truncation."
                    ),
                    "max_length": max_len,
                }

        # 6. Check ambiguous degree equivalence flag from Stage 32 mapping
        if mapping and mapping.requires_human_review and mapping.review_status != "approved":
            expl_low = (mapping.explanation or "").lower()
            is_verified_equiv = (
                "verified option equivalence" in expl_low
                and "ambiguous" not in expl_low
                and "conflict" not in expl_low
            )
            if not is_verified_equiv:
                return {
                    "status": "review_required",
                    "value": val_str,
                    "value_source_system": mapping.source_system,
                    "value_source_ref": mapping.source_record_id,
                    "issue": mapping.explanation or "Field mapping requires human review before execution.",
                }

        return {
            "status": "resolved",
            "value": val_str,
            "value_source_system": mapping.source_system if mapping else "stage21_applicant_profile",
            "value_source_ref": (mapping.source_record_id or mapping.approved_answer_id) if mapping else None,
            "shorter_variant_used": shorter_used,
            "max_length": max_len,
        }

    def _extract_value_from_mapping_or_ctx(
        self,
        field: FormFieldSchema,
        mapping: Optional[FieldMappingSchema],
        ctx: dict[str, Any],
    ) -> Optional[str]:
        if mapping:
            if mapping.selected_option_value:
                return mapping.selected_option_value
            if mapping.selected_option_label:
                return mapping.selected_option_label
            vref = mapping.value_ref or {}
            for key in ("raw_value", "value", "answer_text", "resolved_value", "city", "email", "phone", "url"):
                if vref.get(key) is not None and str(vref[key]).strip():
                    return str(vref[key])

        sem = field.semantic_category
        q_lower = (field.question_text or "").lower()
        loc = ctx.get("location") or {}
        if sem == SemanticCategory.FIRST_NAME:
            return ctx.get("first_name")
        if sem == SemanticCategory.LAST_NAME:
            return ctx.get("last_name")
        if sem == SemanticCategory.FULL_NAME:
            return ctx.get("full_name")
        if sem == SemanticCategory.PREFERRED_NAME:
            return ctx.get("preferred_name")
        if sem == SemanticCategory.EMAIL:
            emails = ctx.get("emails") or []
            return emails[0] if emails else None
        if sem == SemanticCategory.PHONE:
            return ctx.get("phone")
        if sem == SemanticCategory.CITY:
            # STRICT DATA MINIMIZATION: ONLY return city!
            return loc.get("city")
        if sem == SemanticCategory.STATE:
            return loc.get("state")
        if sem == SemanticCategory.COUNTRY:
            return loc.get("country")
        if sem == SemanticCategory.POSTAL_CODE:
            return loc.get("postal_code")
        if sem == SemanticCategory.GITHUB_URL:
            return ctx.get("github_url")
        if sem == SemanticCategory.LINKEDIN_URL:
            return ctx.get("linkedin_url")
        if sem == SemanticCategory.PORTFOLIO_URL:
            return ctx.get("portfolio_url") or ctx.get("website_url")
        if sem == SemanticCategory.WEBSITE_URL:
            return ctx.get("website_url")
        if sem == SemanticCategory.WORK_AUTHORIZATION:
            wa = ctx.get("work_authorization") or {}
            if wa.get("confirmed_by_user") and wa.get("authorized_countries"):
                return "Yes"
        if sem == SemanticCategory.SPONSORSHIP:
            wa = ctx.get("work_authorization") or {}
            if wa.get("confirmed_by_user") and wa.get("requires_sponsorship") is not None:
                return "Yes" if wa["requires_sponsorship"] else "No"

        if sem == SemanticCategory.EDUCATION or "enrollment" in q_lower or "graduat" in q_lower or "degree" in q_lower:
            educations = ctx.get("educations") or []
            if educations:
                ed = educations[0]
                st = str(ed.get("academic_status", "")).lower()
                if "enrollment" in q_lower or "enrolled" in q_lower:
                    if "enrolled" in st or "in_progress" in st or "current" in st:
                        for opt in field.options:
                            if any(w in opt.option_label.lower() for w in ("enrolled", "current", "in progress", "student")):
                                return opt.option_value or opt.option_label
                    return ed.get("academic_status")
                if "graduat" in q_lower and ("date" in q_lower or "year" in q_lower or field.control_type == ControlType.DATE_INPUT):
                    return ed.get("expected_completion") if ("enrolled" in st or not ed.get("end_date")) else ed.get("end_date")
                if "degree" in q_lower:
                    return ed.get("degree")

        if sem == SemanticCategory.SCREENING_QUESTION or field.control_type == ControlType.TEXTAREA:
            q_clean = re.sub(r"[^a-z0-9]+", " ", (field.question_text or "").lower()).strip()
            for ans in (ctx.get("approved_answers") or []) + (ctx.get("screening_answers") or []):
                if not isinstance(ans, dict):
                    continue
                st = str(ans.get("state") or ans.get("status") or "approved").lower()
                if st not in ("approved", "ready"):
                    continue
                aq = re.sub(r"[^a-z0-9]+", " ", str(ans.get("question_text") or "").lower()).strip()
                if aq and (aq == q_clean or aq in q_clean or q_clean in aq):
                    return ans.get("answer_text") or ans.get("text") or ans.get("short_variant")

        return None

    @staticmethod
    def _get_max_length(field: FormFieldSchema) -> Optional[int]:
        for rule in field.validation_rules:
            if rule.rule_type in ("max_length", "maxlength") and rule.rule_value:
                try:
                    return int(rule.rule_value)
                except ValueError:
                    pass
        return None

    @staticmethod
    def _find_shorter_approved_variant(
        mapping: Optional[FieldMappingSchema],
        ctx: dict[str, Any],
        max_len: int,
    ) -> Optional[str]:
        if mapping and mapping.value_ref:
            short_v = mapping.value_ref.get("short_variant")
            if short_v and len(str(short_v)) <= max_len:
                return str(short_v)
        for ans in ctx.get("approved_answers") or []:
            sv = ans.get("short_variant") if isinstance(ans, dict) else getattr(ans, "short_variant", None)
            if sv and len(str(sv)) <= max_len:
                return str(sv)
        return None


completion_field_resolver = CompletionFieldValueResolver()
