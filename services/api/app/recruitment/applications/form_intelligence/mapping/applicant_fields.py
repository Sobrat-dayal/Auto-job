"""Applicant Data, Approved Answers, Documents, and Option Equivalence Mapping Engine (Stage 32)."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any, Optional

from app.db.models import (
    ApplicationDossierModel,
    ApplicationFormFieldModel,
)
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FieldRequiredness,
    MappingConfidence,
    MappingType,
    SemanticCategory,
    SensitiveQuestionCategory,
)
from app.recruitment.applications.form_intelligence.security.redaction import data_redactor
from app.recruitment.profile.service import applicant_profile_service
from app.recruitment.writing.service import writing_service

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.mapping")


class ApplicantDataMappingEngine:
    """Maps inspected form fields to verified Stage 21/23/24/31 applicant records locally.

    Enforces strict truthfulness, conflict reporting, data minimization, and sensitive boundaries.
    Never fills browser forms or fabricates missing facts.
    """

    DEGREE_EQUIVALENTS = {
        "bachelor": ["bachelor", "b.s.", "bs", "b.tech", "btech", "b.e.", "undergraduate", "ba", "b.a."],
        "master": ["master", "m.s.", "ms", "m.tech", "m.sc", "graduate degree", "ma", "mba"],
        "doctorate": ["phd", "ph.d.", "doctorate", "doctoral"],
        "associate": ["associate", "a.s.", "a.a."],
    }

    def load_applicant_context(
        self,
        applicant_profile_id: str,
        dossier: Optional[ApplicationDossierModel] = None,
        override_profile: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Resolves rich canonical profile context from Stage 21, Stage 24, and Stage 31."""
        if override_profile is not None:
            ctx = dict(override_profile)
            ctx.setdefault("profile_id", applicant_profile_id)
            ctx.setdefault("version", "v1")
        else:
            ctx = {
                "profile_id": applicant_profile_id,
                "version": "v1",
                "first_name": None,
                "last_name": None,
                "preferred_name": None,
                "full_name": None,
                "emails": [],
                "phone": None,
                "country_code": None,
                "location": {},
                "linkedin_url": None,
                "github_url": None,
                "portfolio_url": None,
                "website_url": None,
                "educations": [],
                "employments": [],
                "academic_projects": [],
                "skills": [],
                "work_authorization": None,
                "approved_answers": [],
                "resumes": [],
                "cover_letters": [],
            }
            try:
                prof = applicant_profile_service.get_profile(applicant_profile_id)
                if prof:
                    contact = getattr(prof, "contact", None)
                    loc = getattr(prof, "location", None)
                    elig = getattr(prof, "eligibility", None)
                    full = (getattr(contact, "legal_name", None) or "").strip() if contact else ""
                    ctx["full_name"] = full or None
                    ctx["preferred_name"] = getattr(contact, "preferred_name", None) if contact else None
                    # Split only cleanly if two distinct words exist AND treat full name explicitly
                    if full and " " in full:
                        parts = full.split()
                        ctx["first_name"] = parts[0]
                        ctx["last_name"] = " ".join(parts[1:])
                    if contact:
                        emails = []
                        if contact.primary_email:
                            emails.append(contact.primary_email)
                        for extra in contact.additional_emails or []:
                            if extra not in emails:
                                emails.append(extra)
                        ctx["emails"] = emails
                        ctx["phone"] = contact.phone
                        ctx["country_code"] = contact.country_code
                        ctx["website_url"] = contact.website_url
                        ctx["portfolio_url"] = contact.portfolio_url
                    if loc:
                        ctx["location"] = {
                            "country": loc.country,
                            "state": loc.state_province,
                            "city": loc.city,
                            "postal_code": loc.postal_code,
                        }
                    if getattr(prof, "social_links", None):
                        for sl in prof.social_links:
                            plat = str(getattr(sl, "platform", "")).lower()
                            if "linkedin" in plat:
                                ctx["linkedin_url"] = getattr(sl, "url", None)
                            elif "github" in plat:
                                ctx["github_url"] = getattr(sl, "url", None)
                    for edu in getattr(prof, "education", []) or []:
                        ctx["educations"].append({
                            "id": edu.id,
                            "institution": edu.institution,
                            "degree": edu.degree,
                            "field_of_study": edu.field_of_study,
                            "end_date": edu.end_date,
                            "expected_completion": edu.expected_completion,
                            "academic_status": str(edu.academic_status),
                        })
                    for exp in getattr(prof, "experience", []) or []:
                        ctx["employments"].append({
                            "id": exp.id,
                            "company": getattr(exp, "organization", getattr(exp, "company", "")),
                            "title": getattr(exp, "title", ""),
                            "start_date": getattr(exp, "start_date", None),
                            "end_date": getattr(exp, "end_date", None),
                            "is_current": getattr(exp, "is_current", False),
                            "employment_type": str(getattr(exp, "employment_type", "full_time")),
                            "skills_used": list(getattr(exp, "skills_used", []) or []),
                            "description": getattr(exp, "description", ""),
                        })
                    for prj in getattr(prof, "projects", []) or []:
                        ctx["academic_projects"].append({
                            "id": prj.id,
                            "title": getattr(prj, "title", ""),
                            "category": str(getattr(prj, "category", "academic")),
                            "skills": list(getattr(prj, "skills", []) or []),
                        })
                    for sk in getattr(prof, "skills", []) or []:
                        ctx["skills"].append(getattr(sk, "name", getattr(sk, "skill_name", str(sk))))
                    if elig:
                        ctx["work_authorization"] = {
                            "authorized_countries": list(elig.authorized_countries or []),
                            "requires_sponsorship": elig.requires_sponsorship,
                            "available_start_date": elig.available_start_date,
                            "confirmed_by_user": elig.confirmed_by_user,
                        }
            except Exception as exc:
                logger.debug(f"Could not resolve full Stage 21 profile '{applicant_profile_id}': {exc}")

        # Attach Stage 24 Answer Library records
        try:
            if not ctx.get("approved_answers"):
                ans_list = writing_service.library_mgr.list_answers(applicant_profile_id)
                ctx["approved_answers"] = [a.model_dump() for a in ans_list]
        except Exception:
            pass

        # Attach Stage 31 Dossier document artifacts
        if dossier and dossier.document_manifest and dossier.document_manifest.items:
            docs = []
            for item in dossier.document_manifest.items:
                docs.append({
                    "id": item.artifact_id or item.id,
                    "document_type": item.document_type,
                    "artifact_path": item.artifact_path,
                    "filename": item.filename,
                    "format": item.format,
                    "content_hash": item.content_hash,
                    "file_size_bytes": item.file_size_bytes,
                    "approval_state": item.approval_state,
                    "validation_status": item.validation_status,
                })
            ctx["dossier_documents"] = docs
        else:
            ctx.setdefault("dossier_documents", [])

        return ctx

    def map_form_fields(
        self,
        snapshot_id: str,
        intent_id: str,
        applicant_profile_id: str,
        fields: list[ApplicationFormFieldModel],
        question_meta_by_field_id: dict[str, dict[str, Any]],
        sensitivity_meta_by_field_id: dict[str, dict[str, Any]],
        applicant_ctx: dict[str, Any],
    ) -> dict[str, Any]:
        """Generates provenance-backed mappings, conflicts, missing info, and review items."""
        mappings: list[dict[str, Any]] = []
        conflicts: list[dict[str, Any]] = []
        missing_info: list[dict[str, Any]] = []
        reviews: list[dict[str, Any]] = []

        for field in fields:
            # Skip pure navigation and submission action controls from applicant-data mapping
            if field.control_type in (
                ControlType.NAVIGATION_BUTTON.value,
                ControlType.SUBMISSION_CONTROL.value,
            ):
                mappings.append({
                    "field_id": field.id,
                    "mapping_type": MappingType.NOT_APPLICABLE,
                    "mapping_confidence": MappingConfidence.EXACT_VERIFIED,
                    "source_system": None,
                    "source_record_id": None,
                    "explanation": "Navigation or submission boundary control is never auto-mapped as data input.",
                    "requires_human_review": False,
                    "requires_sensitive_approval": False,
                    "review_status": "not_applicable",
                    "value_ref": {},
                })
                continue

            sens_meta = sensitivity_meta_by_field_id.get(field.id, {})
            q_meta = question_meta_by_field_id.get(field.id, {})

            # 1. Closed / Inaccessible Shadow DOM or Unknown control
            if field.control_type == ControlType.UNKNOWN.value or not field.shadow_host_accessible:
                mappings.append({
                    "field_id": field.id,
                    "mapping_type": MappingType.UNSUPPORTED,
                    "mapping_confidence": MappingConfidence.AMBIGUOUS,
                    "explanation": "Control structure unsupported or inaccessible (e.g. closed Shadow DOM / unknown widget).",
                    "requires_human_review": True,
                    "requires_sensitive_approval": False,
                    "review_status": "pending",
                    "value_ref": {},
                })
                reviews.append({
                    "field_id": field.id,
                    "review_reason": "unknown_control",
                    "title": f"Unsupported/Inaccessible Control: {field.question_text or field.field_key}",
                    "details": "; ".join(field.limitations_json or ["Structural semantics incomplete."]),
                    "priority": "high",
                })
                continue

            # 2. Sensitive Question / Voluntary Demographic / Legal Attestation Guard
            if sens_meta.get("is_sensitive"):
                sens_cat = sens_meta.get("sensitivity_category")
                is_voluntary = sens_meta.get("is_voluntary_disclosure", False)
                is_attestation = sens_meta.get("is_legal_attestation", False)

                # Never select defaults for voluntary demographics or consent!
                if is_voluntary or is_attestation:
                    m_type = MappingType.SENSITIVE_ANSWER_REQUIRED
                    m_conf = MappingConfidence.RESTRICTED
                    exp = (
                        "Voluntary demographic disclosure must never be inferred or defaulted automatically."
                        if is_voluntary
                        else "Legal attestation/consent control strictly requires explicit future-stage authorization."
                    )
                    mappings.append({
                        "field_id": field.id,
                        "mapping_type": m_type,
                        "mapping_confidence": m_conf,
                        "explanation": exp,
                        "requires_human_review": True,
                        "requires_sensitive_approval": True,
                        "review_status": "pending",
                        "redacted_preview": "[RESTRICTED — EXPLICIT USER DECISION REQUIRED]",
                        "value_ref": {"sensitivity_category": str(sens_cat), "auto_fill_blocked": True},
                    })
                    reviews.append({
                        "field_id": field.id,
                        "review_reason": "sensitive_question",
                        "title": f"Sensitive Authorization Required: {field.question_text[:80]}",
                        "details": exp,
                        "priority": "critical" if is_attestation else "medium",
                    })
                    continue

                # Work authorization / Sponsorship: map provenance ONLY if confirmed_by_user, NEVER infer or check automatically!
                work_auth = applicant_ctx.get("work_authorization")
                if work_auth and work_auth.get("confirmed_by_user"):
                    is_spons = sens_cat == SensitiveQuestionCategory.SPONSORSHIP
                    bool_val = work_auth.get("requires_sponsorship") if is_spons else bool(work_auth.get("authorized_countries"))
                    selected_opt = self._match_option(field, "Yes" if bool_val else "No")
                    mappings.append({
                        "field_id": field.id,
                        "mapping_type": MappingType.SENSITIVE_ANSWER_REQUIRED,
                        "mapping_confidence": MappingConfidence.SUPPORTED_BUT_NEEDS_REVIEW,
                        "source_system": "stage21_eligibility",
                        "source_record_id": f"elig:{applicant_profile_id}",
                        "source_version": applicant_ctx.get("version", "v1"),
                        "selected_option_label": selected_opt.get("label") if selected_opt else ("Yes" if bool_val else "No"),
                        "selected_option_value": selected_opt.get("value") if selected_opt else None,
                        "redacted_preview": "[RESTRICTED — REQUIRES SENSITIVE APPROVAL]",
                        "explanation": "Derived from user-confirmed Stage 21 eligibility; still requires explicit approval gate.",
                        "requires_human_review": True,
                        "requires_sensitive_approval": True,
                        "review_status": "pending",
                        "value_ref": {"auto_fill_blocked": True},
                    })
                    reviews.append({
                        "field_id": field.id,
                        "review_reason": "sensitive_question",
                        "title": f"Verify Work Auth / Sponsorship: {field.question_text[:80]}",
                        "details": "Sensitive employment eligibility declaration requires confirmation prior to Stage 33.",
                        "priority": "high",
                    })
                    continue
                else:
                    mappings.append({
                        "field_id": field.id,
                        "mapping_type": MappingType.SENSITIVE_ANSWER_REQUIRED,
                        "mapping_confidence": MappingConfidence.MISSING,
                        "explanation": "Work authorization/sponsorship status missing or unconfirmed in Stage 21 profile.",
                        "requires_human_review": True,
                        "requires_sensitive_approval": True,
                        "review_status": "pending",
                        "value_ref": {"auto_fill_blocked": True},
                    })
                    missing_info.append({
                        "field_id": field.id,
                        "question_text": field.question_text or field.field_key,
                        "requiredness": field.requiredness,
                        "expected_value_type": "boolean_or_choice",
                        "target_applicant_section": "employment_eligibility",
                        "sensitivity_category": str(sens_cat),
                        "review_priority": "critical",
                        "suggested_resolution": "Confirm work authorization & sponsorship eligibility in Stage 21 Applicant Profile.",
                        "workflow_link_path": "/recruitment/profile",
                    })
                    continue

            # 3. Document Upload Mapping (Resume, Cover Letter, Transcript, Certification)
            if field.control_type in (ControlType.FILE_UPLOAD.value, ControlType.CUSTOM_DROPZONE.value) or field.semantic_category in (
                SemanticCategory.RESUME_UPLOAD.value,
                SemanticCategory.COVER_LETTER_UPLOAD.value,
                SemanticCategory.TRANSCRIPT_UPLOAD.value,
                SemanticCategory.CERTIFICATION_UPLOAD.value,
            ):
                doc_map = self._map_document_field(field, applicant_ctx, conflicts, missing_info, reviews)
                mappings.append(doc_map)
                continue

            # 4. Direct Applicant Fields & Specialized Domain Mappings
            res_map = self._map_standard_or_question_field(
                field, q_meta, applicant_profile_id, applicant_ctx, conflicts, missing_info, reviews
            )
            mappings.append(res_map)

        return {
            "mappings": mappings,
            "conflicts": conflicts,
            "missing_information": missing_info,
            "review_requests": reviews,
        }

    def _map_document_field(
        self,
        field: ApplicationFormFieldModel,
        applicant_ctx: dict[str, Any],
        conflicts: list[dict[str, Any]],
        missing_info: list[dict[str, Any]],
        reviews: list[dict[str, Any]],
    ) -> dict[str, Any]:
        target_doc_type = "resume"
        if field.semantic_category == SemanticCategory.COVER_LETTER_UPLOAD.value:
            target_doc_type = "cover_letter"
        elif field.semantic_category == SemanticCategory.TRANSCRIPT_UPLOAD.value:
            target_doc_type = "transcript"
        elif field.semantic_category == SemanticCategory.CERTIFICATION_UPLOAD.value:
            target_doc_type = "certification"

        docs = [d for d in applicant_ctx.get("dossier_documents", []) if d.get("document_type") == target_doc_type]
        if len(docs) > 1:
            conflicts.append({
                "field_id": field.id,
                "conflict_type": f"multiple_{target_doc_type}_artifacts",
                "description": f"Multiple {target_doc_type} artifacts found; cannot pick automatically without review.",
                "conflicting_sources": [{"id": d.get("id"), "filename": d.get("filename"), "approval": d.get("approval_state")} for d in docs],
            })
            reviews.append({
                "field_id": field.id,
                "review_reason": "mapping_conflict",
                "title": f"Select {target_doc_type.title()} Artifact",
                "details": f"{len(docs)} candidate files matched '{field.question_text}'.",
                "priority": "high",
            })
            return {
                "field_id": field.id,
                "mapping_type": MappingType.USER_DECISION_REQUIRED,
                "mapping_confidence": MappingConfidence.CONFLICTED,
                "explanation": f"Multiple conflicting {target_doc_type} artifacts detected.",
                "requires_human_review": True,
                "requires_sensitive_approval": False,
                "review_status": "pending",
                "value_ref": {"future_upload_prohibited_in_stage32": True},
            }

        if len(docs) == 1 and docs[0].get("validation_status") != "missing":
            d = docs[0]
            # Validate accept attribute format constraint if declared
            accept_rule = next((r for r in (field.validation_rules or []) if r.rule_type == "allowed_extensions"), None)
            fmt_ok = True
            if accept_rule and accept_rule.rule_value:
                allowed = [ext.strip().lower().lstrip(".") for ext in accept_rule.rule_value.split(",")]
                doc_fmt = str(d.get("format", "pdf")).lower().lstrip(".")
                if allowed and not any(doc_fmt in a or a in doc_fmt or "application/pdf" in a and doc_fmt == "pdf" for a in allowed):
                    fmt_ok = False

            if not fmt_ok:
                reviews.append({
                    "field_id": field.id,
                    "review_reason": "incompatible_file_format",
                    "title": f"Incompatible Upload Format: {d.get('filename')}",
                    "details": f"Control requires '{accept_rule.rule_value}' while artifact format is '{d.get('format')}'.",
                    "priority": "high",
                })
                return {
                    "field_id": field.id,
                    "mapping_type": MappingType.UNSUPPORTED,
                    "mapping_confidence": MappingConfidence.AMBIGUOUS,
                    "artifact_id": d.get("id"),
                    "explanation": "Artifact file format does not match observed control restrictions.",
                    "requires_human_review": True,
                    "requires_sensitive_approval": False,
                    "review_status": "pending",
                    "value_ref": {"future_upload_prohibited_in_stage32": True},
                }

            return {
                "field_id": field.id,
                "mapping_type": MappingType.APPROVED_DOCUMENT_REFERENCE,
                "mapping_confidence": MappingConfidence.EXACT_VERIFIED,
                "source_system": "stage31_dossier",
                "source_record_id": d.get("id"),
                "artifact_id": d.get("id"),
                "redacted_preview": f"{d.get('filename')} (SHA256: {str(d.get('content_hash', ''))[:10]}...)",
                "explanation": f"Mapped locally to verified Stage 31 {target_doc_type} artifact; NO file uploaded in Stage 32.",
                "requires_human_review": False,
                "requires_sensitive_approval": False,
                "review_status": "approved",
                "value_ref": {
                    "artifact_path": d.get("artifact_path"),
                    "content_hash": d.get("content_hash"),
                    "future_upload_prohibited_in_stage32": True,
                },
            }

        # Missing required/optional document
        missing_info.append({
            "field_id": field.id,
            "question_text": field.question_text or f"{target_doc_type.title()} Upload",
            "requiredness": field.requiredness,
            "expected_value_type": f"file:{target_doc_type}",
            "target_applicant_section": "resumes_and_documents" if target_doc_type == "resume" else "writing_and_documents",
            "review_priority": "high" if field.requiredness == FieldRequiredness.EXPLICITLY_REQUIRED.value else "low",
            "suggested_resolution": f"Prepare or upload local {target_doc_type} document in Stage 23/24/31.",
            "workflow_link_path": "/recruitment/resumes" if target_doc_type == "resume" else "/recruitment/writing",
        })
        return {
            "field_id": field.id,
            "mapping_type": MappingType.UNKNOWN,
            "mapping_confidence": MappingConfidence.MISSING,
            "explanation": f"No approved {target_doc_type} artifact available in Stage 31 dossier.",
            "requires_human_review": field.requiredness == FieldRequiredness.EXPLICITLY_REQUIRED.value,
            "requires_sensitive_approval": False,
            "review_status": "pending",
            "value_ref": {"future_upload_prohibited_in_stage32": True},
        }

    def _map_standard_or_question_field(
        self,
        field: ApplicationFormFieldModel,
        q_meta: dict[str, Any],
        profile_id: str,
        ctx: dict[str, Any],
        conflicts: list[dict[str, Any]],
        missing_info: list[dict[str, Any]],
        reviews: list[dict[str, Any]],
    ) -> dict[str, Any]:
        cat = field.semantic_category
        ver = ctx.get("version", "v1")

        # --- Email Conflict & Resolution ---
        if cat == SemanticCategory.EMAIL.value:
            emails = ctx.get("emails") or []
            if len(emails) > 1:
                conflicts.append({
                    "field_id": field.id,
                    "conflict_type": "multiple_emails",
                    "description": "Applicant profile contains multiple verified emails; human selection required.",
                    "conflicting_sources": [{"email": data_redactor.build_safe_preview(e, False)} for e in emails],
                })
                reviews.append({
                    "field_id": field.id,
                    "review_reason": "mapping_conflict",
                    "title": "Select Primary Email for Application",
                    "details": f"{len(emails)} emails present in profile.",
                    "priority": "high",
                })
                return {
                    "field_id": field.id,
                    "mapping_type": MappingType.USER_DECISION_REQUIRED,
                    "mapping_confidence": MappingConfidence.CONFLICTED,
                    "explanation": "Multiple emails found in profile; conflict recorded instead of choosing arbitrarily.",
                    "requires_human_review": True,
                    "requires_sensitive_approval": False,
                    "review_status": "pending",
                    "value_ref": {},
                }
            if len(emails) == 1:
                return {
                    "field_id": field.id,
                    "mapping_type": MappingType.DIRECT_APPLICANT_FIELD,
                    "mapping_confidence": MappingConfidence.EXACT_VERIFIED,
                    "source_system": "stage21_profile",
                    "source_record_id": f"profile:{profile_id}:contact.primary_email",
                    "source_version": ver,
                    "redacted_preview": data_redactor.build_safe_preview(emails[0], False),
                    "explanation": "Resolved from verified canonical applicant primary email.",
                    "requires_human_review": False,
                    "requires_sensitive_approval": False,
                    "review_status": "approved",
                    "value_ref": {"field_path": "contact.primary_email"},
                }

        # --- Direct Identity & Contact Fields ---
        direct_lookup: dict[str, tuple[Optional[str], str, str]] = {
            SemanticCategory.FIRST_NAME.value: (ctx.get("first_name"), "contact.first_name", "First Name"),
            SemanticCategory.LAST_NAME.value: (ctx.get("last_name"), "contact.last_name", "Last Name"),
            SemanticCategory.FULL_NAME.value: (ctx.get("full_name"), "contact.legal_name", "Full Legal Name"),
            SemanticCategory.PREFERRED_NAME.value: (ctx.get("preferred_name"), "contact.preferred_name", "Preferred Name"),
            SemanticCategory.PHONE.value: (ctx.get("phone"), "contact.phone", "Telephone"),
            SemanticCategory.COUNTRY.value: ((ctx.get("location") or {}).get("country"), "location.country", "Country"),
            SemanticCategory.CITY.value: ((ctx.get("location") or {}).get("city"), "location.city", "City"),
            SemanticCategory.STATE.value: ((ctx.get("location") or {}).get("state"), "location.state_province", "State"),
            SemanticCategory.POSTAL_CODE.value: ((ctx.get("location") or {}).get("postal_code"), "location.postal_code", "Postal Code"),
            SemanticCategory.LINKEDIN_URL.value: (ctx.get("linkedin_url"), "social_links.linkedin", "LinkedIn URL"),
            SemanticCategory.GITHUB_URL.value: (ctx.get("github_url"), "social_links.github", "GitHub URL"),
            SemanticCategory.PORTFOLIO_URL.value: (ctx.get("portfolio_url"), "contact.portfolio_url", "Portfolio URL"),
            SemanticCategory.WEBSITE_URL.value: (ctx.get("website_url"), "contact.website_url", "Website URL"),
        }
        if cat in direct_lookup:
            val, fpath, label = direct_lookup[cat]
            if val:
                # If select dropdown (e.g. Country), check option equivalence!
                selected_opt = None
                conf = MappingConfidence.EXACT_VERIFIED
                needs_rev = False
                if field.options:
                    selected_opt = self._match_option(field, str(val))
                    if not selected_opt:
                        conf = MappingConfidence.AMBIGUOUS
                        needs_rev = True
                        reviews.append({
                            "field_id": field.id,
                            "review_reason": "option_mismatch",
                            "title": f"Dropdown Option Review: {field.question_text}",
                            "details": f"Could not find exact option matching '{val}'.",
                            "priority": "medium",
                        })
                return {
                    "field_id": field.id,
                    "mapping_type": MappingType.DIRECT_APPLICANT_FIELD,
                    "mapping_confidence": conf,
                    "source_system": "stage21_profile",
                    "source_record_id": f"profile:{profile_id}:{fpath}",
                    "source_version": ver,
                    "selected_option_label": selected_opt.get("label") if selected_opt else None,
                    "selected_option_value": selected_opt.get("value") if selected_opt else None,
                    "redacted_preview": data_redactor.build_safe_preview(str(val), cat == SemanticCategory.PHONE.value),
                    "explanation": f"Mapped directly from verified Stage 21 field '{fpath}'.",
                    "requires_human_review": needs_rev,
                    "requires_sensitive_approval": False,
                    "review_status": "pending" if needs_rev else "approved",
                    "value_ref": {"field_path": fpath},
                }
            else:
                missing_info.append({
                    "field_id": field.id,
                    "question_text": field.question_text or label,
                    "requiredness": field.requiredness,
                    "expected_value_type": "string",
                    "target_applicant_section": "identity_and_contact",
                    "review_priority": "high" if field.requiredness == FieldRequiredness.EXPLICITLY_REQUIRED.value else "low",
                    "suggested_resolution": f"Provide {label} in Stage 21 Applicant Profile.",
                    "workflow_link_path": "/recruitment/profile",
                })
                return {
                    "field_id": field.id,
                    "mapping_type": MappingType.UNKNOWN,
                    "mapping_confidence": MappingConfidence.MISSING,
                    "explanation": f"Verified {label} is missing from Stage 21 profile; never fabricated.",
                    "requires_human_review": field.requiredness == FieldRequiredness.EXPLICITLY_REQUIRED.value,
                    "requires_sensitive_approval": False,
                    "review_status": "pending",
                    "value_ref": {},
                }

        # --- Education Fields (Degree / Graduation Date Conflicts & Enrollment Safety) ---
        if cat == SemanticCategory.EDUCATION.value:
            return self._map_education_field(field, profile_id, ctx, conflicts, missing_info, reviews)

        # --- Experience Duration / Paid Professional vs Academic Skill Safety ---
        if q_meta.get("is_duration_question") or cat == SemanticCategory.SKILLS.value:
            return self._map_experience_or_skill_field(field, q_meta, profile_id, ctx, missing_info, reviews)

        # --- Approved Answer Library Lookup (Stage 24) ---
        ans_match = self._match_approved_answer(field, q_meta, ctx)
        if ans_match:
            return {
                "field_id": field.id,
                "mapping_type": MappingType.APPROVED_ANSWER,
                "mapping_confidence": MappingConfidence.EXACT_VERIFIED,
                "source_system": "stage24_answer_library",
                "source_record_id": ans_match.get("id"),
                "approved_answer_id": ans_match.get("id"),
                "redacted_preview": data_redactor.build_safe_preview(ans_match.get("answer_text"), False),
                "explanation": "Matched approved reusable answer from Stage 24 Answer Library.",
                "requires_human_review": False,
                "requires_sensitive_approval": False,
                "review_status": "approved",
                "value_ref": {"answer_id": ans_match.get("id")},
            }

        # Fallback: Unknown / Unmapped screening question
        missing_info.append({
            "field_id": field.id,
            "question_text": field.question_text or field.field_key,
            "requiredness": field.requiredness,
            "expected_value_type": "text",
            "target_applicant_section": "answer_library",
            "review_priority": "high" if field.requiredness == FieldRequiredness.EXPLICITLY_REQUIRED.value else "low",
            "suggested_resolution": "Draft and approve an answer in Stage 24 Recruitment Writing workspace.",
            "workflow_link_path": "/recruitment/writing",
        })
        return {
            "field_id": field.id,
            "mapping_type": MappingType.UNKNOWN,
            "mapping_confidence": MappingConfidence.MISSING,
            "explanation": "No verified applicant fact or approved Stage 24 answer matches this question.",
            "requires_human_review": field.requiredness == FieldRequiredness.EXPLICITLY_REQUIRED.value,
            "requires_sensitive_approval": False,
            "review_status": "pending",
            "value_ref": {},
        }

    def _map_education_field(
        self,
        field: ApplicationFormFieldModel,
        profile_id: str,
        ctx: dict[str, Any],
        conflicts: list[dict[str, Any]],
        missing_info: list[dict[str, Any]],
        reviews: list[dict[str, Any]],
    ) -> dict[str, Any]:
        edus = ctx.get("educations") or []
        q_lower = (field.question_text or "").lower()

        if not edus:
            missing_info.append({
                "field_id": field.id,
                "question_text": field.question_text,
                "requiredness": field.requiredness,
                "expected_value_type": "education",
                "target_applicant_section": "education",
                "review_priority": "high",
                "suggested_resolution": "Add verified education history in Stage 21 Profile.",
                "workflow_link_path": "/recruitment/profile",
            })
            return {
                "field_id": field.id,
                "mapping_type": MappingType.UNKNOWN,
                "mapping_confidence": MappingConfidence.MISSING,
                "explanation": "No verified education records present in applicant profile.",
                "requires_human_review": True,
                "requires_sensitive_approval": False,
                "review_status": "pending",
                "value_ref": {},
            }

        # Check graduation date conflicts across records or currently enrolled distinction!
        if "graduat" in q_lower or "completion" in q_lower:
            grad_dates = [
                e.get("end_date")
                for e in edus
                if e.get("academic_status") in ("completed", "graduated") and e.get("end_date")
            ]
            if len(set(grad_dates)) > 1:
                conflicts.append({
                    "field_id": field.id,
                    "conflict_type": "conflicting_graduation_dates",
                    "description": f"Conflicting completed graduation dates detected across profile records: {sorted(set(grad_dates))}.",
                    "conflicting_sources": edus,
                })
                reviews.append({
                    "field_id": field.id,
                    "review_reason": "conflicting_facts",
                    "title": "Resolve Conflicting Graduation Dates",
                    "details": f"Multiple distinct graduation dates found: {', '.join(sorted(set(grad_dates)))}.",
                    "priority": "high",
                })
                return {
                    "field_id": field.id,
                    "mapping_type": MappingType.USER_DECISION_REQUIRED,
                    "mapping_confidence": MappingConfidence.CONFLICTED,
                    "explanation": "Conflicting graduation dates detected across education entries; cannot pick arbitrarily.",
                    "requires_human_review": True,
                    "requires_sensitive_approval": False,
                    "review_status": "pending",
                    "value_ref": {},
                }
            if not grad_dates and any(e.get("academic_status") == "currently_enrolled" for e in edus):
                # Never convert expected_completion into completed graduation!
                if "expected" not in q_lower:
                    reviews.append({
                        "field_id": field.id,
                        "review_reason": "enrollment_vs_completed_distinction",
                        "title": "Ongoing Enrollment vs Completed Graduation",
                        "details": "Applicant is currently enrolled; refusing to auto-map expected date as completed graduation.",
                        "priority": "high",
                    })
                    return {
                        "field_id": field.id,
                        "mapping_type": MappingType.USER_DECISION_REQUIRED,
                        "mapping_confidence": MappingConfidence.AMBIGUOUS,
                        "explanation": "Expected graduation date cannot be presented as a completed graduation date.",
                        "requires_human_review": True,
                        "requires_sensitive_approval": False,
                        "review_status": "pending",
                        "value_ref": {},
                    }
            if grad_dates:
                return {
                    "field_id": field.id,
                    "mapping_type": MappingType.DIRECT_APPLICANT_FIELD,
                    "mapping_confidence": MappingConfidence.EXACT_VERIFIED,
                    "source_system": "stage21_profile",
                    "source_record_id": f"edu:{edus[0].get('id', '0')}",
                    "redacted_preview": grad_dates[0],
                    "explanation": "Mapped from verified completed graduation date.",
                    "requires_human_review": False,
                    "requires_sensitive_approval": False,
                    "review_status": "approved",
                    "value_ref": {"field_path": "education[0].end_date"},
                }

        # Degree dropdown / text mapping with option equivalence
        deg = edus[0].get("degree", "")
        if field.options and deg:
            matched_opt, equiv_conf = self._match_degree_option(field, deg)
            if matched_opt:
                needs_rev = equiv_conf != MappingConfidence.EXACT_VERIFIED
                return {
                    "field_id": field.id,
                    "mapping_type": MappingType.DIRECT_APPLICANT_FIELD,
                    "mapping_confidence": equiv_conf,
                    "source_system": "stage21_profile",
                    "source_record_id": f"edu:{edus[0].get('id', '0')}",
                    "selected_option_label": matched_opt.get("label"),
                    "selected_option_value": matched_opt.get("value"),
                    "redacted_preview": f"{deg} -> {matched_opt.get('label')}",
                    "explanation": "Degree mapped using verified option equivalence.",
                    "requires_human_review": needs_rev,
                    "requires_sensitive_approval": False,
                    "review_status": "pending" if needs_rev else "approved",
                    "value_ref": {"field_path": "education[0].degree"},
                }

        val = deg or edus[0].get("institution")
        return {
            "field_id": field.id,
            "mapping_type": MappingType.DIRECT_APPLICANT_FIELD,
            "mapping_confidence": MappingConfidence.EXACT_VERIFIED if val else MappingConfidence.MISSING,
            "source_system": "stage21_profile",
            "source_record_id": f"edu:{edus[0].get('id', '0')}",
            "redacted_preview": str(val),
            "explanation": "Mapped from Stage 21 education record.",
            "requires_human_review": False,
            "requires_sensitive_approval": False,
            "review_status": "approved",
            "value_ref": {"field_path": "education[0]"},
        }

    def _map_experience_or_skill_field(
        self,
        field: ApplicationFormFieldModel,
        q_meta: dict[str, Any],
        profile_id: str,
        ctx: dict[str, Any],
        missing_info: list[dict[str, Any]],
        reviews: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Distinguishes paid professional employment from academic projects cleanly."""
        q_lower = (field.question_text or "").lower()
        employments = ctx.get("employments") or []
        paid_employments = [
            e for e in employments
            if str(e.get("employment_type", "")).lower() in ("full_time", "part_time", "contract", "internship", "freelance")
        ]

        # Extract target technology mentioned if any
        target_tech = None
        for tech in ("python", "rust", "java", "typescript", "javascript", "go", "c++", "sql", "react", "fastapi"):
            if re.search(rf"\b{re.escape(tech)}\b", q_lower):
                target_tech = tech
                break

        requires_paid_professional = (
            q_meta.get("experience_context") == "paid_professional"
            or "paid" in q_lower
            or "professional" in q_lower
        )

        # Filter paid employments using target_tech if a specific technology is requested
        matching_paid = paid_employments
        if target_tech:
            matching_paid = [
                e for e in paid_employments
                if target_tech in " ".join([
                    e.get("title", ""),
                    e.get("description", ""),
                    " ".join(e.get("skills_used", [])),
                ]).lower()
            ]

        if requires_paid_professional and not matching_paid:
            has_academic = any(
                target_tech in " ".join([p.get("title", ""), " ".join(p.get("skills", []))]).lower()
                for p in (ctx.get("academic_projects") or [])
            ) if target_tech else bool(ctx.get("academic_projects"))

            detail = (
                f"Applicant has academic/personal project background in '{target_tech or 'software'}' "
                "but zero verified paid professional employment matching the question qualifier. "
                "Refusing to substitute academic history as paid professional experience."
                if has_academic
                else "No verified paid professional employment found matching this experience requirement."
            )
            reviews.append({
                "field_id": field.id,
                "review_reason": "experience_context_mismatch",
                "title": f"Paid Professional Experience Unverified: {field.question_text[:60]}",
                "details": detail,
                "priority": "high",
            })
            return {
                "field_id": field.id,
                "mapping_type": MappingType.UNSUPPORTED,
                "mapping_confidence": MappingConfidence.MISSING,
                "explanation": detail,
                "requires_human_review": True,
                "requires_sensitive_approval": False,
                "review_status": "pending",
                "value_ref": {"academic_only": has_academic, "paid_professional_years": 0},
            }

        # Calculate non-overlapping duration accurately (in years, without rounding up!)
        total_months = self._compute_non_overlapping_months(matching_paid)
        years = round(total_months / 12.0, 1)
        return {
            "field_id": field.id,
            "mapping_type": MappingType.DERIVED_DETERMINISTIC_VALUE,
            "mapping_confidence": MappingConfidence.EXACT_VERIFIED,
            "source_system": "stage21_employments",
            "source_record_id": f"exp:{profile_id}",
            "redacted_preview": f"{years} years ({total_months} months verified)",
            "explanation": "Computed from non-overlapping Stage 21 verified employment intervals without upward rounding.",
            "requires_human_review": False,
            "requires_sensitive_approval": False,
            "review_status": "approved",
            "value_ref": {"years": years, "months": total_months},
        }

    def _compute_non_overlapping_months(self, employments: list[dict[str, Any]]) -> int:
        intervals: list[tuple[int, int]] = []
        now = datetime.now()
        cur_ym = now.year * 12 + now.month
        for e in employments:
            s_str = str(e.get("start_date") or "")
            e_str = str(e.get("end_date") or "")
            s_ym = self._parse_ym(s_str)
            if s_ym is None:
                # fallback default duration if structured explicitly
                dur_yrs = e.get("years")
                if dur_yrs:
                    intervals.append((cur_ym - int(float(dur_yrs) * 12), cur_ym))
                continue
            e_ym = cur_ym if e.get("is_current") or not e_str else (self._parse_ym(e_str) or cur_ym)
            if e_ym >= s_ym:
                intervals.append((s_ym, e_ym))

        if not intervals:
            return 0
        intervals.sort()
        merged: list[list[int]] = [[intervals[0][0], intervals[0][1]]]
        for s, e in intervals[1:]:
            if s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        return sum(max(1, end - start) for start, end in merged)

    @staticmethod
    def _parse_ym(raw: str) -> Optional[int]:
        m = re.match(r"^\s*(\d{4})(?:-(\d{1,2}))?", raw or "")
        if not m:
            return None
        yr = int(m.group(1))
        mo = int(m.group(2)) if m.group(2) else 1
        return yr * 12 + max(1, min(12, mo))

    def _match_option(self, field: ApplicationFormFieldModel, target: str) -> Optional[dict[str, Any]]:
        t = target.strip().lower()
        for opt in field.options or []:
            if opt.is_disabled:
                continue
            lbl = (opt.option_label or "").strip().lower()
            val = (opt.option_value or "").strip().lower()
            if lbl == t or val == t:
                return {"label": opt.option_label, "value": opt.option_value}
        for opt in field.options or []:
            if opt.is_disabled:
                continue
            lbl = (opt.option_label or "").strip().lower()
            if t in lbl or lbl in t:
                return {"label": opt.option_label, "value": opt.option_value}
        return None

    def _match_degree_option(
        self, field: ApplicationFormFieldModel, degree_text: str
    ) -> tuple[Optional[dict[str, Any]], MappingConfidence]:
        d_lower = degree_text.lower()
        exact = self._match_option(field, degree_text)
        if exact:
            return exact, MappingConfidence.EXACT_VERIFIED

        canonical_tier = None
        for tier, aliases in self.DEGREE_EQUIVALENTS.items():
            if any(a in d_lower for a in aliases):
                canonical_tier = tier
                break

        if canonical_tier:
            for opt in field.options or []:
                lbl = (opt.option_label or "").lower()
                if any(a in lbl for a in self.DEGREE_EQUIVALENTS[canonical_tier]):
                    return {"label": opt.option_label, "value": opt.option_value}, MappingConfidence.VALIDATED_EQUIVALENT

        return None, MappingConfidence.AMBIGUOUS

    def _match_approved_answer(
        self,
        field: ApplicationFormFieldModel,
        q_meta: dict[str, Any],
        ctx: dict[str, Any],
    ) -> Optional[dict[str, Any]]:
        if not q_meta.get("reusable_match_eligible", True):
            return None

        q_lower = (field.question_text or "").lower().strip()
        if not q_lower:
            return None

        for ans in ctx.get("approved_answers", []) or []:
            if str(ans.get("state", "")).lower() not in ("approved", "available_confirmed", "available_evidence_supported"):
                continue
            if ans.get("requires_attestation") or ans.get("is_sensitive"):
                continue
            pattern = (ans.get("question_text") or ans.get("normalized_question") or "").lower().strip()
            if pattern and (pattern == q_lower or (len(pattern) > 12 and pattern in q_lower)):
                return ans
        return None


applicant_data_mapping_engine = ApplicantDataMappingEngine()
