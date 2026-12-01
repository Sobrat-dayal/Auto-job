"""Multi-Agent Capability Definitions for Stage 34 Controlled Job Application Submission."""

from __future__ import annotations

from typing import Any

from app.db.engine import async_session_factory
from app.orchestration.capabilities.base import BaseCapability
from app.orchestration.contracts import VerificationPolicy
from app.recruitment.applications.submission.budgets.controller import (
    submission_budget_controller,
)
from app.recruitment.applications.submission.contracts import (
    ExecuteSubmissionRequest,
    ManualSubmissionRecordRequest,
    ReconciliationCheckRequest,
    RequestApprovalPayload,
    SubmissionExecutionMethod,
    SubmissionIntentCreateRequest,
    SubmissionPreflightRequest,
)
from app.recruitment.applications.submission.duplicates.checker import (
    duplicate_protection_checker,
)
from app.recruitment.applications.submission.duplicates.reservations import (
    submission_reservation_manager,
)
from app.recruitment.applications.submission.errors import SubmissionError
from app.recruitment.applications.submission.service import application_submission_service


class _SubmissionCapabilityBase(BaseCapability):
    requires_ai = False
    is_deterministic = True
    default_verification_policy = VerificationPolicy.SCHEMA_VALIDATION
    timeout_seconds = 120
    idempotent = False

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"submission_intent_id": {"type": "string"}}}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object"}


def _actor_from(input_data: dict[str, Any], context: dict[str, Any]) -> str:
    return str(input_data.get("actor_id") or context.get("actor_id") or "default_user")


class CreateSubmissionIntentCapability(_SubmissionCapabilityBase):
    capability_id = "application.submission.create_intent"
    name = "Create Controlled Submission Intent"
    description = "Create a version-bound submission intent from a prepared Stage 31 intent and Stage 33 session."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        raw_cid = input_data.get("completion_session_id")
        comp_id = str(raw_cid) if raw_cid and not str(raw_cid).startswith("{{") else None
        async with async_session_factory() as db:
            intent = await application_submission_service.create_intent(
                db,
                SubmissionIntentCreateRequest(
                    application_intent_id=str(input_data.get("application_intent_id") or input_data.get("intent_id") or ""),
                    completion_session_id=comp_id,
                    recruitment_cycle_ref=str(input_data.get("recruitment_cycle_ref") or "cycle_default"),
                    authorization_mode=input_data.get("authorization_mode"),
                    target_url=input_data.get("target_url"),
                    is_fixture_mode=bool(input_data.get("is_fixture_mode", False)),
                    html_fixture_content=input_data.get("html_fixture_content"),
                ),
                actor_id=_actor_from(input_data, context),
            )
            return (await application_submission_service.serialize_intent(intent)).model_dump(mode="json")


class RunFinalPreflightCapability(_SubmissionCapabilityBase):
    capability_id = "application.submission.run_final_preflight"
    name = "Run 24-Check Final Submission Preflight"
    description = "Execute final preflight validation (job availability, form drift, uploads, policy, duplicate history, budget)."

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        sid = str(input_data.get("submission_intent_id") or "")
        grants = list(input_data.get("grant_refs") or []) if isinstance(input_data.get("grant_refs"), list) else []
        prof = input_data.get("override_applicant_profile") if isinstance(input_data.get("override_applicant_profile"), dict) else None
        async with async_session_factory() as db:
            rep = await application_submission_service.run_preflight(
                db,
                sid,
                SubmissionPreflightRequest(
                    grant_refs=grants,
                    override_applicant_profile=prof,
                    revalidate_live_dom=bool(input_data.get("revalidate_live_dom", True)),
                    check_job_status=bool(input_data.get("check_job_status", True)),
                ),
                actor_id=_actor_from(input_data, context),
            )
            return rep.model_dump(mode="json")


class ExecuteAuthorizedSubmissionCapability(_SubmissionCapabilityBase):
    capability_id = "application.submission.execute_authorized"
    name = "Execute Authorized Final Application Submission"
    description = "Acquire duplicate reservation and budget slot, recheck Stage 14 grant and policy, and execute single submission."
    requires_approval = True

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        sid = str(input_data.get("submission_intent_id") or "")
        grants = list(input_data.get("grant_refs") or []) if isinstance(input_data.get("grant_refs"), list) else []
        prof = input_data.get("override_applicant_profile") if isinstance(input_data.get("override_applicant_profile"), dict) else None
        method_raw = input_data.get("preferred_method") or SubmissionExecutionMethod.BROWSER_UI.value
        async with async_session_factory() as db:
            att = await application_submission_service.execute_submission(
                db,
                sid,
                ExecuteSubmissionRequest(
                    grant_refs=grants,
                    preferred_method=SubmissionExecutionMethod(str(method_raw)),
                    provider_api_endpoint=input_data.get("provider_api_endpoint"),
                    provider_idempotency_supported=bool(input_data.get("provider_idempotency_supported", False)),
                    target_submit_selector=input_data.get("target_submit_selector"),
                    override_html_fixture=input_data.get("override_html_fixture"),
                    override_applicant_profile=prof,
                ),
                actor_id=_actor_from(input_data, context),
                worker_id=str(input_data.get("worker_id") or context.get("agent_id") or "application_agent"),
            )
            return att.model_dump(mode="json")


class _SubmissionControlOrReadCapability(_SubmissionCapabilityBase):
    """Shared deterministic dispatcher for submission verification, locking, receipt, and recovery capabilities."""

    def __init__(self, cid: str, cap_name: str, desc: str) -> None:
        self.capability_id = cid
        self.name = cap_name
        self.description = desc

    async def execute(self, input_data: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        cid = self.capability_id
        sid = str(input_data.get("submission_intent_id") or "")
        actor = _actor_from(input_data, context)

        async with async_session_factory() as db:
            if cid == "application.submission.verify_authorization":
                grants = list(input_data.get("grant_refs") or []) if isinstance(input_data.get("grant_refs"), list) else None
                res = await application_submission_service.get_authorization_status(
                    db, sid, grant_refs=grants, actor_id=actor
                )
                return res.model_dump(mode="json")

            if cid == "application.submission.check_duplicate_history":
                intent = await application_submission_service.get_intent_or_raise(db, sid, actor_id=actor)
                chk = await duplicate_protection_checker.check_and_record(db, intent=intent)
                await db.commit()
                return {
                    "duplicate_check_id": chk.id,
                    "history_classification": chk.history_classification,
                    "has_duplicate_blocker": chk.has_duplicate_blocker,
                    "reason": chk.reason,
                }

            if cid == "application.submission.reserve_budget_slot":
                snap = await submission_budget_controller.get_snapshot(db, input_data.get("applicant_profile_id"))
                return snap.model_dump(mode="json")

            if cid == "application.submission.acquire_lock":
                intent = await application_submission_service.get_intent_or_raise(db, sid, actor_id=actor)
                res = await submission_reservation_manager.acquire_atomic_reservation(
                    db,
                    intent=intent,
                    authorization_ref=str(input_data.get("authorization_ref") or "agent_reserve"),
                    worker_id=str(input_data.get("worker_id") or actor),
                )
                await db.commit()
                return {
                    "reservation_id": res.id,
                    "duplicate_protection_key": res.duplicate_protection_key,
                    "status": res.status,
                }

            if cid == "application.submission.inspect_confirmation":
                att_id = str(input_data.get("attempt_id") or "")
                detail = await application_submission_service.get_attempt_detail(db, att_id, actor_id=actor)
                return {
                    "attempt": detail["attempt"].model_dump(mode="json"),
                    "evidence": detail["evidence"],
                    "observations": detail["observations"],
                }

            if cid == "application.submission.generate_receipt":
                rec = await application_submission_service.get_receipt_by_intent(db, sid, actor_id=actor)
                return rec.model_dump(mode="json") if rec else {"receipt": None, "submission_intent_id": sid}

            if cid == "application.submission.reconcile_uncertain_outcome":
                case_id = str(input_data.get("reconciliation_case_id") or "")
                case = await application_submission_service.run_reconciliation(
                    db,
                    case_id,
                    ReconciliationCheckRequest(
                        portal_dashboard_html=input_data.get("portal_dashboard_html"),
                        provider_status_payload=input_data.get("provider_status_payload"),
                        manual_outcome=input_data.get("manual_outcome"),
                        manual_confirmation_id=input_data.get("manual_confirmation_id"),
                        notes=input_data.get("notes"),
                    ),
                    actor_id=actor,
                )
                return case.model_dump(mode="json")

            if cid == "application.submission.request_user_approval":
                lnk = await application_submission_service.request_approval(
                    db,
                    sid,
                    RequestApprovalPayload(
                        scope_notes=input_data.get("scope_notes"),
                        expires_hours=int(input_data.get("expires_hours") or 24),
                    ),
                    actor_id=actor,
                )
                return {"approval_id": lnk.id, "decision": lnk.decision}

            if cid == "application.submission.record_manual_submission":
                att = await application_submission_service.record_manual_submission(
                    db,
                    sid,
                    ManualSubmissionRecordRequest(
                        confirmation_text=str(input_data.get("confirmation_text") or "User confirmed submission"),
                        confirmation_id=input_data.get("confirmation_id"),
                        observed_url=input_data.get("observed_url"),
                        notes=input_data.get("notes"),
                    ),
                    actor_id=actor,
                )
                return att.model_dump(mode="json")

            if cid == "application.submission.pause":
                intent = await application_submission_service.pause_before_submission(
                    db, sid, actor_id=actor, reason=str(input_data.get("reason") or "Agent paused before dispatch.")
                )
                return (await application_submission_service.serialize_intent(intent)).model_dump(mode="json")

            if cid == "application.submission.cancel":
                try:
                    intent = await application_submission_service.cancel_before_submission(
                        db, sid, actor_id=actor, reason=str(input_data.get("reason") or "Cancelled before submission.")
                    )
                    return (await application_submission_service.serialize_intent(intent)).model_dump(mode="json")
                except SubmissionError as exc:
                    return {"cancelled": False, "error": str(exc)}

            if cid == "application.submission.get_status":
                intent = await application_submission_service.get_intent_or_raise(db, sid, actor_id=actor)
                return (await application_submission_service.serialize_intent(intent)).model_dump(mode="json")

            if cid == "application.submission.get_diagnostics":
                return await application_submission_service.get_diagnostics(db)

        return {"capability_id": cid, "status": "unsupported"}


STAGE34_SUBMISSION_CAPABILITIES: list[BaseCapability] = [
    CreateSubmissionIntentCapability(),
    RunFinalPreflightCapability(),
    ExecuteAuthorizedSubmissionCapability(),
    _SubmissionControlOrReadCapability(
        "application.submission.verify_authorization",
        "Verify Submission Authorization & Grants",
        "Check Stage 14 standing grants, per-application approval, and Emergency Stop.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.check_duplicate_history",
        "Check Duplicate Submission History",
        "Verify no duplicate submission exists across internal records or canonical job clusters.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.reserve_budget_slot",
        "Check Submission Budget Snapshot",
        "Inspect daily/weekly/employer/platform submission budget capacity.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.acquire_lock",
        "Acquire Atomic Duplicate Protection Lock",
        "Acquire unique duplicate-protection reservation lock before dispatch.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.inspect_confirmation",
        "Inspect Submission Confirmation Evidence",
        "Inspect recorded HTTP/DOM observations and confirmation evidence.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.generate_receipt",
        "Retrieve Submission Receipt & Stage 35 Handoff",
        "Return structured local submission receipt and Stage 35 tracking contract.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.reconcile_uncertain_outcome",
        "Reconcile Uncertain Submission Outcome",
        "Resolve OutcomeUnknown safely without blind duplicate retries.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.request_user_approval",
        "Request Explicit Submission Approval",
        "Request explicit scoped user approval for a prepared submission intent.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.record_manual_submission",
        "Record Manual User Submission",
        "Record manually completed user submission labeled UserReported.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.pause",
        "Pause Pending Submission",
        "Pause a submission intent safely before external dispatch.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.cancel",
        "Cancel Submission Before Dispatch",
        "Cancel pending submission before click/API request dispatch.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.get_status",
        "Get Submission Intent Status",
        "Retrieve current submission intent state, attempt, and preflight metadata.",
    ),
    _SubmissionControlOrReadCapability(
        "application.submission.get_diagnostics",
        "Get Submission Engine Diagnostics",
        "Retrieve overview counts, audit logs, errors, and recovery checkpoints.",
    ),
]
