"""Secure local dossier package export engine."""

from __future__ import annotations

import json
import os
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApplicationDossierModel


class DossierExporter:
    """Exports structured dossier manifest and approved documents to local artifact directory."""

    EXPORT_BASE_DIR = "storage/exports/dossiers"

    async def export_dossier(
        self, session: AsyncSession, dossier: ApplicationDossierModel
    ) -> str:
        out_dir = os.path.join(self.EXPORT_BASE_DIR, dossier.id)
        os.makedirs(out_dir, exist_ok=True)

        manifest_data = {
            "dossier_id": dossier.id,
            "intent_id": dossier.intent_id,
            "version": dossier.version_number,
            "status": dossier.status,
            "job": dossier.canonical_job_ref,
            "applicant": dossier.applicant_snapshot_ref,
            "destination_url": dossier.destination_url,
            "is_destination_verified": dossier.is_destination_verified,
            "selected_resume": {
                "id": dossier.selected_resume_id,
                "version": dossier.selected_resume_version,
                "hash": dossier.selected_resume_hash,
            },
            "selected_cover_letter": {
                "id": dossier.selected_cover_letter_id,
                "version": dossier.selected_cover_letter_version,
            },
            "exported_at": str(dossier.updated_at),
        }

        manifest_path = os.path.join(out_dir, "manifest.json")
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest_data, f, indent=2)

        dossier.export_path = manifest_path
        await session.flush()
        return manifest_path


dossier_exporter = DossierExporter()
