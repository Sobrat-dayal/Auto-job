"""Stage 32 Form Schema, Locators, and Mapping Resolution (Stage 33 Preflight)."""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationFormInspectionModel,
    ApplicationFormSnapshotModel,
)
from app.recruitment.applications.completion.errors import CompletionError
from app.recruitment.applications.form_intelligence.contracts import (
    FieldMappingSchema,
    FormReadinessReportSchema,
    FormSnapshotSchema,
    SensitiveQuestionSchema,
)
from app.recruitment.applications.form_intelligence.service import form_intelligence_service

logger = logging.getLogger("autonom.recruitment.applications.completion.preflight.form_schema")


class CompletionFormSchemaResolver:
    """Resolves Stage 32 form snapshot, field schemas, locators, sensitive flags, and mappings."""

    async def resolve_form_bundle(
        self,
        session: AsyncSession,
        intent_id: str,
        form_snapshot_id: Optional[str] = None,
    ) -> dict:
        target_snapshot_id = form_snapshot_id
        if not target_snapshot_id:
            stmt = (
                select(ApplicationFormSnapshotModel)
                .where(ApplicationFormSnapshotModel.intent_id == intent_id)
                .order_by(desc(ApplicationFormSnapshotModel.version_number))
                .limit(1)
            )
            snap_row = (await session.execute(stmt)).scalar_one_or_none()
            if not snap_row:
                raise CompletionError(
                    f"No Stage 32 form snapshot found for intent '{intent_id}'. Inspect form first."
                )
            target_snapshot_id = snap_row.id

        snapshot: FormSnapshotSchema = await form_intelligence_service.get_form_snapshot(
            session, target_snapshot_id
        )
        mappings: list[FieldMappingSchema] = await form_intelligence_service.get_form_mappings(
            session, target_snapshot_id
        )
        sensitive: list[SensitiveQuestionSchema] = await form_intelligence_service.get_sensitive_questions(
            session, target_snapshot_id
        )
        readiness: Optional[FormReadinessReportSchema] = await form_intelligence_service.get_readiness_report(
            session, target_snapshot_id
        )

        # Fetch latest inspection record metadata
        insp = (
            await session.execute(
                select(ApplicationFormInspectionModel).where(
                    ApplicationFormInspectionModel.id == snapshot.inspection_id
                )
            )
        ).scalar_one_or_none()

        mapping_by_field_id = {m.field_id: m for m in mappings}
        sensitive_by_field_id = {s.field_id: s for s in sensitive}

        return {
            "snapshot": snapshot,
            "inspection": insp,
            "mappings": mappings,
            "mapping_by_field_id": mapping_by_field_id,
            "sensitive_questions": sensitive,
            "sensitive_by_field_id": sensitive_by_field_id,
            "readiness": readiness,
        }


completion_form_schema_resolver = CompletionFormSchemaResolver()
