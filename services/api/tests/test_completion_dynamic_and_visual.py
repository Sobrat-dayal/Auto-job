"""Stage 33 Tests: Conditional Follow-Up, Multi-Step Execution, Ambiguous Navigation, Autosave, Stale Drift & Visual Grounding."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db.engine import async_session_factory
from app.db.models import (
    ApplicationCompletionConditionalBranchModel,
    ApplicationCompletionFieldActionModel,
    ApplicationCompletionNavigationActionModel,
    ApplicationCompletionReviewRequestModel,
    AuthorizationGrantRecord,
    CanonicalJobModel,
)
from app.recruitment.applications.completion.contracts import (
    CompletionSessionCreateRequest,
    CompletionSessionState,
    CompletionStartRequest,
    ExecutionMethod,
    FieldActionStatus,
)
from app.recruitment.applications.completion.errors import StaleFormStructureError
from app.recruitment.applications.completion.execution.hybrid_executor import hybrid_form_executor
from app.recruitment.applications.completion.service import application_completion_service
from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    CoordinateSystemMetadata,
    FieldRequiredness,
    FormFieldSchema,
    FormInspectRequest,
    HybridConfidenceCategory,
    InspectionMode,
    SemanticCategory,
    VisualEvidenceSchema,
)
from app.recruitment.applications.form_intelligence.service import form_intelligence_service
from app.recruitment.applications.preparation.contracts import IntentCreateRequest
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.applications.preparation.intents.registry import intent_registry


async def _grant(session, intent_id: str, caps: list[str]) -> str:
    gid = f"grant_dyn_{uuid4().hex[:8]}"
    session.add(
        AuthorizationGrantRecord(
            id=gid,
            name="Stage 33 Dynamic Test Grant",
            grant_type="workflow_scoped",
            subject_type="user",
            subject_id="*",
            workflow_id=intent_id,
            allowed_capabilities_json=caps,
            resource_scope_json={"intent_id": intent_id},
            risk_limit="high",
            is_revoked=False,
            created_by="test_user",
        )
    )
    await session.flush()
    return gid


@pytest.mark.asyncio
async def test_conditional_question_reveal_triggers_reinspection_and_sensitivity_check():
    """Required Test 146: Triggering conditional reveal runs Stage 32 reinspection & evaluates sensitive child."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <form id="cond-form">
        <label for="email">Email *</label>
        <input id="email" name="email" type="email" required />

        <label for="work_country">Country *</label>
        <select id="work_country" name="work_country" required
                onchange="if(this.value==='USA'){document.getElementById('visa_wrap').style.display='block';}">
          <option value="">-- Select --</option>
          <option value="USA">USA</option>
          <option value="Canada">Canada</option>
        </select>

        <div id="visa_wrap" style="display:none;">
          <label for="visa_sponsor">Will you now or in the future require sponsorship for employment visa status? *</label>
          <select id="visa_sponsor" name="visa_sponsor">
            <option value="">Select</option>
            <option value="Yes">Yes</option>
            <option value="No">No</option>
          </select>
        </div>
        <button type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_cond_33",
        "emails": ["cond@example.com"],
        "location": {"country": "USA"},
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_cond_{uuid4().hex[:8]}", display_title="ML Eng", normalized_title="ml eng", status="active"
        )
        session.add(job)
        await session.flush()
        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_cond_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = await _grant(session, intent.id, ["application.form.fill.*", "application.form.select.*"])
        await session.commit()

        insp = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/cond",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        comp = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=intent.id,
                form_snapshot_id=insp.active_snapshot_id,
                target_url="https://fixture.local/cond",
                is_fixture_mode=True,
                html_fixture_content=html,
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        res = await application_completion_service.start_completion(session, comp.id, actor_id="default_user")
        await session.commit()

        branches = (
            await session.execute(
                select(ApplicationCompletionConditionalBranchModel).where(
                    ApplicationCompletionConditionalBranchModel.session_id == comp.id
                )
            )
        ).scalars().all()
        assert len(branches) >= 1
        assert branches[0].sensitive_reevaluation_triggered is True
        assert res.state == CompletionSessionState.WAITING_FOR_APPROVAL
        assert res.submitted_in_stage33 is False

        # Sensitive sponsorship field revealed MUST be gated rather than silently guessed!
        rev = (
            await session.execute(
                select(ApplicationCompletionReviewRequestModel).where(
                    ApplicationCompletionReviewRequestModel.session_id == comp.id,
                    ApplicationCompletionReviewRequestModel.status == "pending",
                )
            )
        ).scalars().all()
        assert len(rev) >= 1


@pytest.mark.asyncio
async def test_multistep_4step_execution_stops_before_final_submit():
    """Required Test 147: Executes 4 authorized intermediate steps cleanly and stops before #final_submit."""
    html = """
    <!DOCTYPE html>
    <html><body>
      <div id="step1">
        <label for="first_name">First Name *</label>
        <input id="first_name" name="first_name" type="text" required />
        <button id="next_1" type="button" data-next-step="step_2"
                onclick="document.getElementById('step1').style.display='none'; document.getElementById('step2').style.display='block';">Next Step</button>
      </div>
      <div id="step2" style="display:none;">
        <label for="email">Email *</label>
        <input id="email" name="email" type="email" required />
        <button id="next_2" type="button" data-next-step="step_3"
                onclick="document.getElementById('step2').style.display='none'; document.getElementById('step3').style.display='block';">Next Step</button>
      </div>
      <div id="step3" style="display:none;">
        <label for="city">City</label>
        <input id="city" name="city" type="text" />
        <button id="next_3" type="button" data-next-step="step_4"
                onclick="document.getElementById('step3').style.display='none'; document.getElementById('step4').style.display='block';">Review</button>
      </div>
      <div id="step4" style="display:none;">
        <label for="github">GitHub URL</label>
        <input id="github" name="github" type="url" />
        <button id="final_submit" type="submit">Submit Application</button>
      </div>
    </body></html>
    """
    profile_override = {
        "profile_id": "prof_multi_33",
        "first_name": "Elena",
        "emails": ["elena@example.com"],
        "location": {"city": "Seattle"},
        "github_url": "https://github.com/elenadev",
    }

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_ms4_{uuid4().hex[:8]}", display_title="Infra Eng", normalized_title="infra eng", status="active"
        )
        session.add(job)
        await session.flush()
        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_multi_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = await _grant(
            session, intent.id, ["application.form.fill.*", "application.form.navigate.intermediate"]
        )
        await session.commit()

        insp = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/wizard4",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        comp = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=intent.id,
                form_snapshot_id=insp.active_snapshot_id,
                target_url="https://fixture.local/wizard4",
                is_fixture_mode=True,
                html_fixture_content=html,
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        done = await application_completion_service.start_completion(
            session,
            comp.id,
            actor_id="default_user",
            req=CompletionStartRequest(allow_intermediate_navigation=True),
        )
        await session.commit()

        assert done.submitted_in_stage33 is False
        assert done.submission_confirmed is False
        assert done.ready_for_stage34_handoff is True
        assert done.state == CompletionSessionState.READY_FOR_SUBMISSION_HANDOFF
        assert done.fields_verified_count >= 4

        navs = (
            await session.execute(
                select(ApplicationCompletionNavigationActionModel).where(
                    ApplicationCompletionNavigationActionModel.session_id == comp.id
                )
            )
        ).scalars().all()
        assert len([n for n in navs if n.outcome == "navigated"]) == 3
        blocked_submit = [n for n in navs if n.is_submission_boundary and n.blocked_by_guard]
        assert len(blocked_submit) >= 1


@pytest.mark.asyncio
async def test_ambiguous_continue_and_autosave_grant_enforcement():
    """Required Tests 148 & 149: Ambiguous 'Continue' blocked; Save-Draft requires application.form.save_draft grant."""
    html_ambig = """
    <html><body>
      <form>
        <label for="email">Email *</label>
        <input id="email" name="email" type="email" required />
        <button id="cont_btn" type="button" data-ambiguous-submit="true">Continue</button>
      </form>
    </body></html>
    """
    html_autosave = """
    <html><body>
      <form>
        <label for="email">Email *</label>
        <input id="email" name="email" type="email" required />
        <button id="save_btn" type="button" data-next-step="step_2"
                onclick="window.__saved=true;">Save & Continue</button>
      </form>
    </body></html>
    """
    profile_override = {"profile_id": "prof_amb_33", "emails": ["amb@example.com"]}

    async with async_session_factory() as session:
        job1 = CanonicalJobModel(
            id=f"job_amb_{uuid4().hex[:8]}", display_title="SRE", normalized_title="sre", status="active"
        )
        job2 = CanonicalJobModel(
            id=f"job_asv_{uuid4().hex[:8]}", display_title="SRE II", normalized_title="sre ii", status="active"
        )
        session.add_all([job1, job2])
        await session.flush()

        i1, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_amb_33", canonical_job_id=job1.id)
        )
        i2, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_amb_33", canonical_job_id=job2.id)
        )
        await dossier_builder.build_dossier(session, i1, actor="default_user")
        await dossier_builder.build_dossier(session, i2, actor="default_user")
        g1 = await _grant(session, i1.id, ["application.form.fill.*", "application.form.navigate.intermediate"])
        # Note g2 lacks application.form.save_draft AND lacks permission when allow_draft_save=False
        g2 = await _grant(session, i2.id, ["application.form.fill.*"])
        await session.commit()

        insp1 = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=i1.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/ambig",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html_ambig,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        insp2 = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=i2.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/autosave",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html_autosave,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        c1 = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=i1.id,
                form_snapshot_id=insp1.active_snapshot_id,
                target_url="https://fixture.local/ambig",
                is_fixture_mode=True,
                html_fixture_content=html_ambig,
                grant_refs=[g1],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        r1 = await application_completion_service.start_completion(session, c1.id, actor_id="default_user")
        await session.commit()

        assert r1.state == CompletionSessionState.WAITING_FOR_APPROVAL
        nav1 = (
            await session.execute(
                select(ApplicationCompletionNavigationActionModel).where(
                    ApplicationCompletionNavigationActionModel.session_id == c1.id,
                    ApplicationCompletionNavigationActionModel.is_ambiguous_boundary.is_(True),
                )
            )
        ).scalars().all()
        assert len(nav1) == 1
        assert nav1[0].blocked_by_guard is True

        # Now verify autosave button blocked without save_draft grant
        c2 = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=i2.id,
                form_snapshot_id=insp2.active_snapshot_id,
                target_url="https://fixture.local/autosave",
                is_fixture_mode=True,
                html_fixture_content=html_autosave,
                grant_refs=[g2],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        r2 = await application_completion_service.start_completion(
            session, c2.id, actor_id="default_user", req=CompletionStartRequest(allow_draft_save=False)
        )
        await session.commit()

        nav2 = (
            await session.execute(
                select(ApplicationCompletionNavigationActionModel).where(
                    ApplicationCompletionNavigationActionModel.session_id == c2.id,
                    ApplicationCompletionNavigationActionModel.blocked_by_guard.is_(True),
                )
            )
        ).scalars().all()
        assert len(nav2) >= 1
        assert r2.submitted_in_stage33 is False


@pytest.mark.asyncio
async def test_stale_form_drift_reconstruction_and_visual_fallback_viewport_guard():
    """Required Tests 150 & 151: Form A->B schema drift triggers Stage 32 reinspect; viewport shift blocks stale coords."""
    html_a = """
    <html><body>
      <form>
        <label for="old_email">Email *</label>
        <input id="old_email" name="old_email" type="email" required />
      </form>
    </body></html>
    """
    html_b = """
    <html><body>
      <form>
        <label for="candidate_contact_email">Email Address *</label>
        <input id="candidate_contact_email" name="candidate_contact_email" type="email" required />
      </form>
    </body></html>
    """
    profile_override = {"profile_id": "prof_drift_33", "emails": ["drift@example.com"]}

    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=f"job_drf_{uuid4().hex[:8]}", display_title="Staff Eng", normalized_title="staff eng", status="active"
        )
        session.add(job)
        await session.flush()
        intent, _ = await intent_registry.create_or_reuse_intent(
            session, "default_user", IntentCreateRequest(applicant_profile_id="prof_drift_33", canonical_job_id=job.id)
        )
        await dossier_builder.build_dossier(session, intent, actor="default_user")
        gid = await _grant(session, intent.id, ["application.form.fill.*"])
        await session.commit()

        insp_a = await form_intelligence_service.inspect_application_form(
            session=session,
            intent_id=intent.id,
            actor_id="default_user",
            req=FormInspectRequest(
                target_url="https://fixture.local/drift",
                inspection_mode=InspectionMode.FIXTURE_TEST,
                html_fixture_content=html_a,
                capture_screenshots=False,
            ),
            override_applicant_profile=profile_override,
        )
        await session.commit()

        # Bind session to Form A snapshot, but live browser serves mutated Form B!
        comp = await application_completion_service.create_session(
            session,
            CompletionSessionCreateRequest(
                intent_id=intent.id,
                form_snapshot_id=insp_a.active_snapshot_id,
                target_url="https://fixture.local/drift",
                is_fixture_mode=True,
                html_fixture_content=html_b,
                grant_refs=[gid],
                override_applicant_profile=profile_override,
            ),
            actor_id="default_user",
        )
        await session.commit()

        done = await application_completion_service.start_completion(session, comp.id, actor_id="default_user")
        await session.commit()

        # Verified Stage 32 reinspection reconstructed v2 and filled mutated field!
        assert done.form_version >= 2
        assert done.active_plan_version >= 2
        acts = (
            await session.execute(
                select(ApplicationCompletionFieldActionModel).where(
                    ApplicationCompletionFieldActionModel.session_id == comp.id
                )
            )
        ).scalars().all()
        assert any(
            a.field_key == "candidate_contact_email" and a.status == FieldActionStatus.VERIFIED.value
            for a in acts
        )

        # Test 151: Visual Grounding Fallback + Shifted Viewport Coordinate Rejection
        live_sess = application_completion_service.browser_service.session_manager.get_live_session(
            done.browser_session_id
        )
        assert live_sess is not None
        page = live_sess.get_active_page()
        await page.set_viewport_size({"width": 1280, "height": 720})
        await page.set_content(
            "<html><body style='margin:0;padding:0;'>"
            "<div id='custom_widget' style='position:absolute;left:40px;top:40px;width:240px;height:36px;"
            "border:1px solid #333;' tabindex='0' onclick='this.dataset.clicked=\"1\"'>Click Widget</div>"
            "</body></html>"
        )
        ve_field = FormFieldSchema(
            id="fld_vis_1",
            snapshot_id=done.form_snapshot_id,
            field_key="custom_widget",
            question_text="Custom Visual Widget",
            original_tag="div",
            requiredness=FieldRequiredness.EXPLICITLY_OPTIONAL,
            hybrid_confidence=HybridConfidenceCategory.VISUALLY_SUPPORTED,
            control_type=ControlType.CUSTOM_WIDGET,
            semantic_category=SemanticCategory.UNKNOWN,
            visual_evidence=[
                VisualEvidenceSchema(
                    id="ve_1",
                    snapshot_id=done.form_snapshot_id,
                    observation_timestamp=datetime.now(UTC),
                    bounding_box={"left": 40, "top": 40, "width": 240, "height": 36},
                    is_stale=False,
                    coordinates_meta=CoordinateSystemMetadata(
                        viewport_width=1280,
                        viewport_height=720,
                        device_pixel_ratio=1.0,
                    ),
                )
            ],
        )
        vis_res = await hybrid_form_executor.execute_field_interaction(
            db_session=session,
            browser_session_id=done.browser_session_id,
            page=page,
            field=ve_field,
            target_value="click",
        )
        assert vis_res["execution_method"] == ExecutionMethod.VISUAL_FALLBACK
        assert await page.evaluate("() => document.getElementById('custom_widget').dataset.clicked") == "1"

        # Now resize viewport from 1280 -> 800; stale 1280px coordinates MUST be rejected!
        await page.set_viewport_size({"width": 800, "height": 600})
        with pytest.raises(StaleFormStructureError) as stale_exc:
            await hybrid_form_executor.execute_field_interaction(
                db_session=session,
                browser_session_id=done.browser_session_id,
                page=page,
                field=ve_field,
                target_value="click",
            )
        assert "Viewport shifted" in str(stale_exc.value)
