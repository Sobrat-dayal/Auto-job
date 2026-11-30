"""Master Stage 32 Application Form Intelligence Service Orchestrator."""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from typing import Any, Optional
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import (
    ApplicationFormAuditEventModel,
    ApplicationFormConditionModel,
    ApplicationFormDependencyEdgeModel,
    ApplicationFormErrorModel,
    ApplicationFormFieldLabelModel,
    ApplicationFormFieldMappingModel,
    ApplicationFormFieldModel,
    ApplicationFormFieldOptionModel,
    ApplicationFormInspectionModel,
    ApplicationFormInspectionTaskModel,
    ApplicationFormIntelligenceSettingsModel,
    ApplicationFormLocatorModel,
    ApplicationFormMappingCandidateModel,
    ApplicationFormMappingConflictModel,
    ApplicationFormMappingVersionModel,
    ApplicationFormMissingInformationModel,
    ApplicationFormQuestionClassificationModel,
    ApplicationFormReadinessReportModel,
    ApplicationFormReviewRequestModel,
    ApplicationFormSensitiveQuestionModel,
    ApplicationFormSessionModel,
    ApplicationFormSnapshotModel,
    ApplicationFormStepModel,
    ApplicationFormStepRelationshipModel,
    ApplicationFormStructuralEvidenceModel,
    ApplicationFormValidationRuleModel,
    ApplicationFormVersionModel,
    ApplicationFormVisualEvidenceModel,
)
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    CoordinateSystemMetadata,
    FieldLabelSchema,
    FieldMappingCandidateSchema,
    FieldMappingSchema,
    FieldOptionSchema,
    FieldRequiredness,
    FormConditionSchema,
    FormCoverageState,
    FormFieldSchema,
    FormInspectionSummarySchema,
    FormInspectRequest,
    FormIntelligenceSettingsConfig,
    FormOverviewStats,
    FormReadinessReportSchema,
    FormSnapshotSchema,
    FormStepEdgeSchema,
    FormStepSchema,
    HybridConfidenceCategory,
    InspectionMode,
    InspectionStatus,
    LocatorCandidateSchema,
    LocatorStrategy,
    LocatorValidationState,
    MappingConfidence,
    MappingConflictSchema,
    MappingReviewRequest,
    MappingType,
    MissingInformationSchema,
    PortalAdapterDescriptor,
    PortalAuthState,
    PredicateOperator,
    ReviewQueueItemSchema,
    SemanticCategory,
    SensitiveQuestionCategory,
    SensitiveQuestionSchema,
    SideEffectRisk,
    Stage33HandoffContract,
    Stage33ReadinessState,
    StructuralEvidenceSchema,
    ValidationRuleSchema,
    VisualEvidenceSchema,
)
from app.recruitment.applications.form_intelligence.dynamic.conditions import (
    conditional_logic_analyzer,
)
from app.recruitment.applications.form_intelligence.dynamic.multistep import multistep_form_modeler
from app.recruitment.applications.form_intelligence.dynamic.mutations import (
    bounded_mutation_observer,
)
from app.recruitment.applications.form_intelligence.dynamic.versioning import form_versioning_engine
from app.recruitment.applications.form_intelligence.errors import (
    EmergencyStopBlockedError,
    FormFieldNotFoundError,
    FormSnapshotNotFoundError,
    InspectionNotFoundError,
    OriginSecurityBlockedError,
)
from app.recruitment.applications.form_intelligence.fields.classification import (
    field_classifier_engine,
)
from app.recruitment.applications.form_intelligence.fields.locators import field_locator_engine
from app.recruitment.applications.form_intelligence.mapping.ai_classifier import ai_form_validator
from app.recruitment.applications.form_intelligence.mapping.applicant_fields import (
    applicant_data_mapping_engine,
)
from app.recruitment.applications.form_intelligence.observation.accessibility_inspector import (
    accessibility_inspector,
)
from app.recruitment.applications.form_intelligence.observation.dom_inspector import (
    structural_dom_inspector,
)
from app.recruitment.applications.form_intelligence.observation.hybrid_reconciler import (
    hybrid_observation_reconciler,
)
from app.recruitment.applications.form_intelligence.observation.visual_inspector import (
    visual_form_inspector,
)
from app.recruitment.applications.form_intelligence.portals.authorization import (
    form_inspection_authorizer,
)
from app.recruitment.applications.form_intelligence.portals.registry import portal_registry
from app.recruitment.applications.form_intelligence.questions.semantics import (
    question_semantics_analyzer,
)
from app.recruitment.applications.form_intelligence.questions.sensitive import (
    sensitive_question_classifier,
)
from app.recruitment.applications.form_intelligence.readiness.evaluator import (
    form_readiness_evaluator,
)
from app.recruitment.applications.form_intelligence.recovery.checkpoints import (
    form_recovery_manager,
)
from app.recruitment.applications.form_intelligence.security.prompt_injection import (
    prompt_injection_defense,
)
from app.recruitment.applications.form_intelligence.security.side_effects import side_effect_guard
from app.recruitment.applications.form_intelligence.sessions.manager import (
    form_browser_session_manager,
)
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.policy.service import recruitment_policy_service
from app.schemas.events import EventEnvelope
from app.security.authorization.emergency import get_emergency_stop_controller

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.service")


class ApplicationFormIntelligenceService:
    """Orchestrates authorized form inspection, hybrid DOM/AX/Visual reconciliation,
    dynamic conditional & multi-step analysis, applicant mapping, and Stage 33 handoffs.
    """

    async def _emit_event(
        self,
        session: AsyncSession,
        inspection_id: str,
        intent_id: str,
        event_type: str,
        message: str,
        details: Optional[dict[str, Any]] = None,
        severity: str = "info",
        actor: str = "system",
    ) -> None:
        session.add(
            ApplicationFormAuditEventModel(
                inspection_id=inspection_id,
                intent_id=intent_id,
                event_type=event_type,
                actor=actor,
                severity=severity,
                message=message,
                details_json=details or {},
            )
        )
        try:
            from app.services.service_container import get_container

            container = get_container()
            if container and container.event_bus and container.event_bus._is_running:
                await container.event_bus.publish(
                    EventEnvelope(
                        event_type=event_type,
                        source="autonom.recruitment.form_intelligence",
                        payload={
                            "inspection_id": inspection_id,
                            "intent_id": intent_id,
                            "message": message,
                            **(details or {}),
                        },
                    )
                )
        except Exception:
            pass

    def _check_emergency_stop(self) -> None:
        if (
            get_emergency_stop_controller().is_emergency_stop_active
            or recruitment_policy_service.is_emergency_stop_active()
        ):
            raise EmergencyStopBlockedError("Stage 14 Emergency Stop is ACTIVE. Operation aborted.")

    # -------------------------------------------------------------------------
    # Overview & Portals & Settings
    # -------------------------------------------------------------------------

    async def get_overview_stats(self, session: AsyncSession) -> FormOverviewStats:
        total_insp = (await session.execute(select(func.count(ApplicationFormInspectionModel.id)))).scalar() or 0
        active_insp = (
            await session.execute(
                select(func.count(ApplicationFormInspectionModel.id)).where(
                    ApplicationFormInspectionModel.status.in_([
                        InspectionStatus.CREATED.value,
                        InspectionStatus.LAUNCHING_BROWSER.value,
                        InspectionStatus.LOADING_PORTAL.value,
                        InspectionStatus.INSPECTING_DOM.value,
                        InspectionStatus.MAPPING_FIELDS.value,
                    ])
                )
            )
        ).scalar() or 0
        completed_insp = (
            await session.execute(
                select(func.count(ApplicationFormInspectionModel.id)).where(
                    ApplicationFormInspectionModel.status == InspectionStatus.COMPLETED.value
                )
            )
        ).scalar() or 0
        partial_insp = (
            await session.execute(
                select(func.count(ApplicationFormInspectionModel.id)).where(
                    ApplicationFormInspectionModel.status == InspectionStatus.PARTIALLY_INSPECTED.value
                )
            )
        ).scalar() or 0
        total_fields = (await session.execute(select(func.count(ApplicationFormFieldModel.id)))).scalar() or 0
        req_fields = (
            await session.execute(
                select(func.count(ApplicationFormFieldModel.id)).where(
                    ApplicationFormFieldModel.requiredness.in_([
                        FieldRequiredness.EXPLICITLY_REQUIRED.value,
                        FieldRequiredness.CONDITIONALLY_REQUIRED.value,
                        FieldRequiredness.REQUIRED_BY_OBSERVED_VALIDATION.value,
                    ])
                )
            )
        ).scalar() or 0
        unmapped_fields = (
            await session.execute(
                select(func.count(ApplicationFormFieldMappingModel.id)).where(
                    ApplicationFormFieldMappingModel.mapping_confidence.in_([
                        MappingConfidence.MISSING.value,
                        MappingConfidence.AMBIGUOUS.value,
                        MappingConfidence.CONFLICTED.value,
                    ])
                )
            )
        ).scalar() or 0
        sens_count = (await session.execute(select(func.count(ApplicationFormSensitiveQuestionModel.id)))).scalar() or 0
        pending_rev = (
            await session.execute(
                select(func.count(ApplicationFormReviewRequestModel.id)).where(
                    ApplicationFormReviewRequestModel.status == "pending"
                )
            )
        ).scalar() or 0
        stale_count = (
            await session.execute(
                select(func.count(ApplicationFormSnapshotModel.id)).where(ApplicationFormSnapshotModel.is_stale.is_(True))
            )
        ).scalar() or 0
        access_failures = (
            await session.execute(
                select(func.count(ApplicationFormInspectionModel.id)).where(
                    ApplicationFormInspectionModel.status.in_([
                        InspectionStatus.ACCESS_RESTRICTED.value,
                        InspectionStatus.AUTHENTICATION_REQUIRED.value,
                        InspectionStatus.FAILED.value,
                    ])
                )
            )
        ).scalar() or 0

        return FormOverviewStats(
            status="operational",
            active_inspections=active_insp,
            total_inspections=total_insp,
            forms_inspected=completed_insp,
            forms_partially_inspected=partial_insp,
            total_fields_recognized=total_fields,
            required_fields_count=req_fields,
            unmapped_fields_count=unmapped_fields,
            sensitive_questions_count=sens_count,
            pending_review_requests=pending_rev,
            stale_schemas_count=stale_count,
            portal_access_failures=access_failures,
            forms_filled_count=0,
            documents_uploaded_count=0,
            submissions_executed_count=0,
        )

    async def list_portals(self, session: AsyncSession) -> list[PortalAdapterDescriptor]:
        return await portal_registry.list_portals(session)

    async def get_portal(self, session: AsyncSession, portal_id: str) -> Optional[PortalAdapterDescriptor]:
        return await portal_registry.get_portal(session, portal_id)

    async def get_settings(self, session: AsyncSession) -> FormIntelligenceSettingsConfig:
        stmt = select(ApplicationFormIntelligenceSettingsModel).where(
            ApplicationFormIntelligenceSettingsModel.id == "default"
        )
        res = await session.execute(stmt)
        rec = res.scalar_one_or_none()
        if not rec:
            rec = ApplicationFormIntelligenceSettingsModel(id="default")
            session.add(rec)
            await session.flush()
        return FormIntelligenceSettingsConfig(
            default_inspection_mode=InspectionMode(rec.default_inspection_mode),
            enable_visual_fallback=rec.enable_visual_fallback,
            enable_ai_field_classification=rec.enable_ai_field_classification,
            screenshot_retention_hours=rec.screenshot_retention_hours,
            redact_sensitive_screenshots=rec.redact_sensitive_screenshots,
            passive_portal_mode_enforced=rec.passive_portal_mode_enforced,
            max_steps_per_fixture_exploration=rec.max_steps_per_fixture_exploration,
        )

    async def update_settings(
        self, session: AsyncSession, cfg: FormIntelligenceSettingsConfig
    ) -> FormIntelligenceSettingsConfig:
        stmt = select(ApplicationFormIntelligenceSettingsModel).where(
            ApplicationFormIntelligenceSettingsModel.id == "default"
        )
        res = await session.execute(stmt)
        rec = res.scalar_one_or_none()
        if not rec:
            rec = ApplicationFormIntelligenceSettingsModel(id="default")
            session.add(rec)
        rec.default_inspection_mode = cfg.default_inspection_mode.value
        rec.enable_visual_fallback = cfg.enable_visual_fallback
        rec.enable_ai_field_classification = cfg.enable_ai_field_classification
        rec.screenshot_retention_hours = cfg.screenshot_retention_hours
        rec.redact_sensitive_screenshots = cfg.redact_sensitive_screenshots
        # Stage 32 strictly forces passive mode on real employer portals
        rec.passive_portal_mode_enforced = True
        rec.max_steps_per_fixture_exploration = cfg.max_steps_per_fixture_exploration
        await session.flush()
        return await self.get_settings(session)

    # -------------------------------------------------------------------------
    # Core Inspection Pipeline
    # -------------------------------------------------------------------------

    async def inspect_application_form(
        self,
        session: AsyncSession,
        intent_id: str,
        actor_id: str,
        req: FormInspectRequest,
        override_applicant_profile: Optional[dict[str, Any]] = None,
    ) -> FormInspectionSummarySchema:
        """Executes the complete Stage 32 hybrid inspection, schema compilation, and mapping pipeline."""
        # 1. Authorize actor, intent, Stage 14 & Stage 25 policies, Emergency Stop
        # Resolve destination URL from intent dossier or job if omitted
        from app.recruitment.applications.preparation.intake.job_resolver import canonical_job_resolver
        from app.recruitment.applications.preparation.intents.registry import intent_registry

        self._check_emergency_stop()
        intent_obj = await intent_registry.get_by_id(session, intent_id)
        if not intent_obj:
            raise InspectionNotFoundError(f"Application intent '{intent_id}' not found.")

        job_data = await canonical_job_resolver.resolve_job(session, intent_obj.canonical_job_id)
        dossier = (
            await dossier_builder.get_by_id(session, intent_obj.active_dossier_id)
            if intent_obj.active_dossier_id
            else None
        )
        approved_dest_url = (dossier.destination_url if dossier else None) or job_data.get("destination_url")
        target_url = req.target_url or approved_dest_url or "https://example.com/apply"

        auth_info = await form_inspection_authorizer.authorize_inspection(
            session=session,
            intent_id=intent_id,
            actor_id=actor_id,
            target_url=target_url,
            inspection_mode=req.inspection_mode,
            grant_id=req.grant_id,
        )

        # 2. Identify Portal
        portal = await portal_registry.identify_portal_for_url(
            session, target_url, page_html_hint=req.html_fixture_content
        )

        parsed_target = urlparse(target_url)
        origin = f"{parsed_target.scheme}://{parsed_target.netloc}" if parsed_target.scheme and parsed_target.netloc else target_url

        # 3. Create Form Session, Inspection Run & Task
        form_session = ApplicationFormSessionModel(
            intent_id=intent_obj.id,
            owner_id=intent_obj.owner_id,
            applicant_profile_id=intent_obj.applicant_profile_id,
            portal_id=portal.id,
            origin=origin,
            current_url=target_url,
            inspection_mode=req.inspection_mode.value,
            authorization_grant_ref=auth_info.get("grant_ref"),
            status=InspectionStatus.VALIDATING_AUTHORIZATION.value,
        )
        session.add(form_session)
        await session.flush()

        inspection = ApplicationFormInspectionModel(
            intent_id=intent_obj.id,
            dossier_id=dossier.id if dossier else None,
            form_session_id=form_session.id,
            owner_id=intent_obj.owner_id,
            applicant_profile_id=intent_obj.applicant_profile_id,
            portal_id=portal.id,
            target_url=target_url,
            inspection_mode=req.inspection_mode.value,
            status=InspectionStatus.VALIDATING_AUTHORIZATION.value,
            started_at=datetime.now(UTC),
            submission_confirmed=False,
            completion_executed=False,
        )
        session.add(inspection)
        await session.flush()

        task = ApplicationFormInspectionTaskModel(
            inspection_id=inspection.id,
            status="running",
            current_milestone="portal_validated",
            started_at=datetime.now(UTC),
        )
        session.add(task)
        await session.flush()

        await self._emit_event(
            session,
            inspection.id,
            intent_obj.id,
            "application.form.inspection_started",
            f"Started Stage 32 form inspection on '{target_url}' using mode '{req.inspection_mode.value}'.",
            details={"portal_id": portal.id, "mode": req.inspection_mode.value},
            actor=actor_id,
        )

        chk_seq = 1
        await form_recovery_manager.save_checkpoint(
            session, inspection.id, "portal_validated", chk_seq, {"portal_id": portal.id, "origin": origin}
        )
        chk_seq += 1

        created_browser_session = False
        browser_session_id: Optional[str] = None
        keep_session = bool(req.existing_browser_session_id)

        try:
            self._check_emergency_stop()
            inspection.status = InspectionStatus.LAUNCHING_BROWSER.value
            form_session.status = InspectionStatus.LAUNCHING_BROWSER.value
            await session.flush()

            browser_session_id, page, auth_state, _ = await form_browser_session_manager.open_and_navigate(
                db_session=session,
                form_session=form_session,
                target_url=target_url,
                approved_intent_url=approved_dest_url,
                inspection_mode=req.inspection_mode,
                existing_browser_session_id=req.existing_browser_session_id,
                html_fixture_content=req.html_fixture_content,
                viewport_width=req.viewport_width,
                viewport_height=req.viewport_height,
            )
            if not req.existing_browser_session_id:
                created_browser_session = True

            await self._emit_event(
                session,
                inspection.id,
                intent_obj.id,
                "application.form.portal_loaded",
                f"Portal loaded with authentication state '{auth_state.value}'.",
                details={"auth_state": auth_state.value, "url": form_session.current_url},
            )
            await form_recovery_manager.save_checkpoint(
                session,
                inspection.id,
                "browser_loaded",
                chk_seq,
                {"browser_session_id": browser_session_id, "auth_state": auth_state.value},
            )
            chk_seq += 1

            # Check if Portal Blocks Inspection (Auth/MFA/CAPTCHA/Access Denied)
            if auth_state != PortalAuthState.PUBLICLY_ACCESSIBLE and auth_state != PortalAuthState.AUTHENTICATED:
                is_auth_wall = auth_state in (
                    PortalAuthState.AUTHENTICATION_REQUIRED,
                    PortalAuthState.MFA_REQUIRED,
                )
                inspection.status = (
                    InspectionStatus.AUTHENTICATION_REQUIRED.value
                    if is_auth_wall
                    else InspectionStatus.ACCESS_RESTRICTED.value
                )
                inspection.coverage_state = FormCoverageState.AUTHENTICATION_REQUIRED.value
                inspection.readiness_state = Stage33ReadinessState.PORTAL_ACCESS_BLOCKED.value
                inspection.error_message = (
                    f"Inspection paused honestly due to portal access gate '{auth_state.value}'. "
                    "AUTONOM never bypasses authentication, MFA, or CAPTCHAs."
                )
                form_session.status = inspection.status
                task.status = "blocked"
                await self._emit_event(
                    session,
                    inspection.id,
                    intent_obj.id,
                    "application.form.authentication_required",
                    inspection.error_message,
                    severity="warning",
                )
                await session.flush()
                return self.to_inspection_summary(inspection, auth_state=auth_state)

            # 4. DOM Inspection
            self._check_emergency_stop()
            inspection.status = InspectionStatus.INSPECTING_DOM.value
            await bounded_mutation_observer.attach(page)
            dom_result = await structural_dom_inspector.inspect_page(page)
            await self._emit_event(
                session,
                inspection.id,
                intent_obj.id,
                "application.form.structure_observed",
                f"DOM inspection discovered {len(dom_result.get('controls', []))} raw controls.",
                details={"controls_count": len(dom_result.get("controls", []))},
            )
            await form_recovery_manager.save_checkpoint(
                session, inspection.id, "dom_inspected", chk_seq, {"raw_controls": len(dom_result.get("controls", []))}
            )
            chk_seq += 1

            # 5. Accessibility Inspection
            inspection.status = InspectionStatus.INSPECTING_ACCESSIBILITY.value
            ax_nodes = await accessibility_inspector.inspect_page_accessibility(page)
            await form_recovery_manager.save_checkpoint(
                session, inspection.id, "accessibility_inspected", chk_seq, {"ax_nodes": len(ax_nodes)}
            )
            chk_seq += 1

            # 6. Visual Observation (when requested & mode permits)
            visual_obs: Optional[dict[str, Any]] = None
            if req.capture_screenshots and req.inspection_mode != InspectionMode.STRUCTURAL:
                inspection.status = InspectionStatus.INSPECTING_VISUAL_LAYOUT.value
                visual_obs = await visual_form_inspector.capture_viewport_observation(
                    page=page,
                    session_id=browser_session_id,
                    tab_id=form_session.tab_id or "tab_0",
                    viewport_meta=dom_result.get("viewport", {}),
                    frequency=req.screenshot_frequency,
                )
                await self._emit_event(
                    session,
                    inspection.id,
                    intent_obj.id,
                    "application.form.visual_observed",
                    "Captured bounded visual layout observation and coordinate metadata.",
                    details={"screenshot_path": visual_obs.get("screenshot_path")},
                )
                await form_recovery_manager.save_checkpoint(
                    session,
                    inspection.id,
                    "visual_observed",
                    chk_seq,
                    {"screenshot_path": visual_obs.get("screenshot_path")},
                )
                chk_seq += 1

            # 7. Hybrid Reconciliation
            inspection.status = InspectionStatus.RECONCILING_OBSERVATIONS.value
            reconciled_controls = hybrid_observation_reconciler.reconcile_controls(
                dom_result=dom_result,
                ax_nodes=ax_nodes,
                visual_obs=visual_obs,
            )

            # 8. Optional Controlled Fixture Multi-Step Exploration (STRICTLY IN FIXTURE_TEST MODE)
            extra_observed_steps: Optional[list[dict[str, Any]]] = None
            if (
                req.inspection_mode == InspectionMode.FIXTURE_TEST
                and req.explore_multistep_fixtures
            ):
                extra_observed_steps, extra_controls = await self._explore_fixture_multistep(
                    page, dom_result, ax_nodes, visual_obs
                )
                if extra_controls:
                    existing_keys = {
                        c["dom_control"].get("id_attr") or c["dom_control"].get("name_attr")
                        for c in reconciled_controls
                        if c["dom_control"].get("id_attr") or c["dom_control"].get("name_attr")
                    }
                    for ec in extra_controls:
                        ek = ec["dom_control"].get("id_attr") or ec["dom_control"].get("name_attr")
                        if not ek or ek not in existing_keys:
                            reconciled_controls.append(ec)
                            if ek:
                                existing_keys.add(ek)

            # Determine next version number for this intent
            prev_ver_res = await session.execute(
                select(func.max(ApplicationFormSnapshotModel.version_number)).where(
                    ApplicationFormSnapshotModel.intent_id == intent_obj.id
                )
            )
            next_version = (prev_ver_res.scalar() or 0) + 1

            # Preliminary classification pass to feed fingerprint & steps
            classified_preview: list[dict[str, Any]] = []
            limitations: list[str] = []
            for inf in dom_result.get("iframe_inventory", []):
                if not inf.get("accessible", True):
                    limitations.append(inf.get("limitation", "Inaccessible cross-origin iframe."))
            for sh in dom_result.get("shadow_inventory", []):
                if not sh.get("accessible", True):
                    limitations.append(f"Closed Shadow DOM (opaque custom widget) on <{sh.get('host_tag')}>.")

            for idx, item in enumerate(reconciled_controls):
                ctrl = item["dom_control"]
                ax_ev = item.get("ax_evidence")
                vis_ev = item.get("visual_evidence")
                c_type = field_classifier_engine.detect_control_type(ctrl)
                primary_lbl, label_list = field_classifier_engine.resolve_labels(ctrl, ax_ev, vis_ev)

                # Prompt injection quarantine check on visible portal text
                if primary_lbl:
                    inj = prompt_injection_defense.scan_text(primary_lbl)
                    if inj.detected:
                        await self._emit_event(
                            session,
                            inspection.id,
                            intent_obj.id,
                            "prompt_injection_detected",
                            f"Untrusted portal text contained injection directive: {inj.matched_patterns}",
                            severity="critical",
                            details={"raw_preview": primary_lbl[:120], "patterns": inj.matched_patterns},
                        )

                sem_cat = field_classifier_engine.classify_semantic_category(c_type, primary_lbl, ctrl)
                is_cond = bool(ctrl.get("conditional_attrs"))
                reqness = field_classifier_engine.classify_requiredness(ctrl, ax_ev, label_list, is_cond)
                rules = field_classifier_engine.extract_validation_rules(ctrl, c_type, reqness)
                risk = side_effect_guard.classify_control_risk(
                    tag=ctrl.get("tag", "input"),
                    control_type=c_type,
                    label_text=primary_lbl,
                    button_type=ctrl.get("type_attr"),
                    provider_id=portal.provider_id,
                    has_autosave_signal=bool(dom_result.get("autosave_signals")),
                    raw_attributes=ctrl.get("attributes"),
                )
                f_key = (
                    ctrl.get("id_attr")
                    or ctrl.get("name_attr")
                    or f"{c_type.value}_{idx}"
                )
                classified_preview.append({
                    "item": item,
                    "field_key": f_key,
                    "control_type": c_type,
                    "semantic_category": sem_cat,
                    "question_text": primary_lbl,
                    "labels": label_list,
                    "requiredness": reqness,
                    "validation_rules": rules,
                    "side_effect_risk": risk,
                    "options": ctrl.get("options") or [],
                    "is_conditional": is_cond,
                    "section_name": ctrl.get("section_name"),
                    "order_index": idx,
                    "step_key": ctrl.get("_step_key", "step_1"),
                })

            fingerprint = form_versioning_engine.compute_form_fingerprint(
                provider_id=portal.provider_id,
                page_url=form_session.current_url,
                step_key="step_1",
                classified_fields=classified_preview,
            )

            multistep_info = multistep_form_modeler.build_step_and_graph(
                dom_result=dom_result,
                classified_fields=classified_preview,
                provider_id=portal.provider_id,
                inspection_mode=req.inspection_mode,
                extra_observed_steps=extra_observed_steps,
            )

            submit_ctrls = [c for c in classified_preview if c["control_type"] == ControlType.SUBMISSION_CONTROL]
            snapshot = ApplicationFormSnapshotModel(
                inspection_id=inspection.id,
                form_session_id=form_session.id,
                portal_id=portal.id,
                intent_id=intent_obj.id,
                applicant_profile_id=intent_obj.applicant_profile_id,
                page_url=form_session.current_url,
                page_title=dom_result.get("page_title"),
                current_step_key="step_1",
                form_fingerprint=fingerprint,
                version_number=next_version,
                coverage_state=multistep_info["coverage_state"].value,
                locator_version=next_version,
                submission_boundary_detected=bool(submit_ctrls),
                submission_control_text=submit_ctrls[0]["question_text"] if submit_ctrls else None,
                autosave_detected=bool(dom_result.get("autosave_signals")),
                autosave_signals_json=dom_result.get("autosave_signals", []),
                iframe_inventory_json=dom_result.get("iframe_inventory", []),
                shadow_dom_inventory_json=dom_result.get("shadow_inventory", []),
                viewport_metadata_json=dom_result.get("viewport", {}),
                limitations_json=list(dict.fromkeys(limitations)),
                is_immutable=True,
                is_stale=False,
            )
            session.add(snapshot)
            await session.flush()

            # Persist Steps & Navigation Edges
            step_key_to_model: dict[str, ApplicationFormStepModel] = {}
            for s in multistep_info["steps"]:
                st_rec = ApplicationFormStepModel(
                    snapshot_id=snapshot.id,
                    step_key=s["step_key"],
                    step_name=s["step_name"],
                    step_order=s["step_order"],
                    is_current=s["is_current"],
                    is_observed=s["is_observed"],
                    is_review_step=s["is_review_step"],
                    is_submission_boundary=s["is_submission_boundary"],
                    exploration_restricted=s["exploration_restricted"],
                    navigation_controls_json=s.get("navigation_controls", []),
                    sections_json=s.get("sections", []),
                )
                session.add(st_rec)
                await session.flush()
                step_key_to_model[s["step_key"]] = st_rec

            for edge in multistep_info["edges"]:
                from_rec = step_key_to_model.get(edge["from_step_key"])
                to_rec = step_key_to_model.get(edge["to_step_key"])
                if from_rec:
                    session.add(
                        ApplicationFormStepRelationshipModel(
                            snapshot_id=snapshot.id,
                            from_step_id=from_rec.id,
                            to_step_id=to_rec.id if to_rec else None,
                            target_step_label=edge["target_step_label"],
                            edge_type=edge["edge_type"],
                            is_observed=edge["is_observed"],
                            is_inferred=edge["is_inferred"],
                            trigger_control_label=edge.get("trigger_control_label"),
                            side_effect_risk=edge["side_effect_risk"].value
                            if isinstance(edge["side_effect_risk"], SideEffectRisk)
                            else str(edge["side_effect_risk"]),
                        )
                    )

            # Persist Fields, Labels, Options, Validation, Locators, Visual/AX Evidence, Questions, Sensitivity
            field_models: list[ApplicationFormFieldModel] = []
            field_key_to_id: dict[str, str] = {}
            question_meta_by_id: dict[str, dict[str, Any]] = {}
            sensitivity_meta_by_id: dict[str, dict[str, Any]] = {}
            sensitive_records: list[ApplicationFormSensitiveQuestionModel] = []

            for c in classified_preview:
                item = c["item"]
                ctrl = item["dom_control"]
                ax_ev = item.get("ax_evidence")
                vis_ev = item.get("visual_evidence")
                c_type: ControlType = c["control_type"]
                sem_cat: SemanticCategory = c["semantic_category"]
                step_rec = step_key_to_model.get(c["step_key"]) or next(iter(step_key_to_model.values()), None)

                q_sem = question_semantics_analyzer.analyze_question(c["question_text"], c_type, sem_cat)
                sens = sensitive_question_classifier.inspect_sensitivity(c["question_text"], c_type, sem_cat)

                field_rec = ApplicationFormFieldModel(
                    snapshot_id=snapshot.id,
                    step_id=step_rec.id if step_rec else None,
                    field_key=c["field_key"],
                    section_name=c["section_name"],
                    field_group=ctrl.get("field_group"),
                    original_tag=ctrl.get("tag", "input"),
                    control_type=c_type.value,
                    semantic_category=sem_cat.value,
                    question_text=c["question_text"],
                    accessible_name=(ax_ev.get("accessible_name") if ax_ev else None),
                    requiredness=c["requiredness"].value,
                    hybrid_confidence=item["hybrid_confidence"].value,
                    is_visible=ctrl.get("visible", True),
                    is_enabled=ctrl.get("enabled", True),
                    is_conditional=c["is_conditional"],
                    is_sensitive=bool(sens["is_sensitive"]),
                    is_legal_attestation=bool(sens["is_legal_attestation"]),
                    is_voluntary_disclosure=bool(sens["is_voluntary_disclosure"]),
                    is_submission_control=c_type == ControlType.SUBMISSION_CONTROL,
                    side_effect_risk=c["side_effect_risk"].value,
                    is_in_shadow_dom=bool(ctrl.get("is_in_shadow_dom", False)),
                    shadow_host_accessible=bool(ctrl.get("shadow_host_accessible", True)),
                    iframe_origin=ctrl.get("iframe_origin"),
                    iframe_accessible=bool(ctrl.get("iframe_accessible", True)),
                    dom_attributes_json=ctrl.get("attributes", {}),
                    limitations_json=ctrl.get("limitations", []),
                    order_index=c["order_index"],
                    version=1,
                )
                session.add(field_rec)
                await session.flush()

                field_models.append(field_rec)
                field_key_to_id[c["field_key"]] = field_rec.id
                question_meta_by_id[field_rec.id] = q_sem
                sensitivity_meta_by_id[field_rec.id] = sens

                # Labels
                for lbl in c["labels"]:
                    session.add(
                        ApplicationFormFieldLabelModel(
                            field_id=field_rec.id,
                            resolution_source=lbl["resolution_source"],
                            label_text=lbl["label_text"],
                            helper_text=lbl.get("helper_text"),
                            qualifier_tokens_json=q_sem.get("qualifiers", []),
                            is_primary=lbl["is_primary"],
                        )
                    )

                # Options
                for opt in c["options"]:
                    session.add(
                        ApplicationFormFieldOptionModel(
                            field_id=field_rec.id,
                            option_label=opt.get("label", ""),
                            option_value=opt.get("value"),
                            option_group=opt.get("group"),
                            is_disabled=bool(opt.get("disabled", False)),
                            order_index=int(opt.get("order_index", 0)),
                        )
                    )

                # Validation rules
                for vr in c["validation_rules"]:
                    session.add(
                        ApplicationFormValidationRuleModel(
                            field_id=field_rec.id,
                            rule_type=vr["rule_type"],
                            rule_value=vr.get("rule_value"),
                            source_attribute=vr["source_attribute"],
                        )
                    )

                # Structural AX Evidence
                session.add(
                    ApplicationFormStructuralEvidenceModel(
                        field_id=field_rec.id,
                        dom_tag=ctrl.get("tag", "input"),
                        dom_id=ctrl.get("id_attr"),
                        dom_name=ctrl.get("name_attr"),
                        aria_role=(ax_ev.get("role") if ax_ev else ctrl.get("role")),
                        accessible_name=(ax_ev.get("accessible_name") if ax_ev else None),
                        accessible_description=(ax_ev.get("accessible_description") if ax_ev else None),
                        ax_required=(ax_ev.get("required") if ax_ev else None),
                        ax_disabled=(ax_ev.get("disabled") if ax_ev else None),
                        ax_checked=(ax_ev.get("checked") if ax_ev else None),
                        ax_expanded=(ax_ev.get("expanded") if ax_ev else None),
                        has_contradiction=bool(item.get("ax_has_contradiction", False)),
                        contradiction_notes=item.get("ax_contradiction_notes"),
                        raw_attributes_json=ctrl.get("attributes", {}),
                    )
                )

                # Visual Evidence
                if vis_ev:
                    cmeta: CoordinateSystemMetadata = vis_ev["coordinates_meta"]
                    session.add(
                        ApplicationFormVisualEvidenceModel(
                            field_id=field_rec.id,
                            snapshot_id=snapshot.id,
                            screenshot_path=vis_ev.get("screenshot_path"),
                            viewport_width=cmeta.viewport_width,
                            viewport_height=cmeta.viewport_height,
                            device_pixel_ratio=cmeta.device_pixel_ratio,
                            zoom_level=cmeta.zoom_level,
                            scroll_x=cmeta.scroll_x,
                            scroll_y=cmeta.scroll_y,
                            display_scale=cmeta.display_scale,
                            bounding_box_json=vis_ev.get("bounding_box", {}),
                            normalized_box_json=vis_ev.get("normalized_box", {}),
                            visible_text=vis_ev.get("visible_text"),
                            grounding_confidence=vis_ev["grounding_confidence"].value,
                            is_stale=False,
                        )
                    )

                # Locators
                raw_locs = field_locator_engine.generate_candidates(
                    ctrl=ctrl,
                    primary_label=c["question_text"],
                    visual_evidence=vis_ev,
                    observation_version=next_version,
                )
                val_locs = await field_locator_engine.validate_locators_against_page(
                    page,
                    raw_locs,
                    is_radio_group=(c_type == ControlType.RADIO_GROUP),
                )
                for loc_d in val_locs:
                    session.add(
                        ApplicationFormLocatorModel(
                            field_id=field_rec.id,
                            priority_rank=loc_d["priority_rank"],
                            locator_strategy=loc_d["locator_strategy"].value,
                            locator_value=loc_d["locator_value"],
                            frame_origin=loc_d.get("frame_origin"),
                            shadow_host_chain_json=loc_d.get("shadow_host_chain", []),
                            observation_version=loc_d["observation_version"],
                            validation_state=loc_d["validation_state"].value,
                            match_count=loc_d["match_count"],
                            is_primary=loc_d["is_primary"],
                            is_stale=loc_d["is_stale"],
                            stale_reason=loc_d.get("stale_reason"),
                        )
                    )

                # Question Classification
                ai_assisted = False
                if req.use_ai_classification and sem_cat == SemanticCategory.UNKNOWN and c["question_text"]:
                    ai_res = await ai_form_validator.classify_ambiguous_field(
                        field_id=field_rec.id,
                        raw_label=c["question_text"],
                        control_type=c_type.value,
                        tag=ctrl.get("tag", "input"),
                        use_ai=True,
                    )
                    if ai_res:
                        ai_assisted = True
                        field_rec.semantic_category = ai_res.proposed_semantic_category.value

                session.add(
                    ApplicationFormQuestionClassificationModel(
                        field_id=field_rec.id,
                        question_category=q_sem["question_category"].value,
                        unit=q_sem.get("unit"),
                        qualifiers_json=q_sem.get("qualifiers", []),
                        experience_context=q_sem.get("experience_context"),
                        is_boolean_question=q_sem["is_boolean_question"],
                        is_duration_question=q_sem["is_duration_question"],
                        reusable_match_eligible=q_sem["reusable_match_eligible"],
                        ai_assisted=ai_assisted,
                    )
                )

                # Sensitive Question Guard
                if sens["is_sensitive"]:
                    sq = ApplicationFormSensitiveQuestionModel(
                        snapshot_id=snapshot.id,
                        field_id=field_rec.id,
                        sensitivity_category=sens["sensitivity_category"].value,
                        is_voluntary_disclosure=bool(sens["is_voluntary_disclosure"]),
                        is_legal_attestation=bool(sens["is_legal_attestation"]),
                        auto_fill_blocked=True,
                        requires_explicit_approval=True,
                        legal_notice_text=sens.get("legal_notice_text"),
                        resolution_status="unresolved",
                    )
                    session.add(sq)
                    sensitive_records.append(sq)

            await session.flush()

            await form_recovery_manager.save_checkpoint(
                session,
                inspection.id,
                "schema_created",
                chk_seq,
                {"snapshot_id": snapshot.id, "fields_count": len(field_models)},
            )
            chk_seq += 1

            # 9. Conditional Dependency Graph & Controlled Fixture Exploration
            cond_list = conditional_logic_analyzer.parse_declarative_conditions(
                reconciled_controls, field_key_to_id
            )
            if (
                req.inspection_mode == InspectionMode.FIXTURE_TEST
                and req.explore_conditional_fixtures
            ):
                explored_conds, revealed_ctrls = await conditional_logic_analyzer.probe_fixture_conditional_branches(
                    page=page,
                    inspection_mode=req.inspection_mode,
                    explore_permitted=req.explore_conditional_fixtures,
                    controlling_candidates=reconciled_controls,
                    field_key_to_id=field_key_to_id,
                    dom_inspector=structural_dom_inspector,
                )
                for rc in revealed_ctrls:
                    rc_key = conditional_logic_analyzer._build_control_key(rc)
                    if rc_key not in field_key_to_id:
                        rc_type = field_classifier_engine.detect_control_type(rc)
                        rc_lbl, rc_lbls = field_classifier_engine.resolve_labels(rc)
                        rc_sem = field_classifier_engine.classify_semantic_category(rc_type, rc_lbl, rc)
                        rc_req = field_classifier_engine.classify_requiredness(rc, None, rc_lbls, True)
                        rc_rec = ApplicationFormFieldModel(
                            snapshot_id=snapshot.id,
                            step_id=next(iter(step_key_to_model.values())).id if step_key_to_model else None,
                            field_key=rc_key,
                            original_tag=rc.get("tag", "input"),
                            control_type=rc_type.value,
                            semantic_category=rc_sem.value,
                            question_text=rc_lbl,
                            requiredness=FieldRequiredness.CONDITIONALLY_REQUIRED.value
                            if rc.get("required_attr") or rc.get("aria_required")
                            else rc_req.value,
                            hybrid_confidence=HybridConfidenceCategory.STRUCTURALLY_VERIFIED.value,
                            is_conditional=True,
                            is_visible=False,  # Hidden unless predicate fires
                            side_effect_risk=SideEffectRisk.PURE_OBSERVATION.value,
                            dom_attributes_json=rc.get("attributes", {}),
                            order_index=len(field_models),
                        )
                        session.add(rc_rec)
                        await session.flush()
                        field_models.append(rc_rec)
                        field_key_to_id[rc_key] = rc_rec.id
                        question_meta_by_id[rc_rec.id] = question_semantics_analyzer.analyze_question(rc_lbl, rc_type, rc_sem)
                        sensitivity_meta_by_id[rc_rec.id] = sensitive_question_classifier.inspect_sensitivity(rc_lbl, rc_type, rc_sem)
                for ec in explored_conds:
                    dep_id = field_key_to_id.get(ec["dependent_key"])
                    if dep_id:
                        cond_list.append({
                            "source_field_id": ec["source_field_id"],
                            "target_field_id": dep_id,
                            "predicate_operator": ec["predicate_operator"],
                            "expected_value": ec["expected_value"],
                            "effect_type": ec["effect_type"],
                            "is_observed": ec["is_observed"],
                            "evidence_source": ec["evidence_source"],
                        })

            condition_models: list[ApplicationFormConditionModel] = []
            for cd in cond_list:
                cm = ApplicationFormConditionModel(
                    snapshot_id=snapshot.id,
                    source_field_id=cd["source_field_id"],
                    target_field_id=cd["target_field_id"],
                    predicate_operator=cd["predicate_operator"].value
                    if isinstance(cd["predicate_operator"], PredicateOperator)
                    else str(cd["predicate_operator"]),
                    expected_value_json=cd["expected_value"],
                    effect_type=cd["effect_type"],
                    is_observed=cd["is_observed"],
                    evidence_source=cd["evidence_source"],
                )
                session.add(cm)
                await session.flush()
                condition_models.append(cm)
                session.add(
                    ApplicationFormDependencyEdgeModel(
                        snapshot_id=snapshot.id,
                        condition_id=cm.id,
                        controlling_field_id=cm.source_field_id,
                        dependent_field_id=cm.target_field_id,
                        edge_label=f"{cm.predicate_operator}({cm.expected_value_json}) -> {cm.effect_type}",
                    )
                )

            # Mutation observer summary
            mutation_events = await bounded_mutation_observer.collect_and_detach(page)

            session.add(
                ApplicationFormVersionModel(
                    snapshot_id=snapshot.id,
                    intent_id=intent_obj.id,
                    version_number=next_version,
                    form_fingerprint=fingerprint,
                    diff_summary_json={"mutation_events_count": len(mutation_events), "fields": len(field_models)},
                    change_reason="Form inspection snapshot completed.",
                )
            )

            await form_recovery_manager.save_checkpoint(
                session,
                inspection.id,
                "conditions_analyzed",
                chk_seq,
                {"conditions_count": len(condition_models)},
            )
            chk_seq += 1

            # 10. Reload snapshot children and run Applicant Data Mapping
            inspection.status = InspectionStatus.MAPPING_FIELDS.value
            loaded_snap = await self._load_snapshot_model(session, snapshot.id)
            applicant_ctx = applicant_data_mapping_engine.load_applicant_context(
                intent_obj.applicant_profile_id,
                dossier=dossier,
                override_profile=override_applicant_profile,
            )

            map_res = applicant_data_mapping_engine.map_form_fields(
                snapshot_id=snapshot.id,
                intent_id=intent_obj.id,
                applicant_profile_id=intent_obj.applicant_profile_id,
                fields=loaded_snap.fields,
                question_meta_by_field_id=question_meta_by_id,
                sensitivity_meta_by_field_id=sensitivity_meta_by_id,
                applicant_ctx=applicant_ctx,
            )

            mapping_models: list[ApplicationFormFieldMappingModel] = []
            for mp in map_res["mappings"]:
                mm = ApplicationFormFieldMappingModel(
                    snapshot_id=snapshot.id,
                    field_id=mp["field_id"],
                    intent_id=intent_obj.id,
                    applicant_profile_id=intent_obj.applicant_profile_id,
                    mapping_type=mp["mapping_type"].value
                    if isinstance(mp["mapping_type"], MappingType)
                    else str(mp["mapping_type"]),
                    mapping_confidence=mp["mapping_confidence"].value
                    if isinstance(mp["mapping_confidence"], MappingConfidence)
                    else str(mp["mapping_confidence"]),
                    source_system=mp.get("source_system"),
                    source_record_id=mp.get("source_record_id"),
                    source_version=mp.get("source_version"),
                    approved_answer_id=mp.get("approved_answer_id"),
                    artifact_id=mp.get("artifact_id"),
                    selected_option_label=mp.get("selected_option_label"),
                    selected_option_value=mp.get("selected_option_value"),
                    redacted_preview=mp.get("redacted_preview"),
                    value_ref_json=mp.get("value_ref", {}),
                    explanation=mp["explanation"],
                    requires_human_review=mp["requires_human_review"],
                    requires_sensitive_approval=mp["requires_sensitive_approval"],
                    review_status=mp["review_status"],
                    never_filled_verified=True,
                )
                session.add(mm)
                await session.flush()
                mapping_models.append(mm)
                session.add(
                    ApplicationFormMappingCandidateModel(
                        mapping_id=mm.id,
                        candidate_source=mm.source_system or "none",
                        source_record_id=mm.source_record_id,
                        proposed_value_preview=mm.redacted_preview,
                        confidence_category=mm.mapping_confidence,
                        rationale=mm.explanation,
                        is_ai_suggested=False,
                        ai_validation_passed=True,
                        is_selected=True,
                    )
                )

            conflict_models: list[ApplicationFormMappingConflictModel] = []
            for cf in map_res["conflicts"]:
                cm = ApplicationFormMappingConflictModel(
                    snapshot_id=snapshot.id,
                    field_id=cf["field_id"],
                    conflict_type=cf["conflict_type"],
                    description=cf["description"],
                    conflicting_sources_json=cf["conflicting_sources"],
                    resolution_status="unresolved",
                )
                session.add(cm)
                conflict_models.append(cm)

            missing_models: list[ApplicationFormMissingInformationModel] = []
            for mi in map_res["missing_information"]:
                mim = ApplicationFormMissingInformationModel(
                    snapshot_id=snapshot.id,
                    field_id=mi["field_id"],
                    question_text=mi["question_text"],
                    requiredness=mi["requiredness"],
                    expected_value_type=mi["expected_value_type"],
                    target_applicant_section=mi["target_applicant_section"],
                    sensitivity_category=mi.get("sensitivity_category"),
                    review_priority=mi["review_priority"],
                    suggested_resolution=mi["suggested_resolution"],
                    workflow_link_path=mi["workflow_link_path"],
                )
                session.add(mim)
                missing_models.append(mim)

            review_models: list[ApplicationFormReviewRequestModel] = []
            for rv in map_res["review_requests"]:
                rm = ApplicationFormReviewRequestModel(
                    inspection_id=inspection.id,
                    snapshot_id=snapshot.id,
                    field_id=rv.get("field_id"),
                    review_reason=rv["review_reason"],
                    title=rv["title"],
                    details=rv["details"],
                    priority=rv["priority"],
                    status="pending",
                )
                session.add(rm)
                review_models.append(rm)

            await session.flush()

            await form_recovery_manager.save_checkpoint(
                session,
                inspection.id,
                "mappings_completed",
                chk_seq,
                {"mappings_count": len(mapping_models), "conflicts": len(conflict_models), "missing": len(missing_models)},
            )
            chk_seq += 1

            # 11. Evaluate Form Readiness & Emit Stage 33 Handoff Contract
            all_chks = await form_recovery_manager.get_checkpoints(session, inspection.id)
            eval_res = form_readiness_evaluator.evaluate(
                intent=intent_obj,
                portal_id=portal.id,
                form_session_id=form_session.id,
                approved_origin=origin,
                snapshot=loaded_snap,
                coverage_state=multistep_info["coverage_state"],
                observed_steps=multistep_info["steps"],
                fields=loaded_snap.fields,
                mappings=mapping_models,
                missing_info=missing_models,
                sensitive_questions=sensitive_records,
                conflicts=conflict_models,
                conditions=condition_models,
                checkpoint_refs=[c.id for c in all_chks],
                grant_ref=auth_info.get("grant_ref"),
            )

            readiness_rec = ApplicationFormReadinessReportModel(
                snapshot_id=snapshot.id,
                inspection_id=inspection.id,
                intent_id=intent_obj.id,
                readiness_state=eval_res["readiness_state"].value,
                coverage_state=eval_res["coverage_state"].value,
                observed_step_count=eval_res["observed_step_count"],
                unobserved_steps_exist=eval_res["unobserved_steps_exist"],
                total_observed_fields=eval_res["total_observed_fields"],
                required_observed_fields=eval_res["required_observed_fields"],
                mapped_fields_count=eval_res["mapped_fields_count"],
                missing_fields_count=eval_res["missing_fields_count"],
                sensitive_questions_count=eval_res["sensitive_questions_count"],
                conditional_branches_count=eval_res["conditional_branches_count"],
                unknown_controls_count=eval_res["unknown_controls_count"],
                locators_valid=eval_res["locators_valid"],
                outstanding_reviews_count=eval_res["outstanding_reviews_count"],
                blockers_json=eval_res["blockers"],
                stage33_handoff_contract_json=eval_res["stage33_handoff_contract"].model_dump(mode="json"),
                submission_confirmed=False,
                completion_executed=False,
            )
            session.add(readiness_rec)
            await form_recovery_manager.save_checkpoint(
                session,
                inspection.id,
                "readiness_evaluated",
                chk_seq,
                {"readiness_state": eval_res["readiness_state"].value},
            )

            # Finalize Inspection Status honestly based on coverage & reviews
            if eval_res["unobserved_steps_exist"]:
                final_status = InspectionStatus.PARTIALLY_INSPECTED
                event_name = "application.form.inspection_partial"
            elif eval_res["outstanding_reviews_count"] > 0:
                final_status = InspectionStatus.NEEDS_REVIEW
                event_name = "application.form.inspection_completed"
            else:
                final_status = InspectionStatus.COMPLETED
                event_name = "application.form.inspection_completed"

            inspection.active_snapshot_id = snapshot.id
            inspection.status = final_status.value
            inspection.coverage_state = eval_res["coverage_state"].value
            inspection.readiness_state = eval_res["readiness_state"].value
            inspection.total_fields_count = eval_res["total_observed_fields"]
            inspection.required_fields_count = eval_res["required_observed_fields"]
            inspection.mapped_fields_count = eval_res["mapped_fields_count"]
            inspection.missing_fields_count = eval_res["missing_fields_count"]
            inspection.sensitive_questions_count = eval_res["sensitive_questions_count"]
            inspection.conflicts_count = len(conflict_models)
            inspection.unknown_controls_count = eval_res["unknown_controls_count"]
            inspection.completed_at = datetime.now(UTC)

            form_session.status = final_status.value
            form_session.form_version = next_version
            task.status = "completed"
            task.current_milestone = "readiness_evaluated"
            task.completed_at = datetime.now(UTC)

            await self._emit_event(
                session,
                inspection.id,
                intent_obj.id,
                event_name,
                f"Form inspection finished with status '{final_status.value}' and readiness '{eval_res['readiness_state'].value}'. Zero fields filled; zero submissions sent.",
                details={"snapshot_id": snapshot.id, "readiness": eval_res["readiness_state"].value},
            )
            await session.flush()
            return self.to_inspection_summary(inspection, auth_state=auth_state)

        except Exception as exc:
            inspection.status = InspectionStatus.FAILED.value
            inspection.error_message = str(exc)
            form_session.status = InspectionStatus.FAILED.value
            form_session.error_message = str(exc)
            task.status = "failed"
            task.error_message = str(exc)
            session.add(
                ApplicationFormErrorModel(
                    inspection_id=inspection.id,
                    session_id=form_session.id,
                    error_code=type(exc).__name__,
                    category="security" if isinstance(exc, OriginSecurityBlockedError) else "runtime",
                    message=str(exc),
                )
            )
            await self._emit_event(
                session,
                inspection.id,
                intent_obj.id,
                "application.form.inspection_failed",
                f"Inspection stopped safely: {exc}",
                severity="error",
            )
            await session.flush()
            raise
        finally:
            if created_browser_session and browser_session_id and not keep_session:
                await form_browser_session_manager.safe_release_session(
                    session, browser_session_id, keep_session_open=False
                )

    async def _explore_fixture_multistep(
        self,
        page: Any,
        initial_dom: dict[str, Any],
        initial_ax: list[dict[str, Any]],
        initial_visual: Optional[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Advances through safe controlled HTML fixtures ONLY in InspectionMode.FIXTURE_TEST."""
        observed_steps: list[dict[str, Any]] = []
        collected_reconciled: list[dict[str, Any]] = []
        max_steps = 6

        for step_num in range(1, max_steps + 1):
            cur_dom = initial_dom if step_num == 1 else await structural_dom_inspector.inspect_page(page)
            cur_ax = initial_ax if step_num == 1 else await accessibility_inspector.inspect_page_accessibility(page)
            step_key = f"step_{step_num}"
            markers = cur_dom.get("step_markers") or []
            visible_marker = next((m for m in markers if m.get("visible")), None)
            step_name = (
                visible_marker.get("step_name")
                if visible_marker and visible_marker.get("step_name")
                else f"Step {step_num}"
            )

            step_rec = hybrid_observation_reconciler.reconcile_controls(cur_dom, cur_ax, initial_visual)
            has_submit = False
            next_btn_ctrl = None
            for item in step_rec:
                if not item["dom_control"].get("visible", True):
                    continue
                item["dom_control"]["_step_key"] = step_key
                collected_reconciled.append(item)
                ct = field_classifier_engine.detect_control_type(item["dom_control"])
                lbl, _ = field_classifier_engine.resolve_labels(item["dom_control"])
                if ct == ControlType.SUBMISSION_CONTROL:
                    has_submit = True
                elif ct == ControlType.NAVIGATION_BUTTON and re.search(r"\b(next|continue)\b", lbl, re.I):
                    next_btn_ctrl = item["dom_control"]

            observed_steps.append({
                "step_key": step_key,
                "step_name": step_name,
                "step_order": step_num,
                "is_current": step_num == 1,
                "is_observed": True,
                "is_review_step": "review" in step_name.lower(),
                "is_submission_boundary": has_submit,
                "exploration_restricted": False,
                "navigation_controls": [{"label": next_btn_ctrl.get("text")}] if next_btn_ctrl else [],
                "sections": [step_name],
            })

            # Stop BEFORE clicking submission boundary, or if no Next button exists!
            if has_submit or not next_btn_ctrl:
                break

            try:
                sel = (
                    f"#{next_btn_ctrl['id_attr']}"
                    if next_btn_ctrl.get("id_attr")
                    else f'button:has-text("{next_btn_ctrl.get("text", "Next")}")'
                )
                await page.locator(sel).first.click()
            except Exception:
                break

        return observed_steps, collected_reconciled

    # -------------------------------------------------------------------------
    # Queries, Snapshot Detail, Mappings, Review, Revalidation & Recovery
    # -------------------------------------------------------------------------

    async def _load_snapshot_model(self, session: AsyncSession, snapshot_id: str) -> ApplicationFormSnapshotModel:
        stmt = (
            select(ApplicationFormSnapshotModel)
            .where(ApplicationFormSnapshotModel.id == snapshot_id)
            .options(
                joinedload(ApplicationFormSnapshotModel.steps),
                joinedload(ApplicationFormSnapshotModel.fields).joinedload(ApplicationFormFieldModel.labels),
                joinedload(ApplicationFormSnapshotModel.fields).joinedload(ApplicationFormFieldModel.options),
                joinedload(ApplicationFormSnapshotModel.fields).joinedload(ApplicationFormFieldModel.validation_rules),
                joinedload(ApplicationFormSnapshotModel.fields).joinedload(ApplicationFormFieldModel.locators),
                joinedload(ApplicationFormSnapshotModel.fields).joinedload(ApplicationFormFieldModel.visual_evidence),
                joinedload(ApplicationFormSnapshotModel.fields).joinedload(ApplicationFormFieldModel.structural_evidence),
                joinedload(ApplicationFormSnapshotModel.conditions),
            )
        )
        res = await session.execute(stmt)
        snap = res.unique().scalar_one_or_none()
        if not snap:
            raise FormSnapshotNotFoundError(f"Form snapshot '{snapshot_id}' not found.")
        return snap

    async def list_inspections(
        self, session: AsyncSession, intent_id: Optional[str] = None, limit: int = 50
    ) -> list[FormInspectionSummarySchema]:
        stmt = (
            select(ApplicationFormInspectionModel)
            .options(joinedload(ApplicationFormInspectionModel.session))
            .order_by(ApplicationFormInspectionModel.created_at.desc())
            .limit(limit)
        )
        if intent_id:
            stmt = stmt.where(ApplicationFormInspectionModel.intent_id == intent_id)
        res = await session.execute(stmt)
        return [
            self.to_inspection_summary(
                r,
                auth_state=PortalAuthState(r.session.auth_state) if r.session else PortalAuthState.PUBLICLY_ACCESSIBLE,
            )
            for r in res.unique().scalars().all()
        ]

    async def get_inspection(self, session: AsyncSession, inspection_id: str) -> FormInspectionSummarySchema:
        stmt = (
            select(ApplicationFormInspectionModel)
            .where(ApplicationFormInspectionModel.id == inspection_id)
            .options(joinedload(ApplicationFormInspectionModel.session))
        )
        res = await session.execute(stmt)
        rec = res.unique().scalar_one_or_none()
        if not rec:
            raise InspectionNotFoundError(f"Inspection '{inspection_id}' not found.")
        return self.to_inspection_summary(
            rec,
            auth_state=PortalAuthState(rec.session.auth_state) if rec.session else PortalAuthState.PUBLICLY_ACCESSIBLE,
        )

    async def cancel_inspection(
        self, session: AsyncSession, inspection_id: str, reason: str = "Cancelled by user", actor: str = "user"
    ) -> FormInspectionSummarySchema:
        stmt = (
            select(ApplicationFormInspectionModel)
            .where(ApplicationFormInspectionModel.id == inspection_id)
            .options(joinedload(ApplicationFormInspectionModel.session))
        )
        res = await session.execute(stmt)
        rec = res.unique().scalar_one_or_none()
        if not rec:
            raise InspectionNotFoundError(f"Inspection '{inspection_id}' not found.")
        await form_recovery_manager.cancel_inspection(session, rec, reason=reason, actor=actor)
        if rec.session and rec.session.browser_session_id:
            await form_browser_session_manager.safe_release_session(
                session, rec.session.browser_session_id, keep_session_open=False
            )
        return self.to_inspection_summary(
            rec,
            auth_state=PortalAuthState(rec.session.auth_state) if rec.session else PortalAuthState.PUBLICLY_ACCESSIBLE,
        )

    async def resume_inspection(self, session: AsyncSession, inspection_id: str) -> dict[str, Any]:
        stmt = select(ApplicationFormInspectionModel).where(ApplicationFormInspectionModel.id == inspection_id)
        res = await session.execute(stmt)
        rec = res.scalar_one_or_none()
        if not rec:
            raise InspectionNotFoundError(f"Inspection '{inspection_id}' not found.")
        return await form_recovery_manager.recover_interrupted_inspection(session, rec)

    async def get_form_snapshot(self, session: AsyncSession, snapshot_id: str) -> FormSnapshotSchema:
        snap = await self._load_snapshot_model(session, snapshot_id)
        return self.to_snapshot_schema(snap)

    async def get_form_navigation(self, session: AsyncSession, snapshot_id: str) -> dict[str, Any]:
        snap = await self._load_snapshot_model(session, snapshot_id)
        edges_res = await session.execute(
            select(ApplicationFormStepRelationshipModel).where(
                ApplicationFormStepRelationshipModel.snapshot_id == snapshot_id
            )
        )
        edges = [
            FormStepEdgeSchema(
                id=e.id,
                from_step_id=e.from_step_id,
                to_step_id=e.to_step_id,
                target_step_label=e.target_step_label,
                edge_type=e.edge_type,
                is_observed=e.is_observed,
                is_inferred=e.is_inferred,
                trigger_control_label=e.trigger_control_label,
                side_effect_risk=SideEffectRisk(e.side_effect_risk),
            )
            for e in edges_res.scalars().all()
        ]
        return {
            "snapshot_id": snapshot_id,
            "coverage_state": snap.coverage_state,
            "steps": [self.to_step_schema(s).model_dump() for s in snap.steps],
            "edges": [e.model_dump() for e in edges],
        }

    async def get_field_detail(self, session: AsyncSession, field_id: str) -> FormFieldSchema:
        stmt = (
            select(ApplicationFormFieldModel)
            .where(ApplicationFormFieldModel.id == field_id)
            .options(
                joinedload(ApplicationFormFieldModel.labels),
                joinedload(ApplicationFormFieldModel.options),
                joinedload(ApplicationFormFieldModel.validation_rules),
                joinedload(ApplicationFormFieldModel.locators),
                joinedload(ApplicationFormFieldModel.visual_evidence),
                joinedload(ApplicationFormFieldModel.structural_evidence),
            )
        )
        res = await session.execute(stmt)
        fld = res.unique().scalar_one_or_none()
        if not fld:
            raise FormFieldNotFoundError(f"Form field '{field_id}' not found.")
        return self.to_field_schema(fld)

    async def get_form_mappings(self, session: AsyncSession, snapshot_id: str) -> list[FieldMappingSchema]:
        stmt = (
            select(ApplicationFormFieldMappingModel)
            .where(ApplicationFormFieldMappingModel.snapshot_id == snapshot_id)
            .options(joinedload(ApplicationFormFieldMappingModel.candidates))
        )
        res = await session.execute(stmt)
        return [self.to_mapping_schema(m) for m in res.unique().scalars().all()]

    async def review_mapping(
        self, session: AsyncSession, mapping_id: str, req: MappingReviewRequest
    ) -> FieldMappingSchema:
        stmt = (
            select(ApplicationFormFieldMappingModel)
            .where(ApplicationFormFieldMappingModel.id == mapping_id)
            .options(joinedload(ApplicationFormFieldMappingModel.candidates))
        )
        res = await session.execute(stmt)
        m = res.unique().scalar_one_or_none()
        if not m:
            raise FormFieldNotFoundError(f"Mapping '{mapping_id}' not found.")

        m.version += 1
        if req.decision == "approve":
            m.review_status = "approved"
            m.requires_human_review = False
        elif req.decision == "reject":
            m.review_status = "rejected"
            m.mapping_confidence = MappingConfidence.RESTRICTED.value
        elif req.decision == "correct":
            m.review_status = "corrected"
            m.requires_human_review = False
            if req.corrected_source_system:
                m.source_system = req.corrected_source_system
            if req.corrected_source_record_id:
                m.source_record_id = req.corrected_source_record_id
            if req.corrected_selected_option_label:
                m.selected_option_label = req.corrected_selected_option_label
            if req.corrected_selected_option_value:
                m.selected_option_value = req.corrected_selected_option_value
            m.mapping_confidence = MappingConfidence.VALIDATED_EQUIVALENT.value
        elif req.decision == "mark_sensitive" or req.mark_sensitive:
            m.requires_sensitive_approval = True
            m.mapping_type = MappingType.SENSITIVE_ANSWER_REQUIRED.value

        session.add(
            ApplicationFormMappingVersionModel(
                mapping_id=m.id,
                version_number=m.version,
                mapping_snapshot_json={
                    "review_status": m.review_status,
                    "source_record_id": m.source_record_id,
                    "selected_option_label": m.selected_option_label,
                },
                changed_by=req.actor,
                change_reason=req.notes or f"Human decision: {req.decision}",
            )
        )
        await session.flush()
        return self.to_mapping_schema(m)

    async def get_missing_information(
        self, session: AsyncSession, snapshot_id: str
    ) -> list[MissingInformationSchema]:
        res = await session.execute(
            select(ApplicationFormMissingInformationModel).where(
                ApplicationFormMissingInformationModel.snapshot_id == snapshot_id
            )
        )
        return [
            MissingInformationSchema(
                id=r.id,
                snapshot_id=r.snapshot_id,
                field_id=r.field_id,
                question_text=r.question_text,
                requiredness=FieldRequiredness(r.requiredness),
                expected_value_type=r.expected_value_type,
                target_applicant_section=r.target_applicant_section,
                sensitivity_category=r.sensitivity_category,
                review_priority=r.review_priority,
                suggested_resolution=r.suggested_resolution,
                workflow_link_path=r.workflow_link_path,
                is_resolved=r.is_resolved,
            )
            for r in res.scalars().all()
        ]

    async def get_sensitive_questions(
        self, session: AsyncSession, snapshot_id: str
    ) -> list[SensitiveQuestionSchema]:
        res = await session.execute(
            select(ApplicationFormSensitiveQuestionModel).where(
                ApplicationFormSensitiveQuestionModel.snapshot_id == snapshot_id
            )
        )
        return [
            SensitiveQuestionSchema(
                id=r.id,
                snapshot_id=r.snapshot_id,
                field_id=r.field_id,
                sensitivity_category=SensitiveQuestionCategory(r.sensitivity_category),
                is_voluntary_disclosure=r.is_voluntary_disclosure,
                is_legal_attestation=r.is_legal_attestation,
                auto_fill_blocked=r.auto_fill_blocked,
                requires_explicit_approval=r.requires_explicit_approval,
                legal_notice_text=r.legal_notice_text,
                approval_gate_id=r.approval_gate_id,
                resolution_status=r.resolution_status,
            )
            for r in res.scalars().all()
        ]

    async def get_mapping_conflicts(
        self, session: AsyncSession, snapshot_id: str
    ) -> list[MappingConflictSchema]:
        res = await session.execute(
            select(ApplicationFormMappingConflictModel).where(
                ApplicationFormMappingConflictModel.snapshot_id == snapshot_id
            )
        )
        return [
            MappingConflictSchema(
                id=r.id,
                snapshot_id=r.snapshot_id,
                field_id=r.field_id,
                conflict_type=r.conflict_type,
                description=r.description,
                conflicting_sources=r.conflicting_sources_json or [],
                resolution_status=r.resolution_status,
                resolved_by=r.resolved_by,
            )
            for r in res.scalars().all()
        ]

    async def get_readiness_report(
        self, session: AsyncSession, snapshot_id: str
    ) -> Optional[FormReadinessReportSchema]:
        res = await session.execute(
            select(ApplicationFormReadinessReportModel)
            .where(ApplicationFormReadinessReportModel.snapshot_id == snapshot_id)
            .order_by(ApplicationFormReadinessReportModel.created_at.desc())
            .limit(1)
        )
        r = res.scalar_one_or_none()
        if not r:
            return None
        return FormReadinessReportSchema(
            id=r.id,
            snapshot_id=r.snapshot_id,
            inspection_id=r.inspection_id,
            intent_id=r.intent_id,
            readiness_state=Stage33ReadinessState(r.readiness_state),
            coverage_state=FormCoverageState(r.coverage_state),
            observed_step_count=r.observed_step_count,
            unobserved_steps_exist=r.unobserved_steps_exist,
            total_observed_fields=r.total_observed_fields,
            required_observed_fields=r.required_observed_fields,
            mapped_fields_count=r.mapped_fields_count,
            missing_fields_count=r.missing_fields_count,
            sensitive_questions_count=r.sensitive_questions_count,
            conditional_branches_count=r.conditional_branches_count,
            unknown_controls_count=r.unknown_controls_count,
            locators_valid=r.locators_valid,
            outstanding_reviews_count=r.outstanding_reviews_count,
            blockers=r.blockers_json or [],
            stage33_handoff_contract=Stage33HandoffContract(**r.stage33_handoff_contract_json),
            submission_confirmed=False,
            completion_executed=False,
            created_at=r.created_at,
        )

    async def list_review_queue(
        self, session: AsyncSession, status_filter: Optional[str] = None
    ) -> list[ReviewQueueItemSchema]:
        stmt = select(ApplicationFormReviewRequestModel).order_by(
            ApplicationFormReviewRequestModel.created_at.desc()
        )
        if status_filter:
            stmt = stmt.where(ApplicationFormReviewRequestModel.status == status_filter)
        res = await session.execute(stmt)
        return [
            ReviewQueueItemSchema(
                id=r.id,
                inspection_id=r.inspection_id,
                snapshot_id=r.snapshot_id,
                field_id=r.field_id,
                mapping_id=r.mapping_id,
                review_reason=r.review_reason,
                title=r.title,
                details=r.details,
                priority=r.priority,
                status=r.status,
                reviewer_actor=r.reviewer_actor,
                resolution_notes=r.resolution_notes,
                resolved_at=r.resolved_at,
                created_at=r.created_at,
            )
            for r in res.scalars().all()
        ]

    async def invalidate_visual_and_locators_on_change(
        self,
        session: AsyncSession,
        snapshot_id: str,
        current_viewport: dict[str, Any],
    ) -> dict[str, Any]:
        """Invalidates stale visual bounding boxes when viewport/zoom/scroll shifts."""
        snap = await self._load_snapshot_model(session, snapshot_id)
        stale_visual_count = 0
        for fld in snap.fields:
            for ve in fld.visual_evidence:
                recorded = CoordinateSystemMetadata(
                    viewport_width=ve.viewport_width,
                    viewport_height=ve.viewport_height,
                    device_pixel_ratio=ve.device_pixel_ratio,
                    zoom_level=ve.zoom_level,
                    scroll_x=ve.scroll_x,
                    scroll_y=ve.scroll_y,
                    display_scale=ve.display_scale,
                )
                is_stale, reason = visual_form_inspector.check_coordinates_stale(recorded, current_viewport)
                if is_stale:
                    ve.is_stale = True
                    stale_visual_count += 1
                    for loc in fld.locators:
                        if loc.locator_strategy == LocatorStrategy.VISUAL_FALLBACK.value:
                            loc.is_stale = True
                            loc.validation_state = LocatorValidationState.STALE.value
                            loc.stale_reason = reason
        if stale_visual_count > 0:
            snap.is_stale = True
        await session.flush()
        return {"snapshot_id": snapshot_id, "invalidated_visual_boxes": stale_visual_count}

    # -------------------------------------------------------------------------
    # Schema Converters
    # -------------------------------------------------------------------------

    @staticmethod
    def to_inspection_summary(
        rec: ApplicationFormInspectionModel, auth_state: PortalAuthState = PortalAuthState.PUBLICLY_ACCESSIBLE
    ) -> FormInspectionSummarySchema:
        return FormInspectionSummarySchema(
            id=rec.id,
            intent_id=rec.intent_id,
            dossier_id=rec.dossier_id,
            form_session_id=rec.form_session_id,
            portal_id=rec.portal_id,
            target_url=rec.target_url,
            inspection_mode=InspectionMode(rec.inspection_mode),
            status=InspectionStatus(rec.status),
            auth_state=auth_state,
            coverage_state=FormCoverageState(rec.coverage_state),
            readiness_state=Stage33ReadinessState(rec.readiness_state),
            active_snapshot_id=rec.active_snapshot_id,
            total_fields_count=rec.total_fields_count,
            required_fields_count=rec.required_fields_count,
            mapped_fields_count=rec.mapped_fields_count,
            missing_fields_count=rec.missing_fields_count,
            sensitive_questions_count=rec.sensitive_questions_count,
            conflicts_count=rec.conflicts_count,
            unknown_controls_count=rec.unknown_controls_count,
            is_cancelled=rec.is_cancelled,
            submission_confirmed=False,
            completion_executed=False,
            error_message=rec.error_message,
            created_at=rec.created_at,
            updated_at=rec.updated_at,
        )

    @staticmethod
    def to_step_schema(s: ApplicationFormStepModel) -> FormStepSchema:
        return FormStepSchema(
            id=s.id,
            step_key=s.step_key,
            step_name=s.step_name,
            step_order=s.step_order,
            is_current=s.is_current,
            is_observed=s.is_observed,
            is_review_step=s.is_review_step,
            is_submission_boundary=s.is_submission_boundary,
            exploration_restricted=s.exploration_restricted,
            navigation_controls=s.navigation_controls_json or [],
            completion_dependencies=s.completion_dependencies_json or [],
            sections=s.sections_json or [],
        )

    @staticmethod
    def to_field_schema(f: ApplicationFormFieldModel) -> FormFieldSchema:
        return FormFieldSchema(
            id=f.id,
            snapshot_id=f.snapshot_id,
            step_id=f.step_id,
            field_key=f.field_key,
            section_name=f.section_name,
            field_group=f.field_group,
            original_tag=f.original_tag,
            control_type=ControlType(f.control_type),
            semantic_category=SemanticCategory(f.semantic_category),
            question_text=f.question_text,
            accessible_name=f.accessible_name,
            requiredness=FieldRequiredness(f.requiredness),
            hybrid_confidence=HybridConfidenceCategory(f.hybrid_confidence),
            is_visible=f.is_visible,
            is_enabled=f.is_enabled,
            is_conditional=f.is_conditional,
            is_sensitive=f.is_sensitive,
            is_legal_attestation=f.is_legal_attestation,
            is_voluntary_disclosure=f.is_voluntary_disclosure,
            is_submission_control=f.is_submission_control,
            side_effect_risk=SideEffectRisk(f.side_effect_risk),
            is_in_shadow_dom=f.is_in_shadow_dom,
            shadow_host_accessible=f.shadow_host_accessible,
            iframe_origin=f.iframe_origin,
            iframe_accessible=f.iframe_accessible,
            limitations=f.limitations_json or [],
            labels=[
                FieldLabelSchema(
                    id=lbl.id,
                    resolution_source=lbl.resolution_source,
                    label_text=lbl.label_text,
                    helper_text=lbl.helper_text,
                    qualifier_tokens=lbl.qualifier_tokens_json or [],
                    is_primary=lbl.is_primary,
                )
                for lbl in (f.labels or [])
            ],
            options=[
                FieldOptionSchema(
                    id=o.id,
                    option_label=o.option_label,
                    option_value=o.option_value,
                    option_group=o.option_group,
                    is_disabled=o.is_disabled,
                    order_index=o.order_index,
                )
                for o in (f.options or [])
            ],
            validation_rules=[
                ValidationRuleSchema(
                    id=vr.id,
                    rule_type=vr.rule_type,
                    rule_value=vr.rule_value,
                    source_attribute=vr.source_attribute,
                )
                for vr in (f.validation_rules or [])
            ],
            locators=[
                LocatorCandidateSchema(
                    id=loc.id,
                    priority_rank=loc.priority_rank,
                    locator_strategy=LocatorStrategy(loc.locator_strategy),
                    locator_value=loc.locator_value,
                    frame_origin=loc.frame_origin,
                    shadow_host_chain=loc.shadow_host_chain_json or [],
                    observation_version=loc.observation_version,
                    validation_state=LocatorValidationState(loc.validation_state),
                    match_count=loc.match_count,
                    is_primary=loc.is_primary,
                    is_stale=loc.is_stale,
                    stale_reason=loc.stale_reason,
                )
                for loc in (f.locators or [])
            ],
            visual_evidence=[
                VisualEvidenceSchema(
                    id=ve.id,
                    snapshot_id=ve.snapshot_id,
                    screenshot_path=ve.screenshot_path,
                    redacted_screenshot_path=ve.redacted_screenshot_path,
                    coordinates_meta=CoordinateSystemMetadata(
                        viewport_width=ve.viewport_width,
                        viewport_height=ve.viewport_height,
                        device_pixel_ratio=ve.device_pixel_ratio,
                        zoom_level=ve.zoom_level,
                        scroll_x=ve.scroll_x,
                        scroll_y=ve.scroll_y,
                        display_scale=ve.display_scale,
                        frame_timestamp=ve.observation_timestamp,
                    ),
                    bounding_box=ve.bounding_box_json or {},
                    normalized_box=ve.normalized_box_json or {},
                    visible_text=ve.visible_text,
                    grounding_confidence=HybridConfidenceCategory(ve.grounding_confidence),
                    is_stale=ve.is_stale,
                    observation_timestamp=ve.observation_timestamp,
                )
                for ve in (f.visual_evidence or [])
            ],
            structural_evidence=[
                StructuralEvidenceSchema(
                    id=se.id,
                    dom_tag=se.dom_tag,
                    dom_id=se.dom_id,
                    dom_name=se.dom_name,
                    aria_role=se.aria_role,
                    accessible_name=se.accessible_name,
                    accessible_description=se.accessible_description,
                    ax_required=se.ax_required,
                    ax_disabled=se.ax_disabled,
                    ax_checked=se.ax_checked,
                    ax_expanded=se.ax_expanded,
                    has_contradiction=se.has_contradiction,
                    contradiction_notes=se.contradiction_notes,
                    raw_attributes=se.raw_attributes_json or {},
                )
                for se in (f.structural_evidence or [])
            ],
            order_index=f.order_index,
            version=f.version,
        )

    def to_snapshot_schema(self, snap: ApplicationFormSnapshotModel) -> FormSnapshotSchema:
        return FormSnapshotSchema(
            id=snap.id,
            inspection_id=snap.inspection_id,
            form_session_id=snap.form_session_id,
            portal_id=snap.portal_id,
            intent_id=snap.intent_id,
            page_url=snap.page_url,
            page_title=snap.page_title,
            current_step_key=snap.current_step_key,
            form_fingerprint=snap.form_fingerprint,
            version_number=snap.version_number,
            coverage_state=FormCoverageState(snap.coverage_state),
            inspector_version=snap.inspector_version,
            locator_version=snap.locator_version,
            submission_boundary_detected=snap.submission_boundary_detected,
            submission_control_text=snap.submission_control_text,
            autosave_detected=snap.autosave_detected,
            autosave_signals=snap.autosave_signals_json or [],
            iframe_inventory=snap.iframe_inventory_json or [],
            shadow_dom_inventory=snap.shadow_dom_inventory_json or [],
            viewport_metadata=snap.viewport_metadata_json or {},
            limitations=snap.limitations_json or [],
            is_immutable=snap.is_immutable,
            is_stale=snap.is_stale,
            observation_timestamp=snap.observation_timestamp,
            steps=[self.to_step_schema(s) for s in (snap.steps or [])],
            fields=[self.to_field_schema(f) for f in (snap.fields or [])],
            conditions=[
                FormConditionSchema(
                    id=c.id,
                    snapshot_id=c.snapshot_id,
                    source_field_id=c.source_field_id,
                    target_field_id=c.target_field_id,
                    predicate_operator=PredicateOperator(c.predicate_operator),
                    expected_value=c.expected_value_json,
                    effect_type=c.effect_type,
                    is_observed=c.is_observed,
                    evidence_source=c.evidence_source,
                )
                for c in (snap.conditions or [])
            ],
        )

    @staticmethod
    def to_mapping_schema(m: ApplicationFormFieldMappingModel) -> FieldMappingSchema:
        return FieldMappingSchema(
            id=m.id,
            snapshot_id=m.snapshot_id,
            field_id=m.field_id,
            intent_id=m.intent_id,
            applicant_profile_id=m.applicant_profile_id,
            mapping_type=MappingType(m.mapping_type),
            mapping_confidence=MappingConfidence(m.mapping_confidence),
            source_system=m.source_system,
            source_record_id=m.source_record_id,
            source_version=m.source_version,
            approved_answer_id=m.approved_answer_id,
            artifact_id=m.artifact_id,
            selected_option_label=m.selected_option_label,
            selected_option_value=m.selected_option_value,
            redacted_preview=m.redacted_preview,
            value_ref=m.value_ref_json or {},
            explanation=m.explanation,
            requires_human_review=m.requires_human_review,
            requires_sensitive_approval=m.requires_sensitive_approval,
            review_status=m.review_status,
            never_filled_verified=True,
            version=m.version,
            candidates=[
                FieldMappingCandidateSchema(
                    id=c.id,
                    candidate_source=c.candidate_source,
                    source_record_id=c.source_record_id,
                    proposed_value_preview=c.proposed_value_preview,
                    confidence_category=MappingConfidence(c.confidence_category),
                    rationale=c.rationale,
                    is_ai_suggested=c.is_ai_suggested,
                    ai_validation_passed=c.ai_validation_passed,
                    is_selected=c.is_selected,
                )
                for c in (m.candidates or [])
            ],
        )


form_intelligence_service = ApplicationFormIntelligenceService()
