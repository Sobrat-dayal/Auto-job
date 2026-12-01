"""Typed Stage 35 Application Tracking Capabilities for the Multi-Agent Orchestrator."""

from __future__ import annotations

from typing import Any

from app.orchestration.capabilities.base import BaseCapability
from app.orchestration.contracts import VerificationPolicy
from app.recruitment.applications.tracking.contracts import (
    DuplicateResolutionRequest,
    FollowUpActionRequest,
    ImportConfirmRequest,
    ImportPreviewRequest,
    ManualStatusUpdateRequest,
    PortalStatusCheckRequest,
)
from app.recruitment.applications.tracking.service import application_tracking_service


class _TrackingCapabilityBase(BaseCapability):
    requires_ai = False
    is_deterministic = True
    default_verification_policy = VerificationPolicy.SCHEMA_VALIDATION
    timeout_seconds = 90
    idempotent = True

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"applicant_profile_id": {"type": "string"}}}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object"}


def _clean_opt(val: Any) -> Any:
    if isinstance(val, str) and val.startswith("{{"):
        return None
    return val


class TrackingSyncSubmissionsCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.sync_submissions"
    name = "Sync Stage 34 Submissions to Tracking"
    description = "Ingest Stage 34 confirmed and uncertain submission handoffs into Stage 35 tracking idempotently."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        return await application_tracking_service.sync_stage34_submissions(
            applicant_profile_id=_clean_opt(input_data.get("applicant_profile_id"))
        )


class TrackingCheckPortalStatusCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.check_portal_status"
    name = "Check Portal Application Status (Read-Only)"
    description = "Perform read-only ATS/portal status checks honoring auth, MFA, CAPTCHA, and HTTP 429 rate limits."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        cleaned = {
            k: _clean_opt(v)
            for k, v in input_data.items()
            if k in {"tracking_record_ids", "raw_portal_payloads", "dry_run"} and _clean_opt(v) is not None
        }
        req = PortalStatusCheckRequest(**cleaned)
        return await application_tracking_service.check_portal_statuses(
            req, applicant_profile_id=_clean_opt(input_data.get("applicant_profile_id"))
        )


class TrackingScanDuplicatesCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.scan_duplicates"
    name = "Scan Duplicate Application Records"
    description = "Detect suspected duplicate applications across Stage 27 aliases and portal receipts."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        items = await application_tracking_service.scan_duplicates(
            applicant_profile_id=_clean_opt(input_data.get("applicant_profile_id"))
        )
        return {"duplicates": items, "count": len(items)}


class TrackingRefreshAttentionCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.refresh_attention_queue"
    name = "Refresh Needs-Attention Queue"
    description = "Identify uncertain submissions, status conflicts, expiring deadlines, and stale applications."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        items = await application_tracking_service.list_attention_items(
            status="open", applicant_profile_id=_clean_opt(input_data.get("applicant_profile_id"))
        )
        return {"attention_items": items, "open_count": len(items)}


class TrackingRefreshFollowUpsCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.refresh_follow_ups"
    name = "Evaluate Follow-Up Queue"
    description = "Compute follow-up eligibility respecting Do-Not-Contact, rejections, withdrawals, and cooldowns without sending."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        items = await application_tracking_service.list_follow_ups(
            applicant_profile_id=_clean_opt(input_data.get("applicant_profile_id"))
        )
        return {"follow_ups": items, "count": len(items)}


class TrackingGetAnalyticsCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.get_analytics"
    name = "Compute Recruitment Funnel & Analytics"
    description = "Calculate honest, logical-grain recruitment conversion metrics, cohorts, and productivity stats."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        return await application_tracking_service.get_analytics_funnel(
            applicant_profile_id=_clean_opt(input_data.get("applicant_profile_id"))
        )


class TrackingRebuildProjectionCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.rebuild_projection"
    name = "Rebuild Event-Sourced Tracking Projection"
    description = "Replay immutable tracking events and corrections to reconstruct materialized state."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        return await application_tracking_service.rebuild_projection(str(input_data["tracking_record_id"]))


class TrackingManualUpdateCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.update_status_manual"
    name = "Record Manual Application Status Update"
    description = "Apply an audited UserReported / UserConfirmed tracking status update."
    idempotent = False

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        rec_id = str(input_data["tracking_record_id"])
        req = ManualStatusUpdateRequest(
            **{
                k: v
                for k, v in input_data.items()
                if k in {"operational_state", "employer_stage", "application_outcome", "reason"}
                and v is not None
            }
        )
        res = await application_tracking_service.update_status_manual(rec_id, req)
        return res.model_dump(mode="json")


class TrackingResolveDuplicateCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.resolve_duplicate"
    name = "Resolve Duplicate Application Record"
    description = "Supersede or link duplicate tracking records without deleting Stage 34 evidence."
    idempotent = False

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        req = DuplicateResolutionRequest(
            action=str(input_data["action"]),
            winning_record_id=_clean_opt(input_data.get("winning_record_id")),
            reason=str(input_data.get("reason") or "Agent duplicate reconciliation"),
        )
        return await application_tracking_service.resolve_duplicate(str(input_data["relationship_id"]), req)


class TrackingPreviewImportCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.preview_import"
    name = "Preview External Application Import"
    description = "Validate CSV/JSON application log before committing tracking records."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        req = ImportPreviewRequest(
            applicant_profile_id=str(_clean_opt(input_data.get("applicant_profile_id")) or "default_user"),
            source_format=str(input_data["source_format"]),
            content=str(input_data["content"]),
        )
        return await application_tracking_service.preview_import(req)


class TrackingConfirmImportCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.confirm_import"
    name = "Confirm External Application Import"
    description = "Commit validated rows from a previewed import batch into tracking records."
    idempotent = False

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        return await application_tracking_service.confirm_import(
            str(input_data["batch_id"]), ImportConfirmRequest()
        )


class TrackingFollowUpActionCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.apply_follow_up_action"
    name = "Manage Queued Follow-Up"
    description = "Mark a draft follow-up reviewed, snoozed, completed, or cancelled."
    idempotent = False

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        return await application_tracking_service.apply_follow_up_action(
            str(input_data["follow_up_id"]), FollowUpActionRequest(action=str(input_data["action"]))
        )


class TrackingDiagnosticsCapability(_TrackingCapabilityBase):
    capability_id = "recruitment.tracking.get_diagnostics"
    name = "Get Application Tracking Diagnostics"
    description = "Inspect data quality anomalies, source health, and worker checkpoints."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        return await application_tracking_service.get_diagnostics()


STAGE35_TRACKING_CAPABILITIES: list[BaseCapability] = [
    TrackingSyncSubmissionsCapability(),
    TrackingCheckPortalStatusCapability(),
    TrackingScanDuplicatesCapability(),
    TrackingRefreshAttentionCapability(),
    TrackingRefreshFollowUpsCapability(),
    TrackingGetAnalyticsCapability(),
    TrackingRebuildProjectionCapability(),
    TrackingManualUpdateCapability(),
    TrackingResolveDuplicateCapability(),
    TrackingPreviewImportCapability(),
    TrackingConfirmImportCapability(),
    TrackingFollowUpActionCapability(),
    TrackingDiagnosticsCapability(),
]
