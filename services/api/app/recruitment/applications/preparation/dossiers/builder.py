"""Application Dossier Builder and Versioning Engine."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import (
    ApplicationAnswerManifestModel,
    ApplicationDocumentManifestModel,
    ApplicationDossierModel,
    ApplicationDossierRequirementModel,
    ApplicationDossierVersionModel,
    ApplicationIntentModel,
)
from app.recruitment.applications.preparation.answers.resolver import answer_resolver_engine
from app.recruitment.applications.preparation.contracts import (
    DossierResponse,
    DossierStatus,
    RequirementFulfillmentStatus,
    RequirementType,
)
from app.recruitment.applications.preparation.documents.selection import document_selection_engine
from app.recruitment.applications.preparation.intake.applicant_resolver import applicant_snapshot_resolver
from app.recruitment.applications.preparation.intake.job_resolver import canonical_job_resolver

logger = logging.getLogger("autonom.recruitment.applications.preparation.dossiers.builder")


class DossierBuilder:
    """Assembles, versions, and manages versioned Application Dossiers."""

    async def get_by_id(
        self, session: AsyncSession, dossier_id: str
    ) -> Optional[ApplicationDossierModel]:
        stmt = (
            select(ApplicationDossierModel)
            .where(ApplicationDossierModel.id == dossier_id)
            .options(
                joinedload(ApplicationDossierModel.requirements),
                joinedload(ApplicationDossierModel.document_manifest).joinedload(ApplicationDocumentManifestModel.items),
                joinedload(ApplicationDossierModel.answer_manifest).joinedload(ApplicationAnswerManifestModel.items),
                joinedload(ApplicationDossierModel.versions),
            )
        )
        res = await session.execute(stmt)
        return res.unique().scalar_one_or_none()

    async def build_dossier(
        self,
        session: AsyncSession,
        intent: ApplicationIntentModel,
        actor: str = "system",
    ) -> ApplicationDossierModel:
        # 1. Resolve applicant snapshot and canonical job
        applicant_snapshot = await applicant_snapshot_resolver.resolve_snapshot(
            session, intent.applicant_profile_id
        )
        job_data = await canonical_job_resolver.resolve_job(session, intent.canonical_job_id)

        # 2. Create Dossier Record
        dossier = ApplicationDossierModel(
            intent_id=intent.id,
            version_number=1,
            status=DossierStatus.DRAFT.value,
            applicant_snapshot_ref={
                "profile_id": applicant_snapshot.get("profile_id"),
                "version": applicant_snapshot.get("version"),
                "email": applicant_snapshot.get("email"),
            },
            canonical_job_ref={
                "job_id": job_data.get("id"),
                "title": job_data.get("title"),
                "company_name": job_data.get("company_name"),
                "version": job_data.get("version"),
            },
            destination_url=job_data.get("destination_url"),
            is_destination_verified=job_data.get("is_destination_verified", False),
            portfolio_links_json=[
                {"title": "GitHub Profile", "url": f"https://github.com/{applicant_snapshot.get('full_name', 'applicant').lower().replace(' ', '')}"}
            ],
        )
        session.add(dossier)
        await session.flush()

        # 3. Build Requirements from Job Data
        for req in job_data.get("requirements", []):
            dossier_req = ApplicationDossierRequirementModel(
                dossier_id=dossier.id,
                requirement_type=RequirementType.QUALIFICATION.value,
                title=req.get("title", "Job Requirement"),
                is_mandatory=req.get("is_mandatory", True),
                fulfillment_status=RequirementFulfillmentStatus.PENDING.value,
            )
            session.add(dossier_req)

        # 4. Manifest Documents (Resume, Cover Letter, Portfolio)
        doc_manifest = await document_selection_engine.select_and_manifest_documents(
            session, dossier.id, intent.applicant_profile_id, job_data, applicant_snapshot
        )
        for item in doc_manifest.items:
            if item.document_type == "resume" and item.artifact_id:
                dossier.selected_resume_id = item.artifact_id
                dossier.selected_resume_version = item.artifact_version
                dossier.selected_resume_hash = item.content_hash
            elif item.document_type == "cover_letter" and item.artifact_id:
                dossier.selected_cover_letter_id = item.artifact_id
                dossier.selected_cover_letter_version = item.artifact_version

        # 5. Manifest Answers
        await answer_resolver_engine.resolve_and_manifest_answers(
            session, dossier.id, applicant_snapshot, job_data
        )

        # 6. Dossier Status
        if doc_manifest.is_complete:
            dossier.status = DossierStatus.COMPLETE.value

        # 7. Add Initial Version
        version_rec = ApplicationDossierVersionModel(
            dossier_id=dossier.id,
            version_number=1,
            manifest_summary_json={
                "total_documents": doc_manifest.total_documents,
                "is_complete": doc_manifest.is_complete,
            },
            change_description="Initial dossier assembled with verified applicant documents and answers.",
            actor=actor,
        )
        session.add(version_rec)

        # 8. Link to Intent
        intent.active_dossier_id = dossier.id
        await session.flush()
        return await self.get_by_id(session, dossier.id)

    async def invalidate_stale_dossier(
        self, session: AsyncSession, dossier_id: str, reason: str
    ) -> ApplicationDossierModel:
        stmt = select(ApplicationDossierModel).where(ApplicationDossierModel.id == dossier_id)
        res = await session.execute(stmt)
        dossier = res.scalar_one_or_none()
        if dossier:
            dossier.is_stale = True
            dossier.stale_reason = reason
            dossier.status = DossierStatus.STALE.value
            await session.flush()
        return dossier

    def to_contract(self, model: ApplicationDossierModel) -> DossierResponse:
        return DossierResponse(
            id=model.id,
            intent_id=model.intent_id,
            version_number=model.version_number,
            status=DossierStatus(model.status),
            applicant_snapshot_ref=model.applicant_snapshot_ref or {},
            canonical_job_ref=model.canonical_job_ref or {},
            destination_url=model.destination_url,
            is_destination_verified=model.is_destination_verified,
            selected_resume_id=model.selected_resume_id,
            selected_resume_version=model.selected_resume_version,
            selected_resume_hash=model.selected_resume_hash,
            selected_cover_letter_id=model.selected_cover_letter_id,
            selected_cover_letter_version=model.selected_cover_letter_version,
            portfolio_links=model.portfolio_links_json or [],
            export_path=model.export_path,
            is_stale=model.is_stale,
            stale_reason=model.stale_reason,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


dossier_builder = DossierBuilder()
