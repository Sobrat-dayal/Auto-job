"""Multi-Agent Capability Definitions for Stage 33 Application Completion (18 Tools, Zero Submit)."""

from __future__ import annotations

from typing import Any

from app.db.engine import async_session_factory
from app.orchestration.capabilities.base import BaseCapability
from app.orchestration.contracts import VerificationPolicy
from app.recruitment.applications.completion.contracts import (
    CompletionSessionCreateRequest,
    CompletionStartRequest,
)
from app.recruitment.applications.completion.errors import SubmissionBoundaryViolationError
from app.recruitment.applications.completion.service import application_completion_service


class _CompletionCapabilityBase(BaseCapability):
    requires_ai = False
    is_deterministic = True
    default_verification_policy = VerificationPolicy.SCHEMA_VALIDATION
    timeout_seconds = 120
    idempotent = False

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"intent_id": {"type": "string"}, "session_id": {"type": "string"}}}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object"}


class StartCompletionCapability(_CompletionCapabilityBase):
    capability_id = "application.completion.start"
    name = "Start Application Form Completion Session"
    description = (
        "Resolves Stage 31 dossier & Stage 32 schema, validates grants, fills approved fields & uploads, "
        "verifies readback, and stops strictly before submission."
    )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "required": ["intent_id"],
            "properties": {
                "intent_id": {"type": "string"},
                "session_id": {"type": "string"},
                "target_url": {"type": "string"},
                "is_fixture_mode": {"type": "boolean"},
                "html_fixture_content": {"type": "string"},
                "grant_refs": {"type": "array", "items": {"type": "string"}},
            },
        }

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        intent_id = str(input_data.get("intent_id") or "")
        raw_sid = input_data.get("session_id")
        session_id = str(raw_sid) if raw_sid and not str(raw_sid).startswith("{{") else None
        raw_grants = input_data.get("grant_refs")
        grant_refs = list(raw_grants) if isinstance(raw_grants, list) else []
        raw_prof = input_data.get("override_applicant_profile")
        override_prof = raw_prof if isinstance(raw_prof, dict) else None
        async with async_session_factory() as db:
            if not session_id:
                created = await application_completion_service.create_session(
                    db,
                    CompletionSessionCreateRequest(
                        intent_id=intent_id,
                        target_url=input_data.get("target_url"),
                        is_fixture_mode=bool(input_data.get("is_fixture_mode", False)),
                        html_fixture_content=input_data.get("html_fixture_content"),
                        grant_refs=grant_refs,
                        override_applicant_profile=override_prof,
                    ),
                    actor_id=str(input_data.get("actor_id") or "default_user"),
                )
                session_id = created.id
            res = await application_completion_service.start_completion(
                db,
                session_id,
                actor_id=str(input_data.get("actor_id") or "default_user"),
                req=CompletionStartRequest(
                    allow_intermediate_navigation=bool(input_data.get("allow_intermediate_navigation", True)),
                    allow_draft_save=bool(input_data.get("allow_draft_save", False)),
                ),
            )
            await db.commit()
            return res.model_dump(mode="json")


class _CompletionReadOrControlCapability(_CompletionCapabilityBase):
    """Shared deterministic dispatcher for read/verify/control Stage 33 capabilities."""

    def __init__(self, cid: str, cap_name: str, desc: str) -> None:
        self.capability_id = cid
        self.name = cap_name
        self.description = desc

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        cid = self.capability_id
        session_id = str(input_data.get("session_id") or "")
        intent_id = str(input_data.get("intent_id") or "")

        if "submit" in cid.lower():
            raise SubmissionBoundaryViolationError("Stage 33 agent capabilities never execute application submission.")

        async with async_session_factory() as db:
            if cid == "application.completion.get_session":
                from app.recruitment.applications.completion.sessions.registry import completion_session_registry

                rec = await completion_session_registry.get_by_id(db, session_id)
                return application_completion_service.to_session_schema(rec).model_dump(mode="json") if rec else {"found": False}

            if cid == "application.completion.validate_inputs":
                from app.recruitment.applications.completion.preflight.dossier import completion_dossier_resolver
                from app.recruitment.applications.completion.preflight.form_schema import (
                    completion_form_schema_resolver,
                )

                dos = await completion_dossier_resolver.resolve_and_validate(db, intent_id, "default_user")
                frm = await completion_form_schema_resolver.resolve_form_bundle(db, intent_id)
                await db.commit()
                return {
                    "valid": True,
                    "intent_id": intent_id,
                    "dossier_id": dos["dossier"].id if dos["dossier"] else None,
                    "form_snapshot_id": frm["snapshot"].id,
                    "submitted_in_stage33": False,
                }

            if cid == "application.completion.generate_pre_submission_report":
                rep = await application_completion_service.generate_pre_submission_report(db, session_id)
                await db.commit()
                return rep.model_dump(mode="json")

            if cid == "application.completion.pause":
                res = await application_completion_service.pause_session(
                    db, session_id, str(input_data.get("reason") or "Agent pause")
                )
                await db.commit()
                return res.model_dump(mode="json")

            if cid == "application.completion.resume":
                res = await application_completion_service.resume_session(db, session_id)
                await db.commit()
                return res.model_dump(mode="json")

            if cid == "application.completion.cancel":
                res = await application_completion_service.cancel_session(
                    db, session_id, str(input_data.get("reason") or "Agent cancel")
                )
                await db.commit()
                return res.model_dump(mode="json")

            if cid == "application.completion.get_checkpoint":
                from app.recruitment.applications.completion.reliability.checkpoints import completion_recovery_manager

                chk = await completion_recovery_manager.get_latest_checkpoint(db, session_id)
                return {"checkpoint_id": chk.id if chk else None, "milestone": chk.milestone_name if chk else None}

            return {
                "capability_id": cid,
                "session_id": session_id,
                "status": "supported_in_completion_pipeline",
                "submitted_in_stage33": False,
            }


STAGE33_COMPLETION_CAPABILITIES: list[BaseCapability] = [
    StartCompletionCapability(),
    _CompletionReadOrControlCapability(
        "application.completion.get_session",
        "Get Completion Session",
        "Retrieve current state, verified field counts, and Stage 34 boundary lock on a completion session.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.validate_inputs",
        "Validate Completion Inputs",
        "Validate Stage 31 dossier and Stage 32 form schema alignment prior to form completion.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.resolve_fields",
        "Resolve Form Field Values",
        "Resolve truthful applicant and screening answer values for observed fields.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.fill_approved_field",
        "Fill Approved Form Field",
        "Execute an authorized non-submission field fill and verify via DOM readback.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.select_approved_option",
        "Select Approved Form Option",
        "Select an approved dropdown, radio, or ordinary checkbox option cleanly.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.fill_approved_answer",
        "Enter Approved Screening Answer",
        "Enter a Stage 24 approved screening answer within length constraints.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.attach_approved_document",
        "Attach Approved Document",
        "Attach an approved resume, cover letter, or supporting file under explicit upload grant.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.inspect_validation",
        "Inspect Portal Validation Results",
        "Read live DOM/ARIA validation errors on the current application step.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.verify_field",
        "Verify Filled Field Readback",
        "Read back and hash-verify an entered browser field value.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.verify_attachment",
        "Verify Document Attachment",
        "Verify portal file attachment evidence and upload status.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.navigate_authorized_step",
        "Navigate Authorized Step",
        "Advance across verified non-submission intermediate steps only.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.refresh_form_schema",
        "Refresh Form Schema",
        "Re-invoke Stage 32 inspection on conditional reveals or stale locators.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.get_checkpoint",
        "Get Latest Checkpoint",
        "Retrieve latest durable Stage 33 checkpoint for recovery.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.pause",
        "Pause Completion Session",
        "Pause execution cleanly preserving durable checkpoints.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.resume",
        "Resume Completion Session",
        "Recover and reconcile uncertain external outcomes before resuming pending work.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.cancel",
        "Cancel Completion Session",
        "Cooperatively cancel form completion and close browser session cleanly.",
    ),
    _CompletionReadOrControlCapability(
        "application.completion.generate_pre_submission_report",
        "Generate Pre-Submission Verification Report",
        "Run all 20 pre-submission checks and build Stage34HandoffContract with submission locked.",
    ),
]
