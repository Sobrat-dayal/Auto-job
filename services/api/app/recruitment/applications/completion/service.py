"""Master Stage 33 Application Form Completion & Pre-Submission Verification Service."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.browser.contracts import (
    BrowserSessionCreateRequest,
    BrowserType,
)
from app.browser.service import BrowserService
from app.db.engine import async_session_factory
from app.db.models import (
    ApplicationCompletionAuditEventModel,
    ApplicationCompletionCheckpointModel,
    ApplicationCompletionDocumentAttachmentModel,
    ApplicationCompletionErrorModel,
    ApplicationCompletionFieldActionModel,
    ApplicationCompletionFieldAttemptModel,
    ApplicationCompletionReviewRequestModel,
    ApplicationCompletionSelectionActionModel,
    ApplicationCompletionSensitiveApprovalModel,
    ApplicationCompletionSessionModel,
    ApplicationCompletionSettingsModel,
    ApplicationCompletionTextAnswerModel,
    ApplicationCompletionValidationResultModel,
)
from app.recruitment.applications.completion.attachments.manager import attachment_manager
from app.recruitment.applications.completion.contracts import (
    CompletionAttachmentVerificationSchema,
    CompletionCheckpointSchema,
    CompletionFieldActionSchema,
    CompletionFieldAttemptSchema,
    CompletionFieldVerificationSchema,
    CompletionOverviewStats,
    CompletionSessionCreateRequest,
    CompletionSessionSchema,
    CompletionSessionState,
    CompletionSettingsConfig,
    CompletionSideEffectType,
    CompletionStartRequest,
    DocumentAttachmentRecordSchema,
    ExecutionMethod,
    FieldActionStatus,
    PreSubmissionReadinessState,
    PreSubmissionReportSchema,
    ReviewQueueItemSchema,
    ReviewResolveRequest,
    SideEffectOutcome,
    UploadOutcomeState,
    VerificationOutcomeState,
)
from app.recruitment.applications.completion.dynamic.reinspector import dynamic_form_reinspector
from app.recruitment.applications.completion.errors import (
    AuthorizationBlockedError,
    DocumentIntegrityError,
    EmergencyStopBlockedError,
    ReviewNotFoundError,
    SessionNotFoundError,
    SessionOwnershipError,
    StaleFormStructureError,
    SubmissionBoundaryViolationError,
    UnsupportedFileTypeError,
)
from app.recruitment.applications.completion.execution.field_handlers import completion_field_resolver
from app.recruitment.applications.completion.execution.hybrid_executor import hybrid_form_executor
from app.recruitment.applications.completion.execution.navigation import navigation_controller
from app.recruitment.applications.completion.planning.compiler import execution_plan_compiler
from app.recruitment.applications.completion.planning.side_effects import completion_side_effect_classifier
from app.recruitment.applications.completion.preflight.authorization import completion_authorization_gate
from app.recruitment.applications.completion.preflight.dossier import completion_dossier_resolver
from app.recruitment.applications.completion.preflight.form_schema import completion_form_schema_resolver
from app.recruitment.applications.completion.preflight.origin import completion_origin_validator
from app.recruitment.applications.completion.reliability.checkpoints import completion_recovery_manager
from app.recruitment.applications.completion.reliability.ledger import side_effect_ledger
from app.recruitment.applications.completion.security.data_minimization import completion_data_minimization
from app.recruitment.applications.completion.security.prompt_injection import completion_prompt_injection_guard
from app.recruitment.applications.completion.security.submission_guard import submission_boundary_guard
from app.recruitment.applications.completion.sessions.ownership import completion_ownership_manager
from app.recruitment.applications.completion.sessions.registry import completion_session_registry
from app.recruitment.applications.completion.verification.field_verifier import field_verification_engine
from app.recruitment.applications.completion.verification.pre_submission import pre_submission_verifier
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    FormFieldSchema,
    FormSnapshotSchema,
    PortalAuthState,
    SemanticCategory,
)
from app.schemas.events import EventEnvelope

logger = logging.getLogger("autonom.recruitment.applications.completion.service")


class ApplicationCompletionService:
    """Master domain coordinator for Stage 33 Autonomous Form Completion & Pre-Submission Verification."""

    MAX_MULTI_STEP_ITERATIONS = 8

    def __init__(self) -> None:
        self.browser_service = BrowserService.get_instance()
        # Transient fixture context cache keyed by completion session id (never stores secrets on disk)
        self._fixture_html_by_session: dict[str, str] = {}
        self._override_profiles_by_session: dict[str, dict[str, Any]] = {}

    async def _emit_event(
        self,
        session: AsyncSession,
        *,
        session_id: Optional[str],
        intent_id: Optional[str],
        event_type: str,
        message: str,
        actor: str = "system",
        severity: str = "info",
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        session.add(
            ApplicationCompletionAuditEventModel(
                session_id=session_id,
                intent_id=intent_id,
                event_type=event_type,
                actor=actor,
                severity=severity,
                message=message,
                details_json=details or {},
            )
        )
        await session.flush()

        # Publish non-blocking to global EventBus if container initialized
        try:
            from app.services.service_container import service_container

            if getattr(service_container, "event_bus", None):
                await service_container.event_bus.publish(
                    EventEnvelope(
                        event_type=event_type,
                        source="stage33_application_completion",
                        payload={
                            "session_id": session_id,
                            "intent_id": intent_id,
                            "message": message,
                            **(details or {}),
                        },
                    )
                )
        except Exception:
            pass

    # -------------------------------------------------------------------------
    # Session Creation, Preflight & Listing
    # -------------------------------------------------------------------------

    async def create_session(
        self,
        session: AsyncSession,
        req: CompletionSessionCreateRequest,
        actor_id: str = "default_user",
    ) -> CompletionSessionSchema:
        completion_authorization_gate.assert_emergency_stop_clear()

        # 1. Resolve Stage 31 Intent & Dossier
        dossier_bundle = await completion_dossier_resolver.resolve_and_validate(
            session=session,
            intent_id=req.intent_id,
            actor_id=actor_id,
            dossier_id=req.dossier_id,
            override_profile=req.override_applicant_profile,
        )
        intent = dossier_bundle["intent"]
        dossier = dossier_bundle["dossier"]
        job_data = dossier_bundle["job_data"]

        # 2. Resolve Stage 32 Form Schema & Mappings
        form_bundle = await completion_form_schema_resolver.resolve_form_bundle(
            session=session,
            intent_id=intent.id,
            form_snapshot_id=req.form_snapshot_id,
        )
        snapshot: FormSnapshotSchema = form_bundle["snapshot"]
        insp = form_bundle["inspection"]

        # 3. Resolve & Validate Origin
        target_url = req.target_url or snapshot.page_url
        approved_dest = (dossier.destination_url if dossier else None) or job_data.get("destination_url") or target_url
        portal_origin = completion_origin_validator.validate_target_destination(
            target_url=target_url,
            approved_intent_url=approved_dest,
            is_fixture_mode=req.is_fixture_mode,
        )

        # 4. Create Session Record
        comp_sess = await completion_session_registry.create_session(
            session,
            intent_id=intent.id,
            owner_id=intent.owner_id or actor_id,
            applicant_profile_id=intent.applicant_profile_id,
            applicant_snapshot_version=str(dossier_bundle["applicant_context"].get("version", "v1")),
            dossier_id=dossier.id if dossier else None,
            dossier_version=dossier_bundle["dossier_version"],
            canonical_job_id=intent.canonical_job_id,
            canonical_job_version=str(job_data.get("version") or "v1"),
            employer_id=job_data.get("employer_id"),
            employer_name=job_data.get("company_name"),
            job_title=job_data.get("title"),
            form_inspection_id=insp.id if insp else snapshot.inspection_id,
            form_snapshot_id=snapshot.id,
            form_version=snapshot.version_number,
            portal_id=snapshot.portal_id,
            portal_origin=portal_origin,
            approved_destination_url=target_url,
            policy_version=dossier_bundle["policy_version"],
            authorization_grant_refs=list(req.grant_refs),
            execution_mode=req.execution_mode,
            is_fixture_mode=req.is_fixture_mode,
            browser_session_id=req.existing_browser_session_id,
        )

        if req.html_fixture_content:
            self._fixture_html_by_session[comp_sess.id] = req.html_fixture_content
        if req.override_applicant_profile is not None:
            self._override_profiles_by_session[comp_sess.id] = req.override_applicant_profile

        # 5. Compile Idempotent Execution Plan
        plan = await execution_plan_compiler.compile_or_reuse_plan(
            session,
            session_id=comp_sess.id,
            intent_id=intent.id,
            snapshot=snapshot,
            execution_mode=req.execution_mode,
        )
        comp_sess.active_plan_id = plan.id
        comp_sess.active_plan_version = plan.plan_version
        comp_sess.current_step_key = snapshot.current_step_key

        await completion_session_registry.transition_state(
            session,
            comp_sess,
            CompletionSessionState.READY_TO_FILL,
            reason=f"Execution plan v{plan.plan_version} compiled ({plan.total_steps} steps, submission excluded).",
            actor=actor_id,
        )

        await completion_recovery_manager.save_checkpoint(
            session,
            completion_session=comp_sess,
            milestone_name="authorization_preflight",
            sequence_index=1,
            completed_action_ids=[],
            field_verifications={},
            attachment_states={},
            outstanding_reviews=[],
            side_effect_refs=[],
        )
        await self._emit_event(
            session,
            session_id=comp_sess.id,
            intent_id=comp_sess.intent_id,
            event_type="application.completion.session_created",
            message=f"Created Stage 33 completion session for '{comp_sess.job_title}'.",
            actor=actor_id,
        )
        return self.to_session_schema(comp_sess)

    # -------------------------------------------------------------------------
    # Core Execution Pipeline
    # -------------------------------------------------------------------------

    async def start_completion(
        self,
        session: AsyncSession,
        completion_session_id: str,
        *,
        actor_id: str = "default_user",
        req: Optional[CompletionStartRequest] = None,
    ) -> CompletionSessionSchema:
        req = req or CompletionStartRequest()
        completion_authorization_gate.assert_emergency_stop_clear()

        comp_sess = await completion_session_registry.get_by_id(session, completion_session_id)
        if not comp_sess:
            raise SessionNotFoundError(f"Completion session '{completion_session_id}' not found.")

        completion_ownership_manager.assert_actor_owns_intent(comp_sess.owner_id, actor_id)

        settings_cfg = await self.get_settings(session)
        await completion_ownership_manager.acquire_lease(
            session,
            intent_id=comp_sess.intent_id,
            session_id=comp_sess.id,
            owner_agent_id="application_agent",
            browser_session_id=comp_sess.browser_session_id,
            max_concurrent=settings_cfg.max_concurrent_completions,
        )

        chk_seq = len(await completion_recovery_manager.list_checkpoints(session, comp_sess.id)) + 1
        completed_action_ids: list[str] = []
        field_verifs: dict[str, str] = {}
        att_states: dict[str, str] = {}
        side_effect_ids: list[str] = []

        try:
            await completion_session_registry.transition_state(
                session,
                comp_sess,
                CompletionSessionState.OPENING_PORTAL,
                reason="Starting authorized completion pipeline and resolving browser session.",
                actor=actor_id,
            )
            await self._emit_event(
                session,
                session_id=comp_sess.id,
                intent_id=comp_sess.intent_id,
                event_type="application.completion.session_started",
                message="Completion execution started.",
                actor=actor_id,
            )

            # Resolve dossier, applicant context, and Stage 32 form bundle
            override_prof = self._override_profiles_by_session.get(comp_sess.id)
            dossier_bundle = await completion_dossier_resolver.resolve_and_validate(
                session=session,
                intent_id=comp_sess.intent_id,
                actor_id=actor_id,
                dossier_id=comp_sess.dossier_id,
                override_profile=override_prof,
            )
            job_data = dossier_bundle["job_data"]
            applicant_ctx = dossier_bundle["applicant_context"]
            approved_documents = dossier_bundle["approved_documents"]
            company_name = job_data.get("company_name") or comp_sess.employer_name or ""
            await completion_authorization_gate.check_live_policy(
                session=session,
                company_name=company_name,
                job_data=job_data,
            )
            grant_refs = list(comp_sess.authorization_grant_refs_json or [])

            form_bundle = await completion_form_schema_resolver.resolve_form_bundle(
                session=session,
                intent_id=comp_sess.intent_id,
                form_snapshot_id=comp_sess.form_snapshot_id,
            )
            snapshot: FormSnapshotSchema = form_bundle["snapshot"]
            mapping_by_field_id = dict(form_bundle["mapping_by_field_id"])
            sensitive_by_field_id = dict(form_bundle["sensitive_by_field_id"])

            # Ensure active Playwright page
            page = await self._ensure_live_page(session, comp_sess)
            await submission_boundary_guard.install_browser_route_guard(
                page, is_fixture_mode=comp_sess.is_fixture_mode
            )

            # Check origin & access/CAPTCHA/MFA gate
            completion_origin_validator.validate_live_page_origin(
                comp_sess.portal_origin, page.url, is_fixture_mode=comp_sess.is_fixture_mode
            )
            auth_state = await navigation_controller.check_auth_or_challenge_wall(page)
            comp_sess.auth_state = auth_state.value
            if auth_state not in (PortalAuthState.PUBLICLY_ACCESSIBLE, PortalAuthState.AUTHENTICATED):
                await completion_session_registry.transition_state(
                    session,
                    comp_sess,
                    CompletionSessionState.WAITING_FOR_AUTHENTICATION,
                    reason=f"Portal access gate '{auth_state.value}' encountered; pausing safely without bypass.",
                    actor="security_guard",
                )
                return self.to_session_schema(comp_sess)

            # Multi-step execution loop
            step_iter = 0
            pause_reason: Optional[CompletionSessionState] = None

            while step_iter < self.MAX_MULTI_STEP_ITERATIONS:
                step_iter += 1
                completion_authorization_gate.assert_emergency_stop_clear()

                # Live Schema & Locator Revalidation BEFORE touching any input!
                await completion_session_registry.transition_state(
                    session,
                    comp_sess,
                    CompletionSessionState.REVALIDATING_FORM,
                    reason=f"Revalidating live DOM schema & locator uniqueness before filling step '{comp_sess.current_step_key}'.",
                )
                reval = await dynamic_form_reinspector.validate_live_schema_and_locators(
                    page=page, expected_snapshot=snapshot
                )
                if reval["material_drift"]:
                    reinsp_res = await dynamic_form_reinspector.reinspect_with_stage32(
                        session,
                        completion_session=comp_sess,
                        actor_id=actor_id,
                        page=page,
                        override_profile=override_prof,
                    )
                    snapshot = reinsp_res["new_snapshot"]
                    # Reload updated Stage 32 mappings for reconstructed form!
                    refreshed_bundle = await completion_form_schema_resolver.resolve_form_bundle(
                        session=session,
                        intent_id=comp_sess.intent_id,
                        form_snapshot_id=snapshot.id,
                    )
                    mapping_by_field_id = dict(refreshed_bundle["mapping_by_field_id"])
                    sensitive_by_field_id = dict(refreshed_bundle["sensitive_by_field_id"])
                    plan = await execution_plan_compiler.compile_or_reuse_plan(
                        session,
                        session_id=comp_sess.id,
                        intent_id=comp_sess.intent_id,
                        snapshot=snapshot,
                        execution_mode=comp_sess.execution_mode,
                    )
                    comp_sess.active_plan_id = plan.id
                    comp_sess.active_plan_version = plan.plan_version
                    await self._emit_event(
                        session,
                        session_id=comp_sess.id,
                        intent_id=comp_sess.intent_id,
                        event_type="application.completion.form_revalidated",
                        message=f"Schema drift detected ({reval['stale_fields']}); reconstructed Stage 32 snapshot v{snapshot.version_number}.",
                    )

                await completion_recovery_manager.save_checkpoint(
                    session,
                    completion_session=comp_sess,
                    milestone_name="form_revalidated",
                    sequence_index=chk_seq,
                    completed_action_ids=completed_action_ids,
                    field_verifications=field_verifs,
                    attachment_states=att_states,
                    outstanding_reviews=[],
                    side_effect_refs=side_effect_ids,
                )
                chk_seq += 1

                # Process current visible non-submission fields cleanly
                await completion_session_registry.transition_state(
                    session,
                    comp_sess,
                    CompletionSessionState.FILLING_FIELDS,
                    reason=f"Executing approved inputs on step '{comp_sess.current_step_key}'.",
                )

                processed_keys: set[str] = set()
                idx = 0
                while idx < len(snapshot.fields):
                    fld = snapshot.fields[idx]
                    idx += 1

                    completion_authorization_gate.assert_emergency_stop_clear()
                    if not fld.is_visible:
                        continue
                    if fld.field_key in processed_keys:
                        continue
                    processed_keys.add(fld.field_key)

                    # Hard Submission Guard check
                    if fld.is_submission_control or fld.control_type == ControlType.SUBMISSION_CONTROL:
                        continue
                    if fld.control_type == ControlType.NAVIGATION_BUTTON:
                        continue

                    # Prompt Injection Check on visible field text
                    await completion_prompt_injection_guard.scan_and_audit(
                        session,
                        session_id=comp_sess.id,
                        intent_id=comp_sess.intent_id,
                        source_label=f"field:{fld.field_key}",
                        raw_text=fld.question_text,
                    )

                    # Check if already cleanly verified earlier (recovery idempotency!)
                    if fld.id in field_verifs and field_verifs[fld.id].startswith("verified"):
                        continue

                    # Execute File Upload Controls separately cleanly
                    if fld.control_type in (ControlType.FILE_UPLOAD, ControlType.CUSTOM_DROPZONE):
                        await completion_session_registry.transition_state(
                            session,
                            comp_sess,
                            CompletionSessionState.UPLOADING_APPROVED_DOCUMENTS,
                            reason=f"Handling document upload field '{fld.question_text}'.",
                        )
                        att_outcome = await self._process_attachment_field(
                            session=session,
                            comp_sess=comp_sess,
                            page=page,
                            fld=fld,
                            approved_documents=approved_documents,
                            actor_id=actor_id,
                            company_name=company_name,
                            grant_refs=grant_refs,
                            job_data=job_data,
                            simulate_timeout=req.simulate_upload_timeout_attachment,
                        )
                        if att_outcome:
                            att_states[fld.id] = att_outcome.upload_status
                            if att_outcome.upload_status in (
                                UploadOutcomeState.UPLOAD_COMPLETED_WHERE_CONFIRMED.value,
                                UploadOutcomeState.FILE_SELECTED_LOCALLY.value,
                            ):
                                comp_sess.attachments_verified_count += 1
                            elif att_outcome.upload_status == UploadOutcomeState.OUTCOME_UNKNOWN.value:
                                pause_reason = CompletionSessionState.PARTIALLY_COMPLETED
                        continue

                    # Ordinary / Selection / Date / Screening / Sensitive field processing
                    mapping = mapping_by_field_id.get(fld.id)
                    sens_row = sensitive_by_field_id.get(fld.id)
                    outcome_info = await self._process_single_field(
                        session=session,
                        comp_sess=comp_sess,
                        snapshot=snapshot,
                        page=page,
                        fld=fld,
                        mapping=mapping,
                        sens_row=sens_row,
                        applicant_ctx=applicant_ctx,
                        actor_id=actor_id,
                        company_name=company_name,
                        grant_refs=grant_refs,
                        job_data=job_data,
                        allow_visual_fallback=req.use_visual_fallback_for_custom and settings_cfg.enable_visual_fallback,
                        override_prof=override_prof,
                    )
                    if outcome_info.get("action_id"):
                        completed_action_ids.append(outcome_info["action_id"])
                    if outcome_info.get("verification_state"):
                        field_verifs[fld.id] = outcome_info["verification_state"]
                    if outcome_info.get("side_effect_id"):
                        side_effect_ids.append(outcome_info["side_effect_id"])
                    if outcome_info.get("requires_pause"):
                        pause_reason = outcome_info["requires_pause"]
                        # Keep filling safe independent fields if missing info/sensitive approval (Section 138!),
                        # ONLY break early if authorization expired / policy changed / emergency stop!
                        if outcome_info.get("halt_step_immediately"):
                            break

                    # Dynamic Conditional Trigger Reinspection (Required Test 146!)
                    is_conditional_candidate = (
                        outcome_info.get("verified_ok")
                        and (
                            any(c.source_field_id == fld.id for c in snapshot.conditions)
                            or fld.control_type
                            in (
                                ControlType.SELECT_DROPDOWN,
                                ControlType.COMBOBOX,
                                ControlType.RADIO_GROUP,
                                ControlType.CHECKBOX,
                            )
                        )
                    )
                    if is_conditional_candidate:
                        prev_keys = {f.field_key for f in snapshot.fields if f.is_visible}
                        live_vis_keys = set(
                            await page.evaluate(
                                """() => {
                                    const out = [];
                                    document.querySelectorAll('input, select, textarea').forEach(el => {
                                        let cur = el;
                                        while (cur && cur.nodeType === 1) {
                                            const st = window.getComputedStyle(cur);
                                            if (st.display === 'none' || st.visibility === 'hidden') return;
                                            cur = cur.parentElement;
                                        }
                                        const k = el.id || el.name;
                                        if (k) out.push(k);
                                    });
                                    return out;
                                }"""
                            )
                        )
                        dom_revealed = live_vis_keys - prev_keys
                        if dom_revealed or any(c.source_field_id == fld.id for c in snapshot.conditions):
                            prev_snap_id = snapshot.id
                            reinsp = await dynamic_form_reinspector.reinspect_with_stage32(
                                session,
                                completion_session=comp_sess,
                                actor_id=actor_id,
                                page=page,
                                override_profile=override_prof,
                            )
                            new_snap = reinsp["new_snapshot"]
                            revealed_ids = await dynamic_form_reinspector.record_conditional_reveal(
                                session,
                                completion_session=comp_sess,
                                trigger_field_id=fld.id,
                                trigger_question=fld.question_text,
                                approved_value=str(outcome_info.get("entered_value") or ""),
                                prev_snapshot_id=prev_snap_id,
                                new_snapshot=new_snap,
                                prev_field_keys=prev_keys,
                            )
                            if revealed_ids:
                                snapshot = new_snap
                                ref_bundle = await completion_form_schema_resolver.resolve_form_bundle(
                                    session=session,
                                    intent_id=comp_sess.intent_id,
                                    form_snapshot_id=snapshot.id,
                                )
                                mapping_by_field_id = dict(ref_bundle["mapping_by_field_id"])
                                sensitive_by_field_id = dict(ref_bundle["sensitive_by_field_id"])
                                # Re-iterate newly revealed fields by resetting index safely!
                                idx = 0
                                await self._emit_event(
                                    session,
                                    session_id=comp_sess.id,
                                    intent_id=comp_sess.intent_id,
                                    event_type="application.completion.conditional_branch_changed",
                                    message=f"Conditional question '{fld.field_key}' revealed {len(revealed_ids)} new fields; re-evaluated permissions.",
                                )

                # Save field group checkpoint
                await completion_recovery_manager.save_checkpoint(
                    session,
                    completion_session=comp_sess,
                    milestone_name="field_group_completed",
                    sequence_index=chk_seq,
                    completed_action_ids=completed_action_ids,
                    field_verifications=field_verifs,
                    attachment_states=att_states,
                    outstanding_reviews=[],
                    side_effect_refs=side_effect_ids,
                )
                chk_seq += 1

                # Inspect current step live validation errors
                await completion_session_registry.transition_state(
                    session,
                    comp_sess,
                    CompletionSessionState.VALIDATING_CURRENT_STEP,
                    reason=f"Checking portal validation state for step '{comp_sess.current_step_key}'.",
                )
                val_errs = await field_verification_engine.inspect_portal_validation_errors(
                    session,
                    completion_session_id=comp_sess.id,
                    intent_id=comp_sess.intent_id,
                    step_key=comp_sess.current_step_key,
                    page=page,
                )
                comp_sess.validation_errors_count = len(val_errs)

                # Halt intermediate step advancement if step has validation errors, paused auth/policy, or nav disabled
                if not req.allow_intermediate_navigation or pause_reason == CompletionSessionState.PAUSED:
                    break
                if val_errs:
                    break

                # Advance authorized intermediate step cleanly (blocks submit & ambiguous Continue!)
                await completion_session_registry.transition_state(
                    session,
                    comp_sess,
                    CompletionSessionState.NAVIGATING_AUTHORIZED_STEPS,
                    reason=f"Evaluating step transition from '{comp_sess.current_step_key}'.",
                )
                nav_res = await navigation_controller.evaluate_and_execute_step_advance(
                    session=session,
                    completion_session=comp_sess,
                    snapshot=snapshot,
                    page=page,
                    actor_id=actor_id,
                    company_name=company_name,
                    grant_refs=grant_refs,
                    allow_draft_save=req.allow_draft_save,
                    job_data=job_data,
                )
                if not nav_res["advanced"]:
                    if nav_res.get("ambiguous"):
                        pause_reason = CompletionSessionState.WAITING_FOR_APPROVAL
                    break

                # Reinspect newly arrived multi-step page via Stage 32!
                reinsp = await dynamic_form_reinspector.reinspect_with_stage32(
                    session,
                    completion_session=comp_sess,
                    actor_id=actor_id,
                    page=page,
                    override_profile=override_prof,
                )
                snapshot = reinsp["new_snapshot"]
                ref_bundle = await completion_form_schema_resolver.resolve_form_bundle(
                    session=session,
                    intent_id=comp_sess.intent_id,
                    form_snapshot_id=snapshot.id,
                )
                mapping_by_field_id = dict(ref_bundle["mapping_by_field_id"])
                sensitive_by_field_id = dict(ref_bundle["sensitive_by_field_id"])

                await completion_recovery_manager.save_checkpoint(
                    session,
                    completion_session=comp_sess,
                    milestone_name="step_completed",
                    sequence_index=chk_seq,
                    completed_action_ids=completed_action_ids,
                    field_verifications=field_verifs,
                    attachment_states=att_states,
                    outstanding_reviews=[],
                    side_effect_refs=side_effect_ids,
                )
                chk_seq += 1

            # Update counters & run 20-check Pre-Submission Verification!
            await self._refresh_session_counters(session, comp_sess)
            await completion_session_registry.transition_state(
                session,
                comp_sess,
                CompletionSessionState.PRE_SUBMISSION_VERIFICATION,
                reason="Running 20-check pre-submission verification and Stage 34 handoff builder.",
            )
            report = await pre_submission_verifier.evaluate_and_persist(
                session,
                completion_session=comp_sess,
                snapshot=snapshot,
                job_data=job_data,
                policy_allowed=True,
                auth_expired=False,
            )

            await completion_recovery_manager.save_checkpoint(
                session,
                completion_session=comp_sess,
                milestone_name="pre_submission_reviewed",
                sequence_index=chk_seq,
                completed_action_ids=completed_action_ids,
                field_verifications=field_verifs,
                attachment_states=att_states,
                outstanding_reviews=[],
                side_effect_refs=side_effect_ids,
            )

            # Determine honest non-Submitted terminal/pause Stage 33 state
            if report.readiness_state == PreSubmissionReadinessState.READY_FOR_STAGE34_REVIEW:
                final_state = CompletionSessionState.READY_FOR_SUBMISSION_HANDOFF
            elif report.readiness_state == PreSubmissionReadinessState.SENSITIVE_APPROVAL_REQUIRED:
                final_state = CompletionSessionState.WAITING_FOR_APPROVAL
            elif report.readiness_state == PreSubmissionReadinessState.MISSING_INFORMATION:
                final_state = CompletionSessionState.WAITING_FOR_INFORMATION
            elif pause_reason:
                final_state = pause_reason
            else:
                final_state = CompletionSessionState.PARTIALLY_COMPLETED

            await completion_session_registry.transition_state(
                session,
                comp_sess,
                final_state,
                reason=f"Stage 33 execution halted safely before submission (readiness: {report.readiness_state.value}).",
                actor=actor_id,
            )
            await self._emit_event(
                session,
                session_id=comp_sess.id,
                intent_id=comp_sess.intent_id,
                event_type="application.completion.pre_submission_ready",
                message=f"Pre-submission readiness: {report.readiness_state.value} (submitted_in_stage33=False).",
            )
            await session.flush()
            return self.to_session_schema(comp_sess)

        except EmergencyStopBlockedError as exc:
            await completion_session_registry.transition_state(
                session,
                comp_sess,
                CompletionSessionState.PAUSED,
                reason=str(exc),
                actor="emergency_stop",
                error_message=str(exc),
            )
            await self._emit_event(
                session,
                session_id=comp_sess.id,
                intent_id=comp_sess.intent_id,
                event_type="application.completion.emergency_stop",
                message=str(exc),
                severity="critical",
            )
            raise

        except AuthorizationBlockedError as exc:
            await completion_session_registry.transition_state(
                session,
                comp_sess,
                CompletionSessionState.PAUSED,
                reason=str(exc),
                actor="policy_guard",
                error_message=str(exc),
            )
            raise

        except SubmissionBoundaryViolationError:
            raise

        except Exception as exc:
            session.add(
                ApplicationCompletionErrorModel(
                    session_id=comp_sess.id,
                    error_code=type(exc).__name__,
                    category="execution_error",
                    message=str(exc),
                    is_recoverable=True,
                )
            )
            await completion_session_registry.transition_state(
                session,
                comp_sess,
                CompletionSessionState.FAILED,
                reason=f"Execution failed safely before submission: {exc}",
                error_message=str(exc),
            )
            raise
        finally:
            try:
                await completion_ownership_manager.release_lease(session, comp_sess.intent_id, comp_sess.id)
                await session.commit()
            except Exception:
                try:
                    await session.rollback()
                    async with async_session_factory() as cleanup_db:
                        await completion_ownership_manager.release_lease(
                            cleanup_db, comp_sess.intent_id, comp_sess.id
                        )
                        await cleanup_db.commit()
                except Exception:
                    pass

    async def _process_single_field(
        self,
        *,
        session: AsyncSession,
        comp_sess: ApplicationCompletionSessionModel,
        snapshot: FormSnapshotSchema,
        page: Any,
        fld: FormFieldSchema,
        mapping: Any,
        sens_row: Any,
        applicant_ctx: dict[str, Any],
        actor_id: str,
        company_name: str,
        grant_refs: list[str],
        job_data: dict[str, Any],
        allow_visual_fallback: bool,
        override_prof: Optional[dict[str, Any]],
    ) -> dict[str, Any]:
        resolved = completion_field_resolver.resolve_field_value(
            field=fld, mapping=mapping, applicant_ctx=applicant_ctx
        )
        res_status = resolved["status"]

        # Check if human reviewer already resolved missing/review value for this field
        existing_rev = (
            await session.execute(
                select(ApplicationCompletionReviewRequestModel).where(
                    ApplicationCompletionReviewRequestModel.session_id == comp_sess.id,
                    ApplicationCompletionReviewRequestModel.field_id == fld.id,
                )
            )
        ).scalars().first()
        if existing_rev and existing_rev.status == "approved":
            if existing_rev.resolved_value is not None:
                resolved["value"] = existing_rev.resolved_value
                res_status = "resolved"
                resolved["value_source_system"] = f"human_review:{existing_rev.id}"
            elif res_status == "review_required":
                res_status = "resolved"

        se_type = completion_side_effect_classifier.classify_field_action(
            fld, autosave_detected_on_form=snapshot.autosave_detected
        )
        cap_id = completion_authorization_gate.resolve_capability_for_field(
            fld.control_type.value, fld.semantic_category.value, se_type
        )
        is_sens = bool(fld.is_sensitive or fld.is_legal_attestation or fld.is_voluntary_disclosure or sens_row)

        val_str = str(resolved.get("value") or "")
        redacted_prev = completion_data_minimization.redact_for_storage(
            val_str if val_str else None,
            is_sensitive=is_sens,
            field_label=fld.question_text,
        )
        fp = completion_data_minimization.fingerprint_value(val_str) if val_str else ""

        action_row = ApplicationCompletionFieldActionModel(
            session_id=comp_sess.id,
            intent_id=comp_sess.intent_id,
            form_step_key=comp_sess.current_step_key,
            field_id=fld.id,
            field_key=fld.field_key,
            field_label=fld.question_text,
            control_type=fld.control_type.value,
            semantic_category=fld.semantic_category.value,
            capability_id=cap_id,
            value_source_system=str(resolved.get("value_source_system") or "missing"),
            value_source_ref=resolved.get("value_source_ref"),
            data_classification="sensitive" if is_sens else "applicant_factual",
            redacted_value_preview=redacted_prev,
            value_fingerprint=fp,
            locator_candidates_json=[loc.model_dump(mode="json") for loc in fld.locators],
            side_effect_type=se_type.value,
            status=FieldActionStatus.VALIDATING.value,
            verification_state=VerificationOutcomeState.UNKNOWN.value,
        )
        session.add(action_row)
        await session.flush()

        # Optional skipped field
        if res_status == "optional_skipped":
            action_row.status = FieldActionStatus.SKIPPED.value
            await session.flush()
            return {"action_id": action_row.id, "verified_ok": False}

        # Missing / Conflicted / Experience Inflation / Over-Limit -> NEVER fabricate!
        if res_status in ("missing_or_conflicted", "review_required"):
            action_row.status = FieldActionStatus.REQUIRES_REVIEW.value
            action_row.requires_review = True
            action_row.review_reason = resolved.get("issue")
            if not existing_rev:
                session.add(
                    ApplicationCompletionReviewRequestModel(
                        session_id=comp_sess.id,
                        intent_id=comp_sess.intent_id,
                        field_action_id=action_row.id,
                        field_id=fld.id,
                        review_type="missing_fact_or_review" if res_status == "missing_or_conflicted" else "human_review_required",
                        title=f"Input Needed: {fld.question_text[:120]}",
                        details=str(resolved.get("issue") or "Manual clarification required."),
                        priority="high",
                        status="pending",
                    )
                )
                await session.flush()
            return {
                "action_id": action_row.id,
                "verified_ok": False,
                "requires_pause": CompletionSessionState.WAITING_FOR_INFORMATION,
            }

        # Sensitive disclosure / legal attestation / voluntary disclosure approval gate
        stmt_hash = completion_data_minimization.fingerprint_value(fld.question_text)
        if is_sens or res_status == "sensitive_approval_required":
            existing_sa = (
                await session.execute(
                    select(ApplicationCompletionSensitiveApprovalModel).where(
                        ApplicationCompletionSensitiveApprovalModel.session_id == comp_sess.id,
                        ApplicationCompletionSensitiveApprovalModel.field_id == fld.id,
                    )
                )
            ).scalar_one_or_none()
            if not existing_sa:
                sens_cat = (
                    sens_row.sensitivity_category.value
                    if sens_row
                    else fld.semantic_category.value
                )
                session.add(
                    ApplicationCompletionSensitiveApprovalModel(
                        session_id=comp_sess.id,
                        intent_id=comp_sess.intent_id,
                        field_id=fld.id,
                        sensitivity_category=sens_cat,
                        statement_text=fld.question_text,
                        statement_version_hash=stmt_hash,
                        requested_action_value=val_str if not fld.is_voluntary_disclosure else None,
                        authorization_scope_json={"intent_id": comp_sess.intent_id, "origin": comp_sess.portal_origin},
                        decision="pending",
                    )
                )
                await session.flush()

        # Check Stage 14 Grant + Policy + Scoped Sensitive Approval!
        auth_res = await completion_authorization_gate.authorize_action(
            session=session,
            intent_id=comp_sess.intent_id,
            session_id=comp_sess.id,
            actor_id=actor_id,
            applicant_profile_id=comp_sess.applicant_profile_id,
            capability_id=cap_id,
            portal_url=comp_sess.approved_destination_url,
            company_name=company_name,
            side_effect_type=se_type,
            field_id=fld.id,
            is_sensitive=fld.is_sensitive,
            is_legal_attestation=fld.is_legal_attestation,
            is_voluntary_disclosure=fld.is_voluntary_disclosure,
            statement_version_hash=stmt_hash,
            grant_refs=grant_refs,
            job_data=job_data,
        )

        if not auth_res["authorized"]:
            action_row.status = FieldActionStatus.REQUIRES_REVIEW.value
            action_row.requires_review = True
            action_row.review_reason = auth_res["reason"]
            session.add(
                ApplicationCompletionReviewRequestModel(
                    session_id=comp_sess.id,
                    intent_id=comp_sess.intent_id,
                    field_action_id=action_row.id,
                    field_id=fld.id,
                    review_type="sensitive_approval_required" if is_sens else "authorization_grant_required",
                    title=f"Approval Required: {fld.question_text[:120]}",
                    details=auth_res["reason"],
                    priority="critical" if fld.is_legal_attestation else "high",
                    status="pending",
                    requested_value_preview=redacted_prev,
                )
            )
            await session.flush()
            return {
                "action_id": action_row.id,
                "verified_ok": False,
                "requires_pause": CompletionSessionState.WAITING_FOR_APPROVAL,
            }

        action_row.authorization_grant_ref = auth_res.get("grant_ref")

        # Record Side Effect Ledger & Execute Hybrid DOM -> AX -> Visual Interaction
        se = await side_effect_ledger.record_attempt(
            session=session,
            session_id=comp_sess.id,
            intent_id=comp_sess.intent_id,
            step_key=comp_sess.current_step_key,
            field_id=fld.id,
            action_type=cap_id,
            side_effect_classification=se_type,
            authorization_ref=auth_res.get("grant_ref"),
            input_fingerprint=fp,
        )

        try:
            action_row.status = FieldActionStatus.EXECUTING.value
            exec_res = await hybrid_form_executor.execute_field_interaction(
                db_session=session,
                browser_session_id=comp_sess.browser_session_id or "",
                page=page,
                field=fld,
                target_value=val_str,
                allow_visual_fallback=allow_visual_fallback,
            )
            action_row.execution_method = exec_res["execution_method"].value
            action_row.selected_locator = exec_res["locator_used"]

            session.add(
                ApplicationCompletionFieldAttemptModel(
                    field_action_id=action_row.id,
                    session_id=comp_sess.id,
                    attempt_number=1,
                    execution_method=exec_res["execution_method"].value,
                    locator_used=exec_res["locator_used"],
                    outcome="executed",
                    duration_ms=float(exec_res.get("duration_ms") or 0.0),
                )
            )

            # Specialized selection/text answer tracking records
            if fld.control_type in (
                ControlType.SELECT_DROPDOWN,
                ControlType.COMBOBOX,
                ControlType.RADIO_GROUP,
                ControlType.CHECKBOX,
            ):
                detail = exec_res.get("outcome_detail") or {}
                session.add(
                    ApplicationCompletionSelectionActionModel(
                        session_id=comp_sess.id,
                        field_action_id=action_row.id,
                        control_kind=fld.control_type.value,
                        available_options_json=detail.get("live_options", []),
                        selected_option_label=detail.get("selected_label") or val_str,
                        selected_option_value=val_str,
                        verified_selected_value=val_str,
                        triggers_autosave=(se_type == CompletionSideEffectType.POSSIBLE_REMOTE_AUTOSAVE),
                        outcome="selected",
                    )
                )

            if fld.control_type == ControlType.TEXTAREA or fld.semantic_category == SemanticCategory.SCREENING_QUESTION:
                session.add(
                    ApplicationCompletionTextAnswerModel(
                        session_id=comp_sess.id,
                        field_action_id=action_row.id,
                        question_text=fld.question_text,
                        approved_answer_id=mapping.approved_answer_id if mapping else resolved.get("value_source_ref"),
                        answer_version=mapping.source_version if mapping else "v1",
                        max_length_limit=resolved.get("max_length"),
                        entered_char_count=len(val_str),
                        truncated_detected=False,
                        readback_matched=True,
                    )
                )

            # Post-Action Verification (Readback — NEVER trust raw fill without readback!)
            action_row.status = FieldActionStatus.VERIFICATION_PENDING.value
            ver_rec = await field_verification_engine.verify_field_state(
                session,
                completion_session_id=comp_sess.id,
                field_action_id=action_row.id,
                field=fld,
                page=page,
                locator_str=exec_res["locator_used"],
                expected_value=val_str,
                is_sensitive=is_sens,
                screenshot_ref=exec_res.get("screenshot_ref"),
            )
            action_row.verification_state = ver_rec.verification_state

            verified_ok = ver_rec.verification_state in (
                VerificationOutcomeState.VERIFIED_EXACT.value,
                VerificationOutcomeState.VERIFIED_NORMALIZED_EQUIVALENT.value,
                VerificationOutcomeState.VISUALLY_SUPPORTED.value,
            )
            action_row.status = FieldActionStatus.VERIFIED.value if verified_ok else FieldActionStatus.FAILED.value
            if verified_ok:
                comp_sess.fields_filled_count += 1
                comp_sess.fields_verified_count += 1
            else:
                action_row.error_message = ver_rec.explanation

            await side_effect_ledger.finalize_outcome(
                session,
                se,
                outcome=SideEffectOutcome.COMPLETED if verified_ok else SideEffectOutcome.FAILED,
                evidence=ver_rec.explanation,
            )
            await session.flush()
            return {
                "action_id": action_row.id,
                "verification_state": ver_rec.verification_state,
                "side_effect_id": se.id,
                "verified_ok": verified_ok,
                "entered_value": val_str,
            }

        except Exception as exc:
            action_row.status = FieldActionStatus.FAILED.value
            action_row.error_message = str(exc)
            session.add(
                ApplicationCompletionFieldAttemptModel(
                    field_action_id=action_row.id,
                    session_id=comp_sess.id,
                    attempt_number=1,
                    execution_method=ExecutionMethod.DOM_STRUCTURAL.value,
                    outcome="failed",
                    error_detail=str(exc),
                )
            )
            await side_effect_ledger.finalize_outcome(
                session, se, outcome=SideEffectOutcome.FAILED, evidence=str(exc)
            )
            await session.flush()
            return {"action_id": action_row.id, "side_effect_id": se.id, "verified_ok": False}

    async def _process_attachment_field(
        self,
        *,
        session: AsyncSession,
        comp_sess: ApplicationCompletionSessionModel,
        page: Any,
        fld: FormFieldSchema,
        approved_documents: list[dict[str, Any]],
        actor_id: str,
        company_name: str,
        grant_refs: list[str],
        job_data: dict[str, Any],
        simulate_timeout: bool,
    ) -> Optional[ApplicationCompletionDocumentAttachmentModel]:
        cap_id = completion_authorization_gate.resolve_capability_for_field(
            fld.control_type.value, fld.semantic_category.value, CompletionSideEffectType.EXTERNAL_DOCUMENT_UPLOAD
        )
        # Document upload STRICTLY requires explicit attach.* grant!
        auth_res = await completion_authorization_gate.authorize_action(
            session=session,
            intent_id=comp_sess.intent_id,
            session_id=comp_sess.id,
            actor_id=actor_id,
            applicant_profile_id=comp_sess.applicant_profile_id,
            capability_id=cap_id,
            portal_url=comp_sess.approved_destination_url,
            company_name=company_name,
            side_effect_type=CompletionSideEffectType.EXTERNAL_DOCUMENT_UPLOAD,
            field_id=fld.id,
            grant_refs=grant_refs,
            job_data=job_data,
        )
        if not auth_res["authorized"]:
            session.add(
                ApplicationCompletionReviewRequestModel(
                    session_id=comp_sess.id,
                    intent_id=comp_sess.intent_id,
                    field_id=fld.id,
                    review_type="upload_authorization_required",
                    title=f"Upload Authorization Required: {fld.question_text}",
                    details=auth_res["reason"],
                    priority="critical",
                    status="pending",
                )
            )
            await session.flush()
            return None

        try:
            doc = attachment_manager.resolve_matching_document(
                field=fld,
                approved_documents=approved_documents,
                session_profile_id=comp_sess.applicant_profile_id,
                intent_id=comp_sess.intent_id,
            )
            file_path, actual_hash, file_size = attachment_manager.validate_artifact_for_field(doc, fld)
            loc_str, _, _ = await hybrid_form_executor.resolve_live_locator(page, fld)
            if not loc_str:
                raise StaleFormStructureError(f"Upload locator unavailable for '{fld.field_key}'.")

            return await attachment_manager.execute_upload_with_verification(
                session,
                completion_session_id=comp_sess.id,
                intent_id=comp_sess.intent_id,
                applicant_profile_id=comp_sess.applicant_profile_id,
                browser_session_id=comp_sess.browser_session_id or "",
                page=page,
                field=fld,
                locator_str=loc_str,
                doc=doc,
                file_path=file_path,
                actual_hash=actual_hash,
                file_size=file_size,
                grant_ref=auth_res.get("grant_ref") or "upload_grant",
                step_key=comp_sess.current_step_key,
                simulate_timeout=simulate_timeout,
            )
        except (UnsupportedFileTypeError, DocumentIntegrityError, SessionOwnershipError) as exc:
            blocked = ApplicationCompletionDocumentAttachmentModel(
                session_id=comp_sess.id,
                intent_id=comp_sess.intent_id,
                applicant_profile_id=comp_sess.applicant_profile_id,
                field_id=fld.id,
                document_type="resume",
                artifact_id="unattached",
                filename="blocked_artifact",
                file_format="unknown",
                upload_status=UploadOutcomeState.BLOCKED.value,
                error_message=str(exc),
            )
            session.add(blocked)
            session.add(
                ApplicationCompletionReviewRequestModel(
                    session_id=comp_sess.id,
                    intent_id=comp_sess.intent_id,
                    field_id=fld.id,
                    review_type="unsupported_or_invalid_document",
                    title=f"Document Issue on '{fld.question_text}'",
                    details=str(exc),
                    priority="high",
                    status="pending",
                )
            )
            await session.flush()
            return blocked

    async def _ensure_live_page(
        self, session: AsyncSession, comp_sess: ApplicationCompletionSessionModel
    ):
        live = (
            self.browser_service.session_manager.get_live_session(comp_sess.browser_session_id)
            if comp_sess.browser_session_id
            else None
        )
        if not live:
            created = await self.browser_service.create_session(
                session,
                BrowserSessionCreateRequest(
                    profile_id=comp_sess.applicant_profile_id,
                    browser_type=BrowserType.CHROMIUM,
                    is_headless=True,
                    metadata={"stage": "stage33_completion", "session_id": comp_sess.id},
                ),
            )
            comp_sess.browser_session_id = created.id
            live = self.browser_service.session_manager.get_live_session(created.id)
            tab = live.tab_manager.get_active_tab()
            comp_sess.tab_id = tab.tab_id if tab else None

        page = live.get_active_page()
        fixture_html = self._fixture_html_by_session.get(comp_sess.id)
        if comp_sess.is_fixture_mode and fixture_html and (page.url == "about:blank" or not page.url.startswith("http")):
            await page.set_content(fixture_html)
        elif not comp_sess.is_fixture_mode and (page.url == "about:blank" or comp_sess.portal_origin not in page.url):
            await page.goto(comp_sess.approved_destination_url, wait_until="domcontentloaded", timeout=15000)

        return page

    async def _refresh_session_counters(
        self, session: AsyncSession, comp_sess: ApplicationCompletionSessionModel
    ) -> None:
        comp_sess.pending_reviews_count = (
            await session.execute(
                select(func.count(ApplicationCompletionReviewRequestModel.id)).where(
                    ApplicationCompletionReviewRequestModel.session_id == comp_sess.id,
                    ApplicationCompletionReviewRequestModel.status == "pending",
                )
            )
        ).scalar() or 0

    # -------------------------------------------------------------------------
    # Pause, Resume (Crash Recovery), Cancel & Review Operations
    # -------------------------------------------------------------------------

    async def pause_session(
        self, session: AsyncSession, session_id: str, reason: str, actor_id: str = "default_user"
    ) -> CompletionSessionSchema:
        comp_sess = await completion_session_registry.get_by_id(session, session_id)
        if not comp_sess:
            raise SessionNotFoundError(f"Completion session '{session_id}' not found.")
        completion_ownership_manager.assert_actor_owns_intent(comp_sess.owner_id, actor_id)
        await completion_session_registry.transition_state(
            session, comp_sess, CompletionSessionState.PAUSED, reason=reason, actor=actor_id
        )
        await self._emit_event(
            session,
            session_id=comp_sess.id,
            intent_id=comp_sess.intent_id,
            event_type="application.completion.session_paused",
            message=reason,
            actor=actor_id,
        )
        return self.to_session_schema(comp_sess)

    async def resume_session(
        self,
        session: AsyncSession,
        session_id: str,
        *,
        actor_id: str = "default_user",
        user_takeover_completed: bool = False,
        override_html_fixture: Optional[str] = None,
    ) -> CompletionSessionSchema:
        completion_authorization_gate.assert_emergency_stop_clear()
        comp_sess = await completion_session_registry.get_by_id(session, session_id)
        if not comp_sess:
            raise SessionNotFoundError(f"Completion session '{session_id}' not found.")
        completion_ownership_manager.assert_actor_owns_intent(comp_sess.owner_id, actor_id)

        if override_html_fixture is not None:
            self._fixture_html_by_session[comp_sess.id] = override_html_fixture

        await completion_session_registry.transition_state(
            session,
            comp_sess,
            CompletionSessionState.RECOVERING,
            reason="Resuming completion session from latest durable checkpoint and reconciling outcomes.",
            actor=actor_id,
        )
        await self._emit_event(
            session,
            session_id=comp_sess.id,
            intent_id=comp_sess.intent_id,
            event_type="application.completion.recovery_started",
            message="Crash/pause recovery started.",
            actor=actor_id,
        )

        # Ensure live browser session exists cleanly (restarts crashed browser if needed)
        live_page = await self._ensure_live_page(session, comp_sess)

        # Reconcile any OutcomeUnknown attachments against live DOM state cleanly (no blind duplicate!)
        unknown_effects = await side_effect_ledger.get_unknown_outcomes(session, comp_sess.id)
        reconciled_cnt = 0
        atts = (
            await session.execute(
                select(ApplicationCompletionDocumentAttachmentModel).where(
                    ApplicationCompletionDocumentAttachmentModel.session_id == comp_sess.id,
                    ApplicationCompletionDocumentAttachmentModel.upload_status == UploadOutcomeState.OUTCOME_UNKNOWN.value,
                )
            )
        ).scalars().all()
        reconciled_by_field: dict[str, str] = {}
        for att in atts:
            dom_st = await attachment_manager._inspect_live_upload_dom_state(
                live_page, "input[type='file']", att.filename
            )
            if dom_st["confirmed_on_page"] or dom_st["filename_present"]:
                reconciled_cnt += 1
                att.upload_status = (
                    UploadOutcomeState.UPLOAD_COMPLETED_WHERE_CONFIRMED.value
                    if dom_st["confirmed_on_page"]
                    else UploadOutcomeState.FILE_SELECTED_LOCALLY.value
                )
                reconciled_by_field[att.field_id] = att.upload_status
            else:
                att.upload_status = UploadOutcomeState.OUTCOME_UNKNOWN.value
                reconciled_by_field[att.field_id] = UploadOutcomeState.OUTCOME_UNKNOWN.value

        for se in unknown_effects:
            resolved_state = reconciled_by_field.get(se.field_id or "")
            is_confirmed = resolved_state in (
                UploadOutcomeState.UPLOAD_COMPLETED_WHERE_CONFIRMED.value,
                UploadOutcomeState.FILE_SELECTED_LOCALLY.value,
            )
            await side_effect_ledger.finalize_outcome(
                session,
                se,
                outcome=SideEffectOutcome.COMPLETED if is_confirmed else SideEffectOutcome.OUTCOME_UNKNOWN,
                evidence=(
                    "Reconciled against live portal DOM."
                    if is_confirmed
                    else "Portal state uncertain; blind duplicate retry blocked."
                ),
                retry_state="reconciled" if is_confirmed else "blocked_awaiting_reconciliation",
            )

        chk = await completion_recovery_manager.get_latest_checkpoint(session, comp_sess.id)
        await completion_recovery_manager.record_recovery_event(
            session,
            session_id=comp_sess.id,
            checkpoint_id=chk.id if chk else None,
            failure_type="user_takeover" if user_takeover_completed else "browser_crash_or_restart",
            summary=f"Recovered from checkpoint '{chk.milestone_name if chk else 'none'}' and reconciled {len(unknown_effects)} uncertain side effects.",
            reconciled_unknown_outcomes=reconciled_cnt,
            resumed_from_step=comp_sess.current_step_key,
            outcome="resumed",
        )
        await self._emit_event(
            session,
            session_id=comp_sess.id,
            intent_id=comp_sess.intent_id,
            event_type="application.completion.recovery_completed",
            message="Recovery completed cleanly; resuming authorized completion steps.",
            actor=actor_id,
        )

        # Resume filling remaining unverified steps without duplicating confirmed actions!
        return await self.start_completion(
            session,
            comp_sess.id,
            actor_id=actor_id,
            req=CompletionStartRequest(allow_intermediate_navigation=True),
        )

    async def cancel_session(
        self, session: AsyncSession, session_id: str, reason: str, actor_id: str = "default_user"
    ) -> CompletionSessionSchema:
        comp_sess = await completion_session_registry.get_by_id(session, session_id)
        if not comp_sess:
            raise SessionNotFoundError(f"Completion session '{session_id}' not found.")
        completion_ownership_manager.assert_actor_owns_intent(comp_sess.owner_id, actor_id)
        await completion_ownership_manager.release_lease(session, comp_sess.intent_id, comp_sess.id)

        if comp_sess.browser_session_id:
            try:
                await self.browser_service.close_session(session, comp_sess.browser_session_id)
            except Exception:
                pass

        await completion_session_registry.transition_state(
            session, comp_sess, CompletionSessionState.CANCELLED, reason=reason, actor=actor_id
        )
        await self._emit_event(
            session,
            session_id=comp_sess.id,
            intent_id=comp_sess.intent_id,
            event_type="application.completion.session_cancelled",
            message=reason,
            actor=actor_id,
        )
        return self.to_session_schema(comp_sess)

    async def resolve_review(
        self,
        session: AsyncSession,
        review_id: str,
        req: ReviewResolveRequest,
        actor_id: str = "default_user",
    ) -> ReviewQueueItemSchema:
        rev = (
            await session.execute(
                select(ApplicationCompletionReviewRequestModel).where(
                    ApplicationCompletionReviewRequestModel.id == review_id
                )
            )
        ).scalar_one_or_none()
        if not rev:
            raise ReviewNotFoundError(f"Review request '{review_id}' not found.")

        dec_low = req.decision.strip().lower()
        rev.status = "approved" if dec_low in ("approve", "provide_value", "decline_to_state") else "rejected"
        rev.reviewer_actor = actor_id
        rev.resolution_notes = req.notes
        rev.resolved_value = req.approved_value
        rev.resolved_at = datetime.now(UTC)

        # Update associated SensitiveApproval record cleanly when applicable!
        if rev.field_id:
            sa = (
                await session.execute(
                    select(ApplicationCompletionSensitiveApprovalModel).where(
                        ApplicationCompletionSensitiveApprovalModel.session_id == rev.session_id,
                        ApplicationCompletionSensitiveApprovalModel.field_id == rev.field_id,
                    )
                )
            ).scalar_one_or_none()
            if sa:
                sa.decision = "approved" if dec_low in ("approve", "provide_value", "decline_to_state") else "rejected"
                sa.decided_by = actor_id
                sa.decided_at = datetime.now(UTC)
                sa.expires_at = datetime.now(UTC) + timedelta(hours=max(1, req.expires_hours))
                if req.approved_value is not None:
                    sa.requested_action_value = req.approved_value

        session.add(
            ApplicationCompletionAuditEventModel(
                session_id=rev.session_id,
                intent_id=rev.intent_id,
                event_type="review.resolved",
                actor=actor_id,
                severity="info",
                message=f"Review '{rev.title}' resolved ({req.decision}).",
                details_json={"review_id": rev.id, "decision": req.decision},
            )
        )
        await session.flush()
        return self.to_review_schema(rev)

    async def generate_pre_submission_report(
        self,
        session: AsyncSession,
        session_id: str,
        *,
        policy_allowed: bool = True,
        auth_expired: bool = False,
        form_structure_changed: bool = False,
        destination_changed: bool = False,
    ) -> PreSubmissionReportSchema:
        comp_sess = await completion_session_registry.get_by_id(session, session_id)
        if not comp_sess:
            raise SessionNotFoundError(f"Completion session '{session_id}' not found.")
        form_bundle = await completion_form_schema_resolver.resolve_form_bundle(
            session, comp_sess.intent_id, comp_sess.form_snapshot_id
        )
        dossier_bundle = await completion_dossier_resolver.resolve_and_validate(
            session, comp_sess.intent_id, comp_sess.owner_id, comp_sess.dossier_id
        )
        return await pre_submission_verifier.evaluate_and_persist(
            session,
            completion_session=comp_sess,
            snapshot=form_bundle["snapshot"],
            job_data=dossier_bundle["job_data"],
            policy_allowed=policy_allowed,
            auth_expired=auth_expired,
            form_structure_changed=form_structure_changed,
            destination_changed=destination_changed,
        )

    # -------------------------------------------------------------------------
    # Queries, Settings & Diagnostics
    # -------------------------------------------------------------------------

    async def get_overview_stats(self, session: AsyncSession) -> CompletionOverviewStats:
        total = (await session.execute(select(func.count(ApplicationCompletionSessionModel.id)))).scalar() or 0
        active = (
            await session.execute(
                select(func.count(ApplicationCompletionSessionModel.id)).where(
                    ApplicationCompletionSessionModel.state.not_in(["cancelled", "failed"])
                )
            )
        ).scalar() or 0
        filling = (
            await session.execute(
                select(func.count(ApplicationCompletionSessionModel.id)).where(
                    ApplicationCompletionSessionModel.state.in_(["filling_fields", "uploading_approved_documents"])
                )
            )
        ).scalar() or 0
        partial = (
            await session.execute(
                select(func.count(ApplicationCompletionSessionModel.id)).where(
                    ApplicationCompletionSessionModel.state == CompletionSessionState.PARTIALLY_COMPLETED.value
                )
            )
        ).scalar() or 0
        paused = (
            await session.execute(
                select(func.count(ApplicationCompletionSessionModel.id)).where(
                    ApplicationCompletionSessionModel.state.in_(["paused", "waiting_for_authentication", "waiting_for_approval", "waiting_for_information"])
                )
            )
        ).scalar() or 0
        failed = (
            await session.execute(
                select(func.count(ApplicationCompletionSessionModel.id)).where(
                    ApplicationCompletionSessionModel.state == CompletionSessionState.FAILED.value
                )
            )
        ).scalar() or 0
        handoff_ready = (
            await session.execute(
                select(func.count(ApplicationCompletionSessionModel.id)).where(
                    ApplicationCompletionSessionModel.ready_for_stage34_handoff.is_(True)
                )
            )
        ).scalar() or 0
        verified_fields = (
            await session.execute(
                select(func.count(ApplicationCompletionFieldActionModel.id)).where(
                    ApplicationCompletionFieldActionModel.status == FieldActionStatus.VERIFIED.value
                )
            )
        ).scalar() or 0
        att_confirmed = (
            await session.execute(
                select(func.count(ApplicationCompletionDocumentAttachmentModel.id)).where(
                    ApplicationCompletionDocumentAttachmentModel.upload_status.in_(
                        [
                            UploadOutcomeState.UPLOAD_COMPLETED_WHERE_CONFIRMED.value,
                            UploadOutcomeState.FILE_SELECTED_LOCALLY.value,
                        ]
                    )
                )
            )
        ).scalar() or 0
        val_errs = (
            await session.execute(
                select(func.count(ApplicationCompletionValidationResultModel.id)).where(
                    ApplicationCompletionValidationResultModel.is_resolved.is_(False)
                )
            )
        ).scalar() or 0
        pending_sens = (
            await session.execute(
                select(func.count(ApplicationCompletionSensitiveApprovalModel.id)).where(
                    ApplicationCompletionSensitiveApprovalModel.decision == "pending"
                )
            )
        ).scalar() or 0
        pending_rev = (
            await session.execute(
                select(func.count(ApplicationCompletionReviewRequestModel.id)).where(
                    ApplicationCompletionReviewRequestModel.status == "pending"
                )
            )
        ).scalar() or 0

        return CompletionOverviewStats(
            status="operational",
            active_sessions=active,
            total_sessions=total,
            sessions_filling=filling,
            sessions_partially_completed=partial,
            sessions_paused=paused,
            sessions_failed=failed,
            ready_for_stage34_handoff_count=handoff_ready,
            fields_verified_total=verified_fields,
            files_attached_confirmed_count=att_confirmed,
            validation_errors_total=val_errs,
            pending_sensitive_approvals=pending_sens,
            pending_reviews_count=pending_rev,
            submissions_executed_count=0,
        )

    async def get_settings(self, session: AsyncSession) -> CompletionSettingsConfig:
        rec = (
            await session.execute(
                select(ApplicationCompletionSettingsModel).where(ApplicationCompletionSettingsModel.id == "default")
            )
        ).scalar_one_or_none()
        if not rec:
            rec = ApplicationCompletionSettingsModel(id="default")
            session.add(rec)
            await session.flush()
        return CompletionSettingsConfig(
            prefer_deterministic_dom=rec.prefer_deterministic_dom,
            enable_visual_fallback=rec.enable_visual_fallback,
            max_concurrent_completions=rec.max_concurrent_completions,
            capture_verification_screenshots=rec.capture_verification_screenshots,
            redact_sensitive_values=rec.redact_sensitive_values,
            allow_authorized_autosave=rec.allow_authorized_autosave,
            strict_submission_boundary_locked=True,
        )

    async def update_settings(
        self, session: AsyncSession, cfg: CompletionSettingsConfig
    ) -> CompletionSettingsConfig:
        rec = (
            await session.execute(
                select(ApplicationCompletionSettingsModel).where(ApplicationCompletionSettingsModel.id == "default")
            )
        ).scalar_one_or_none()
        if not rec:
            rec = ApplicationCompletionSettingsModel(id="default")
            session.add(rec)
        rec.prefer_deterministic_dom = cfg.prefer_deterministic_dom
        rec.enable_visual_fallback = cfg.enable_visual_fallback
        rec.max_concurrent_completions = cfg.max_concurrent_completions
        rec.capture_verification_screenshots = cfg.capture_verification_screenshots
        rec.redact_sensitive_values = cfg.redact_sensitive_values
        rec.allow_authorized_autosave = cfg.allow_authorized_autosave
        rec.strict_submission_boundary_locked = True
        await session.flush()
        return await self.get_settings(session)

    # -------------------------------------------------------------------------
    # Schema Mappers
    # -------------------------------------------------------------------------

    @staticmethod
    def to_session_schema(rec: ApplicationCompletionSessionModel) -> CompletionSessionSchema:
        return CompletionSessionSchema(
            id=rec.id,
            intent_id=rec.intent_id,
            owner_id=rec.owner_id,
            applicant_profile_id=rec.applicant_profile_id,
            applicant_snapshot_version=rec.applicant_snapshot_version,
            dossier_id=rec.dossier_id,
            dossier_version=rec.dossier_version,
            canonical_job_id=rec.canonical_job_id,
            canonical_job_version=rec.canonical_job_version,
            employer_id=rec.employer_id,
            employer_name=rec.employer_name,
            job_title=rec.job_title,
            form_snapshot_id=rec.form_snapshot_id,
            form_version=rec.form_version,
            portal_id=rec.portal_id,
            portal_origin=rec.portal_origin,
            approved_destination_url=rec.approved_destination_url,
            current_url=rec.current_url,
            policy_version=rec.policy_version,
            authorization_grant_refs=list(rec.authorization_grant_refs_json or []),
            browser_session_id=rec.browser_session_id,
            tab_id=rec.tab_id,
            active_plan_id=rec.active_plan_id,
            active_plan_version=rec.active_plan_version,
            current_step_key=rec.current_step_key,
            execution_mode=rec.execution_mode,
            state=CompletionSessionState(rec.state),
            auth_state=PortalAuthState(rec.auth_state),
            is_fixture_mode=rec.is_fixture_mode,
            last_verified_observation_id=rec.last_verified_observation_id,
            last_checkpoint_id=rec.last_checkpoint_id,
            fields_filled_count=rec.fields_filled_count,
            fields_verified_count=rec.fields_verified_count,
            attachments_verified_count=rec.attachments_verified_count,
            pending_reviews_count=rec.pending_reviews_count,
            validation_errors_count=rec.validation_errors_count,
            submission_boundary_locked=True,
            submitted_in_stage33=False,
            submission_confirmed=False,
            ready_for_stage34_handoff=rec.ready_for_stage34_handoff,
            error_message=rec.error_message,
            created_at=rec.created_at,
            updated_at=rec.updated_at,
        )

    @staticmethod
    def to_review_schema(r: ApplicationCompletionReviewRequestModel) -> ReviewQueueItemSchema:
        return ReviewQueueItemSchema(
            id=r.id,
            session_id=r.session_id,
            intent_id=r.intent_id,
            field_action_id=r.field_action_id,
            field_id=r.field_id,
            review_type=r.review_type,
            title=r.title,
            details=r.details,
            priority=r.priority,
            status=r.status,
            requested_value_preview=r.requested_value_preview,
            reviewer_actor=r.reviewer_actor,
            resolution_notes=r.resolution_notes,
            resolved_at=r.resolved_at,
            created_at=r.created_at,
        )

    @staticmethod
    def to_field_action_schema(a: ApplicationCompletionFieldActionModel) -> CompletionFieldActionSchema:
        return CompletionFieldActionSchema(
            id=a.id,
            session_id=a.session_id,
            plan_step_id=a.plan_step_id,
            form_step_key=a.form_step_key,
            field_id=a.field_id,
            field_key=a.field_key,
            field_label=a.field_label,
            control_type=a.control_type,
            semantic_category=a.semantic_category,
            capability_id=a.capability_id,
            value_source_system=a.value_source_system,
            value_source_ref=a.value_source_ref,
            data_classification=a.data_classification,
            redacted_value_preview=a.redacted_value_preview,
            selected_locator=a.selected_locator,
            execution_method=ExecutionMethod(a.execution_method),
            side_effect_type=CompletionSideEffectType(a.side_effect_type),
            authorization_grant_ref=a.authorization_grant_ref,
            status=FieldActionStatus(a.status),
            verification_state=VerificationOutcomeState(a.verification_state),
            error_message=a.error_message,
            requires_review=a.requires_review,
            review_reason=a.review_reason,
            attempts=[
                CompletionFieldAttemptSchema(
                    id=att.id,
                    attempt_number=att.attempt_number,
                    execution_method=ExecutionMethod(att.execution_method),
                    locator_used=att.locator_used,
                    outcome=att.outcome,
                    duration_ms=att.duration_ms,
                    error_detail=att.error_detail,
                    started_at=att.started_at,
                    completed_at=att.completed_at,
                )
                for att in (a.attempts or [])
            ],
            verifications=[
                CompletionFieldVerificationSchema(
                    id=v.id,
                    verification_method=v.verification_method,
                    verification_state=VerificationOutcomeState(v.verification_state),
                    expected_fingerprint=v.expected_fingerprint,
                    observed_redacted_preview=v.observed_redacted_preview,
                    still_attached=v.still_attached,
                    visible_errors=v.visible_errors_json or [],
                    screenshot_ref=v.screenshot_ref,
                    explanation=v.explanation,
                    verified_at=v.verified_at,
                )
                for v in (a.verifications or [])
            ],
            created_at=a.created_at,
            updated_at=a.updated_at,
        )

    @staticmethod
    def to_attachment_schema(att: ApplicationCompletionDocumentAttachmentModel) -> DocumentAttachmentRecordSchema:
        return DocumentAttachmentRecordSchema(
            id=att.id,
            session_id=att.session_id,
            intent_id=att.intent_id,
            applicant_profile_id=att.applicant_profile_id,
            field_id=att.field_id,
            document_type=att.document_type,
            artifact_id=att.artifact_id,
            artifact_version=att.artifact_version,
            filename=att.filename,
            file_format=att.file_format,
            mime_type=att.mime_type,
            file_size_bytes=att.file_size_bytes,
            expected_sha256=att.expected_sha256,
            actual_sha256=att.actual_sha256,
            upload_status=UploadOutcomeState(att.upload_status),
            authorization_grant_ref=att.authorization_grant_ref,
            error_message=att.error_message,
            verifications=[
                CompletionAttachmentVerificationSchema(
                    id=v.id,
                    upload_state=UploadOutcomeState(v.upload_state),
                    observed_filename=v.observed_filename,
                    portal_confirmation_text=v.portal_confirmation_text,
                    portal_token_or_ref=v.portal_token_or_ref,
                    visible_errors=v.visible_errors_json or [],
                    screenshot_ref=v.screenshot_ref,
                    verified_at=v.verified_at,
                )
                for v in (att.verifications or [])
            ],
            created_at=att.created_at,
            updated_at=att.updated_at,
        )

    async def list_attachments(
        self, session: AsyncSession, session_id: str
    ) -> list[DocumentAttachmentRecordSchema]:
        rows = (
            await session.execute(
                select(ApplicationCompletionDocumentAttachmentModel)
                .options(selectinload(ApplicationCompletionDocumentAttachmentModel.verifications))
                .where(ApplicationCompletionDocumentAttachmentModel.session_id == session_id)
                .order_by(ApplicationCompletionDocumentAttachmentModel.created_at.asc())
            )
        ).scalars().all()
        return [self.to_attachment_schema(att) for att in rows]

    async def list_checkpoints(
        self, session: AsyncSession, session_id: str
    ) -> list[CompletionCheckpointSchema]:
        rows = (
            await session.execute(
                select(ApplicationCompletionCheckpointModel)
                .where(ApplicationCompletionCheckpointModel.session_id == session_id)
                .order_by(ApplicationCompletionCheckpointModel.sequence_index.asc())
            )
        ).scalars().all()
        return [
            CompletionCheckpointSchema(
                id=c.id,
                session_id=c.session_id,
                milestone_name=c.milestone_name,
                sequence_index=c.sequence_index,
                plan_version=c.plan_version,
                current_step_key=c.current_step_key,
                form_schema_version=c.form_schema_version,
                completed_action_ids=c.completed_action_ids_json or [],
                field_verifications=c.field_verifications_json or {},
                attachment_states=c.attachment_states_json or {},
                outstanding_reviews=c.outstanding_reviews_json or [],
                side_effect_refs=c.side_effect_refs_json or [],
                state_hash=c.state_hash,
                created_at=c.created_at,
            )
            for c in rows
        ]


application_completion_service = ApplicationCompletionService()
