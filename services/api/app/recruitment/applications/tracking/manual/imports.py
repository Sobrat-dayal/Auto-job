"""Deterministic CSV and JSON historical application import with preview, validation, and duplicate guard."""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    RecruitmentApplicationTrackingRecordModel,
    TrackingImportBatchModel,
    TrackingImportRowModel,
)
from app.events.models import EventType
from app.recruitment.applications.tracking.contracts import (
    ApplicationOutcome,
    EmployerRecruitmentStage,
    ImportConfirmRequest,
    ImportPreviewRequest,
    ManualTrackingRecordCreateRequest,
    OperationalState,
    TrackingOrigin,
)
from app.recruitment.applications.tracking.errors import TrackingNotFoundError, TrackingValidationError
from app.recruitment.applications.tracking.events.ledger import tracking_event_ledger
from app.recruitment.applications.tracking.manual.updates import manual_tracking_manager
from app.recruitment.applications.tracking.states.normalization import normalize_external_status_label


class TrackingImportManager:
    """Two-step safe importer for user-provided CSV and JSON application logs."""

    def _parse_rows(self, source_format: str, content: str) -> list[dict[str, Any]]:
        fmt = source_format.strip().lower()
        if fmt == "json":
            try:
                parsed = json.loads(content)
            except json.JSONDecodeError as exc:
                raise TrackingValidationError(f"Malformed JSON import payload: {exc}") from exc
            if isinstance(parsed, dict) and isinstance(parsed.get("items"), list):
                return [dict(x) for x in parsed["items"] if isinstance(x, dict)]
            if isinstance(parsed, list):
                return [dict(x) for x in parsed if isinstance(x, dict)]
            raise TrackingValidationError("JSON import must be a list of application objects or {'items': [...]}.")
        if fmt == "csv":
            reader = csv.DictReader(io.StringIO(content.strip()))
            if not reader.fieldnames:
                raise TrackingValidationError("CSV import has no header row.")
            return [dict(row) for row in reader]
        raise TrackingValidationError(f"Unsupported import format '{source_format}'. Expected 'csv' or 'json'.")

    def _parse_optional_dt(self, val: Any) -> tuple[Optional[datetime], Optional[str]]:
        if val is None or str(val).strip() == "":
            return None, None
        raw = str(val).strip()
        for candidate in (raw, raw.replace("Z", "+00:00")):
            try:
                dt = datetime.fromisoformat(candidate)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=UTC)
                return dt, None
            except ValueError:
                pass
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(raw, fmt).replace(tzinfo=UTC), None
            except ValueError:
                pass
        return None, f"Invalid or ambiguous date format: '{raw}'"

    async def preview_import(self, session: AsyncSession, req: ImportPreviewRequest) -> dict[str, Any]:
        raw_rows = self._parse_rows(req.source_format, req.content)
        batch = TrackingImportBatchModel(
            applicant_profile_id=req.applicant_profile_id,
            source_format=req.source_format.lower(),
            source_name=req.source_name,
            status="previewed",
            total_rows=len(raw_rows),
        )
        session.add(batch)
        await session.flush()

        # Load existing active records for duplicate matching
        existing_rows = list(
            (
                await session.execute(
                    select(RecruitmentApplicationTrackingRecordModel).where(
                        RecruitmentApplicationTrackingRecordModel.applicant_profile_id == req.applicant_profile_id,
                        RecruitmentApplicationTrackingRecordModel.is_duplicate_superseded.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        existing_index = {
            (r.employer_name.strip().lower(), r.job_title.strip().lower()): r.id for r in existing_rows
        }
        existing_app_ids = {
            r.employer_application_id.strip().lower(): r.id
            for r in existing_rows
            if r.employer_application_id
        }

        seen_in_batch: set[tuple[str, str]] = set()
        valid_count = 0
        dup_count = 0
        invalid_count = 0
        preview_rows: list[dict[str, Any]] = []

        for idx, raw in enumerate(raw_rows):
            employer = str(raw.get("employer_name") or raw.get("company") or "").strip()
            title = str(raw.get("job_title") or raw.get("title") or "").strip()
            raw_status = str(raw.get("status") or raw.get("stage") or "").strip()
            ext_id = str(raw.get("employer_application_id") or raw.get("confirmation_id") or "").strip() or None
            sub_dt, dt_err = self._parse_optional_dt(raw.get("submitted_at") or raw.get("applied_date"))

            errors: list[str] = []
            warnings: list[str] = []
            if not employer:
                errors.append("Missing employer_name/company")
            if not title:
                errors.append("Missing job_title/title")
            if dt_err:
                errors.append(dt_err)

            mapped_stage, mapped_outcome = normalize_external_status_label(raw_status)
            if raw_status and not mapped_stage and not mapped_outcome:
                warnings.append(f"Unrecognized status '{raw_status}'; kept honest NotYetKnown/Undecided.")

            key = (employer.lower(), title.lower())
            matched_id = None
            if ext_id and ext_id.lower() in existing_app_ids:
                matched_id = existing_app_ids[ext_id.lower()]
            elif key in existing_index:
                matched_id = existing_index[key]

            if errors:
                v_status = "invalid"
                invalid_count += 1
            elif matched_id or key in seen_in_batch:
                v_status = "duplicate"
                dup_count += 1
            else:
                v_status = "valid"
                valid_count += 1
                seen_in_batch.add(key)

            norm_payload = {
                "employer_name": employer,
                "job_title": title,
                "employer_stage": (mapped_stage or EmployerRecruitmentStage.APPLICATION_RECEIVED).value,
                "application_outcome": (mapped_outcome or ApplicationOutcome.UNDECIDED).value,
                "submitted_at": sub_dt.isoformat() if sub_dt else None,
                "portal_id": str(raw.get("portal_id") or "manual_external"),
                "source_platform": str(raw.get("source_platform") or "imported_log"),
                "employer_application_id": ext_id,
                "job_listing_url": raw.get("job_listing_url") or raw.get("url"),
                "notes": raw.get("notes"),
            }

            row_model = TrackingImportRowModel(
                batch_id=batch.id,
                row_index=idx,
                raw_payload_json=raw,
                normalized_payload_json=norm_payload,
                validation_status=v_status,
                matched_existing_record_id=matched_id,
                errors_json=errors,
                warnings_json=warnings,
            )
            session.add(row_model)
            preview_rows.append(
                {
                    "row_index": idx,
                    "validation_status": v_status,
                    "matched_existing_record_id": matched_id,
                    "errors": errors,
                    "warnings": warnings,
                    "normalized": norm_payload,
                }
            )

        batch.valid_rows = valid_count
        batch.duplicate_rows = dup_count
        batch.invalid_rows = invalid_count
        await session.flush()

        await tracking_event_ledger.publish_bus_event(
            EventType.RECRUITMENT_TRACKING_IMPORT_PREVIEWED,
            {
                "batch_id": batch.id,
                "total_rows": batch.total_rows,
                "valid_rows": valid_count,
                "duplicate_rows": dup_count,
                "invalid_rows": invalid_count,
            },
        )
        return {
            "batch_id": batch.id,
            "status": batch.status,
            "total_rows": batch.total_rows,
            "valid_rows": valid_count,
            "duplicate_rows": dup_count,
            "invalid_rows": invalid_count,
            "rows": preview_rows,
        }

    async def confirm_import(
        self,
        session: AsyncSession,
        batch_id: str,
        req: ImportConfirmRequest,
    ) -> dict[str, Any]:
        batch = await session.get(TrackingImportBatchModel, batch_id)
        if not batch:
            raise TrackingNotFoundError(f"Import batch '{batch_id}' not found.")
        if batch.status == "confirmed":
            return {
                "batch_id": batch.id,
                "status": batch.status,
                "imported_count": batch.imported_count,
                "already_confirmed": True,
            }

        rows = list(
            (
                await session.execute(
                    select(TrackingImportRowModel)
                    .where(TrackingImportRowModel.batch_id == batch_id)
                    .order_by(TrackingImportRowModel.row_index.asc())
                )
            )
            .scalars()
            .all()
        )

        imported = 0
        created_ids: list[str] = []
        for row in rows:
            if row.validation_status == "invalid" and req.skip_invalid:
                continue
            if row.validation_status == "duplicate" and req.skip_duplicates:
                continue
            if row.validation_status == "invalid" and not req.skip_invalid:
                raise TrackingValidationError(f"Row {row.row_index} has validation errors: {row.errors_json}")

            norm = row.normalized_payload_json or {}
            sub_dt = datetime.fromisoformat(norm["submitted_at"]) if norm.get("submitted_at") else None
            create_req = ManualTrackingRecordCreateRequest(
                applicant_profile_id=batch.applicant_profile_id,
                employer_name=norm["employer_name"],
                job_title=norm["job_title"],
                portal_id=norm.get("portal_id") or "manual_external",
                source_platform=norm.get("source_platform") or "imported_log",
                employer_application_id=norm.get("employer_application_id"),
                job_listing_url=norm.get("job_listing_url"),
                operational_state=OperationalState.SUBMITTED_CONFIRMED,
                employer_stage=EmployerRecruitmentStage(norm.get("employer_stage", "application_received")),
                application_outcome=ApplicationOutcome(norm.get("application_outcome", "undecided")),
                submitted_at=sub_dt,
                notes=norm.get("notes"),
            )
            rec = await manual_tracking_manager.create_manual_record(
                session, create_req, origin=TrackingOrigin.IMPORTED_RECORD
            )
            row.created_record_id = rec.id
            created_ids.append(rec.id)
            imported += 1

        batch.status = "confirmed"
        batch.imported_count = imported
        batch.confirmed_at = datetime.now(UTC)
        await session.flush()

        await tracking_event_ledger.publish_bus_event(
            EventType.RECRUITMENT_TRACKING_IMPORT_CONFIRMED,
            {"batch_id": batch.id, "imported_count": imported},
        )
        return {
            "batch_id": batch.id,
            "status": batch.status,
            "imported_count": imported,
            "created_record_ids": created_ids,
        }


tracking_import_manager = TrackingImportManager()
