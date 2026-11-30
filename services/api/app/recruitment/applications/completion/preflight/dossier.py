"""Stage 31 Intent and Dossier Binding & Revalidation (Stage 33 Preflight)."""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApplicationDossierModel, ApplicationIntentModel
from app.recruitment.applications.completion.errors import (
    AuthorizationBlockedError,
    SessionOwnershipError,
)
from app.recruitment.applications.form_intelligence.mapping.applicant_fields import (
    applicant_data_mapping_engine,
)
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.applications.preparation.intake.job_resolver import canonical_job_resolver
from app.recruitment.applications.preparation.intake.policy_resolver import policy_resolver
from app.recruitment.applications.preparation.intents.registry import intent_registry

logger = logging.getLogger("autonom.recruitment.applications.completion.preflight.dossier")


class CompletionDossierResolver:
    """Loads & validates immutable Stage 31 intent, dossier, canonical job, and applicant snapshot."""

    async def resolve_and_validate(
        self,
        session: AsyncSession,
        intent_id: str,
        actor_id: str,
        dossier_id: Optional[str] = None,
        override_profile: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        intent: Optional[ApplicationIntentModel] = await intent_registry.get_by_id(session, intent_id)
        if not intent:
            raise AuthorizationBlockedError(f"Stage 31 application intent '{intent_id}' not found.")

        if intent.status in ("cancelled", "rejected", "archived", "abandoned"):
            raise AuthorizationBlockedError(
                f"Application intent '{intent_id}' is in terminal state '{intent.status}' and cannot complete forms."
            )

        # Ownership enforcement
        if actor_id not in ("system", "admin", "supervisor") and intent.owner_id:
            allowed_owners = {intent.owner_id}
            if intent.owner_id == "default_user":
                allowed_owners.add("autonom-desktop-local")
            if actor_id not in allowed_owners:
                raise SessionOwnershipError(
                    f"Cross-profile access denied: actor '{actor_id}' does not own intent '{intent_id}'."
                )

        # Resolve canonical job & verify availability + Stage 25 policy compliance
        job_data = await canonical_job_resolver.resolve_job(session, intent.canonical_job_id)
        if str(job_data.get("status", "active")).lower() in ("closed", "expired", "unavailable", "archived"):
            raise AuthorizationBlockedError(
                f"Canonical job '{intent.canonical_job_id}' is no longer open/available."
            )

        company_name = job_data.get("company_name") or ""
        is_allowed, block_reason = await policy_resolver.check_policy(
            session=session,
            company_name=company_name,
            job_data=job_data,
            strategy_id=intent.career_strategy_id,
        )
        if not is_allowed:
            raise AuthorizationBlockedError(
                f"Stage 25 policy blocks completion for '{company_name}': {block_reason}"
            )

        # Resolve Stage 31 Dossier (rebuild/refresh if stale, or bind requested version)
        target_dossier_id = dossier_id or intent.active_dossier_id
        dossier: Optional[ApplicationDossierModel] = None
        if target_dossier_id:
            dossier = await dossier_builder.get_by_id(session, target_dossier_id)
            if dossier and dossier.intent_id != intent.id:
                raise SessionOwnershipError(
                    f"Dossier '{target_dossier_id}' does not belong to intent '{intent.id}'."
                )

        if not dossier:
            dossier = await dossier_builder.build_dossier(session, intent, actor=actor_id)
        elif dossier.is_stale or dossier.status == "stale":
            # Stale dossiers must be refreshed before executing external mutations
            dossier = await dossier_builder.build_dossier(session, intent, actor=actor_id)

        applicant_ctx = applicant_data_mapping_engine.load_applicant_context(
            applicant_profile_id=intent.applicant_profile_id,
            dossier=dossier,
            override_profile=override_profile,
        )
        if override_profile and override_profile.get("approved_answers"):
            applicant_ctx["approved_answers"] = list(override_profile["approved_answers"])

        # Index approved documents (explicit override resumes first, then dossier manifest, then profile fallback)
        approved_documents: list[dict[str, Any]] = []
        override_resumes = (override_profile or {}).get("resumes")
        if override_resumes:
            for r in override_resumes:
                approved_documents.append({
                    "applicant_profile_id": intent.applicant_profile_id,
                    "intent_id": intent.id,
                    **r,
                    "document_type": r.get("document_type", "resume"),
                })
        elif dossier and getattr(dossier, "document_manifest", None):
            for item in getattr(dossier.document_manifest, "items", []) or []:
                approved_documents.append({
                    "id": item.id,
                    "document_type": item.document_type,
                    "artifact_id": item.artifact_id,
                    "artifact_version": item.artifact_version or "v1",
                    "artifact_path": item.artifact_path,
                    "filename": item.filename,
                    "format": item.format,
                    "content_hash": item.content_hash,
                    "file_size_bytes": item.file_size_bytes,
                    "approval_state": item.approval_state,
                    "applicant_profile_id": intent.applicant_profile_id,
                    "intent_id": intent.id,
                })

        # Fallback: also inspect Stage 23 resumes on profile if manifest has approved local resumes
        if not approved_documents and applicant_ctx.get("resumes"):
            for r in applicant_ctx["resumes"]:
                approved_documents.append({
                    "applicant_profile_id": intent.applicant_profile_id,
                    "intent_id": intent.id,
                    **r,
                    "document_type": r.get("document_type", "resume"),
                })

        return {
            "intent": intent,
            "dossier": dossier,
            "dossier_version": dossier.version_number if dossier else 1,
            "job_data": job_data,
            "applicant_context": applicant_ctx,
            "approved_documents": approved_documents,
            "policy_version": str(job_data.get("policy_version") or "v1"),
        }


completion_dossier_resolver = CompletionDossierResolver()
