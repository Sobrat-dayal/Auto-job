"""Multi-agent Capabilities and Supervisor Integration for Stage 32 Application Form Intelligence."""

from __future__ import annotations

import logging
from typing import Any

from app.db.engine import get_db_session
from app.orchestration.capabilities.base import BaseCapability
from app.orchestration.contracts import VerificationPolicy
from app.recruitment.applications.form_intelligence.contracts import (
    FormInspectRequest,
    InspectionMode,
)
from app.recruitment.applications.form_intelligence.service import form_intelligence_service

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.capabilities")


class _FormCapabilityBase(BaseCapability):
    requires_ai = False
    is_deterministic = True
    default_verification_policy = VerificationPolicy.SCHEMA_VALIDATION
    timeout_seconds = 60
    idempotent = True


class InspectPortalCapability(_FormCapabilityBase):
    capability_id = "application.form.inspect_portal"
    name = "Inspect Application Portal Form"
    description = "Performs authorized hybrid DOM, AX, and visual inspection of an employer application form."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "intent_id": {"type": "string"},
                "target_url": {"type": "string"},
                "inspection_mode": {"type": "string"},
                "html_fixture_content": {"type": "string"},
                "explore_conditional_fixtures": {"type": "boolean"},
                "explore_multistep_fixtures": {"type": "boolean"},
            },
            "required": ["intent_id"],
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "status": {"type": "string"},
                "readiness_state": {"type": "string"},
                "active_snapshot_id": {"type": ["string", "null"]},
                "submission_confirmed": {"type": "boolean"},
            },
            "required": ["id", "status", "readiness_state", "submission_confirmed"],
        }

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        mode_raw = input_data.get("inspection_mode", "hybrid")
        mode = InspectionMode(mode_raw) if mode_raw in InspectionMode._value2member_map_ else InspectionMode.HYBRID
        req = FormInspectRequest(
            target_url=input_data.get("target_url"),
            inspection_mode=mode,
            html_fixture_content=input_data.get("html_fixture_content"),
            explore_conditional_fixtures=bool(input_data.get("explore_conditional_fixtures", False)),
            explore_multistep_fixtures=bool(input_data.get("explore_multistep_fixtures", False)),
        )
        actor = (context or {}).get("actor_id", "agent")
        async with get_db_session() as session:
            summary = await form_intelligence_service.inspect_application_form(
                session=session,
                intent_id=input_data["intent_id"],
                actor_id=actor,
                req=req,
                override_applicant_profile=input_data.get("override_applicant_profile"),
            )
            return summary.model_dump(mode="json")


class InspectStructureCapability(_FormCapabilityBase):
    capability_id = "application.form.inspect_structure"
    name = "Inspect Form Structure"
    description = "Returns observed form steps, sections, and normalized field schemas from a snapshot."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"snapshot_id": {"type": "string"}}, "required": ["snapshot_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"id": {"type": "string"}, "fields": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            snap = await form_intelligence_service.get_form_snapshot(session, input_data["snapshot_id"])
            return snap.model_dump(mode="json")


class InspectAccessibilityCapability(_FormCapabilityBase):
    capability_id = "application.form.inspect_accessibility"
    name = "Inspect Form Accessibility Evidence"
    description = "Returns accessible roles, names, and DOM/AX reconciliation records for a field."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"field_id": {"type": "string"}}, "required": ["field_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"field_id": {"type": "string"}, "structural_evidence": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            fld = await form_intelligence_service.get_field_detail(session, input_data["field_id"])
            return {
                "field_id": fld.id,
                "accessible_name": fld.accessible_name,
                "structural_evidence": [s.model_dump(mode="json") for s in fld.structural_evidence],
            }


class CaptureObservationCapability(_FormCapabilityBase):
    capability_id = "application.form.capture_observation"
    name = "Capture Form Visual Grounding Observation"
    description = "Retrieves visual grounding bounding boxes and coordinate metadata for a field."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"field_id": {"type": "string"}}, "required": ["field_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"field_id": {"type": "string"}, "visual_evidence": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            fld = await form_intelligence_service.get_field_detail(session, input_data["field_id"])
            return {
                "field_id": fld.id,
                "visual_evidence": [v.model_dump(mode="json") for v in fld.visual_evidence],
            }


class ListFieldsCapability(_FormCapabilityBase):
    capability_id = "application.form.list_fields"
    name = "List Form Fields"
    description = "Lists all inspected form fields within a form snapshot."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"snapshot_id": {"type": "string"}}, "required": ["snapshot_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"fields": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            snap = await form_intelligence_service.get_form_snapshot(session, input_data["snapshot_id"])
            return {"fields": [f.model_dump(mode="json") for f in snap.fields]}


class InspectFieldCapability(_FormCapabilityBase):
    capability_id = "application.form.inspect_field"
    name = "Inspect Single Form Field"
    description = "Retrieves detailed metadata, labels, locators, and evidence for a single form field."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"field_id": {"type": "string"}}, "required": ["field_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"id": {"type": "string"}, "semantic_category": {"type": "string"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            fld = await form_intelligence_service.get_field_detail(session, input_data["field_id"])
            return fld.model_dump(mode="json")


class GetValidationRulesCapability(_FormCapabilityBase):
    capability_id = "application.form.get_validation_rules"
    name = "Get Field Validation Rules"
    description = "Returns extracted HTML/ARIA validation constraints for a field."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"field_id": {"type": "string"}}, "required": ["field_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"validation_rules": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            fld = await form_intelligence_service.get_field_detail(session, input_data["field_id"])
            return {
                "field_id": fld.id,
                "requiredness": fld.requiredness.value,
                "validation_rules": [vr.model_dump(mode="json") for vr in fld.validation_rules],
            }


class GetConditionsCapability(_FormCapabilityBase):
    capability_id = "application.form.get_conditions"
    name = "Get Conditional Dependencies"
    description = "Returns observed conditional field dependency graph for a snapshot."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"snapshot_id": {"type": "string"}}, "required": ["snapshot_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"conditions": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            snap = await form_intelligence_service.get_form_snapshot(session, input_data["snapshot_id"])
            return {"conditions": [c.model_dump(mode="json") for c in snap.conditions]}


class GetNavigationCapability(_FormCapabilityBase):
    capability_id = "application.form.get_navigation"
    name = "Get Multi-Step Navigation Graph"
    description = "Returns observed form steps, navigation edges, and coverage status."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"snapshot_id": {"type": "string"}}, "required": ["snapshot_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"steps": {"type": "array"}, "edges": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            return await form_intelligence_service.get_form_navigation(session, input_data["snapshot_id"])


class GenerateMappingsCapability(_FormCapabilityBase):
    capability_id = "application.form.generate_mappings"
    name = "Get Applicant Field Mappings"
    description = "Retrieves local source-backed applicant mappings for a form snapshot without filling."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"snapshot_id": {"type": "string"}}, "required": ["snapshot_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"mappings": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            maps = await form_intelligence_service.get_form_mappings(session, input_data["snapshot_id"])
            return {"mappings": [m.model_dump(mode="json") for m in maps]}


class ValidateMappingsCapability(_FormCapabilityBase):
    capability_id = "application.form.validate_mappings"
    name = "Validate Mappings & Conflicts"
    description = "Checks mapping provenance, unresolved conflicts, and sensitive boundaries for verification."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"snapshot_id": {"type": "string"}}, "required": ["snapshot_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"valid": {"type": "boolean"}, "conflicts": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            maps = await form_intelligence_service.get_form_mappings(session, input_data["snapshot_id"])
            conflicts = await form_intelligence_service.get_mapping_conflicts(session, input_data["snapshot_id"])
            all_never_filled = all(m.never_filled_verified for m in maps)
            return {
                "valid": len(conflicts) == 0 and all_never_filled,
                "never_filled_verified": all_never_filled,
                "total_mappings": len(maps),
                "conflicts": [c.model_dump(mode="json") for c in conflicts],
            }


class GetMissingInformationCapability(_FormCapabilityBase):
    capability_id = "application.form.get_missing_information"
    name = "Get Missing Applicant Information"
    description = "Lists missing facts detected across observed form fields."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"snapshot_id": {"type": "string"}}, "required": ["snapshot_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"missing": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            missing = await form_intelligence_service.get_missing_information(session, input_data["snapshot_id"])
            return {"missing": [m.model_dump(mode="json") for m in missing]}


class GetSensitiveQuestionsCapability(_FormCapabilityBase):
    capability_id = "application.form.get_sensitive_questions"
    name = "Get Sensitive Form Questions"
    description = "Lists work authorization, demographic, consent, and legal declaration controls."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"snapshot_id": {"type": "string"}}, "required": ["snapshot_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"sensitive_questions": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            sens = await form_intelligence_service.get_sensitive_questions(session, input_data["snapshot_id"])
            return {"sensitive_questions": [s.model_dump(mode="json") for s in sens]}


class GetReadinessCapability(_FormCapabilityBase):
    capability_id = "application.form.get_readiness"
    name = "Get Form Readiness & Stage 33 Handoff Contract"
    description = "Returns honest Stage 33 readiness evaluation and handoff schema."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"snapshot_id": {"type": "string"}}, "required": ["snapshot_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"readiness_state": {"type": "string"}, "submission_confirmed": {"type": "boolean"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            rep = await form_intelligence_service.get_readiness_report(session, input_data["snapshot_id"])
            return rep.model_dump(mode="json") if rep else {"readiness_state": "not_ready", "submission_confirmed": False}


class GetHistoryCapability(_FormCapabilityBase):
    capability_id = "application.form.get_history"
    name = "Get Form Inspection History"
    description = "Lists inspection runs for an application intent."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"intent_id": {"type": "string"}}}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"inspections": {"type": "array"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            items = await form_intelligence_service.list_inspections(session, intent_id=input_data.get("intent_id"))
            return {"inspections": [i.model_dump(mode="json") for i in items]}


class CancelInspectionCapability(_FormCapabilityBase):
    capability_id = "application.form.cancel_inspection"
    name = "Cancel Form Inspection"
    description = "Cancels an active inspection cleanly while retaining local observations."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"inspection_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["inspection_id"]}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"id": {"type": "string"}, "status": {"type": "string"}, "is_cancelled": {"type": "boolean"}}}

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
        async with get_db_session() as session:
            res = await form_intelligence_service.cancel_inspection(
                session, input_data["inspection_id"], reason=input_data.get("reason", "Cancelled by agent")
            )
            return res.model_dump(mode="json")


STAGE32_FORM_CAPABILITIES: list[BaseCapability] = [
    InspectPortalCapability(),
    InspectStructureCapability(),
    InspectAccessibilityCapability(),
    CaptureObservationCapability(),
    ListFieldsCapability(),
    InspectFieldCapability(),
    GetValidationRulesCapability(),
    GetConditionsCapability(),
    GetNavigationCapability(),
    GenerateMappingsCapability(),
    ValidateMappingsCapability(),
    GetMissingInformationCapability(),
    GetSensitiveQuestionsCapability(),
    GetReadinessCapability(),
    GetHistoryCapability(),
    CancelInspectionCapability(),
]
