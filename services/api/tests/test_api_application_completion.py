"""Stage 33 FastAPI REST API Lifecycle & Zero-Submission OpenAPI Audit Tests."""

from uuid import uuid4

import pytest

from app.db.engine import async_session_factory
from app.db.models import AuthorizationGrantRecord, CanonicalJobModel


@pytest.mark.asyncio
async def test_application_completion_api_lifecycle_and_zero_submit_routes(async_client, auth_headers):
    # 1. Verify OpenAPI contains zero application submission endpoints in Stage 33
    openapi_resp = await async_client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    completion_paths = [
        p for p in openapi_resp.json().get("paths", {}).keys() if "/application-completion/" in p
    ]
    assert len(completion_paths) >= 25
    assert not any("submit-application" in p or "/submit" in p for p in completion_paths)

    # 2. Verify overview status metrics (submissions_executed_count === 0)
    st_resp = await async_client.get("/api/v1/application-completion/status", headers=auth_headers)
    assert st_resp.status_code == 200
    assert st_resp.json()["submissions_executed_count"] == 0

    # 3. Settings GET & PUT persistence check (submission boundary always stays locked)
    cfg_resp = await async_client.get("/api/v1/application-completion/settings", headers=auth_headers)
    assert cfg_resp.status_code == 200
    assert cfg_resp.json()["strict_submission_boundary_locked"] is True

    upd_cfg = await async_client.put(
        "/api/v1/application-completion/settings",
        headers=auth_headers,
        json={
            "prefer_deterministic_dom": True,
            "enable_visual_fallback": True,
            "max_concurrent_completions": 2,
            "capture_verification_screenshots": True,
            "redact_sensitive_values": True,
            "allow_authorized_autosave": False,
            "strict_submission_boundary_locked": False,  # Server MUST force True!
        },
    )
    assert upd_cfg.status_code == 200
    assert upd_cfg.json()["strict_submission_boundary_locked"] is True

    # 4. Create Canonical Job -> Stage 31 Intent -> Stage 32 Inspection -> Stage 33 Session -> Start -> Report
    job_id = f"job_api33_{uuid4().hex[:8]}"
    async with async_session_factory() as session:
        session.add(
            CanonicalJobModel(
                id=job_id,
                display_title="API Completion Eng",
                normalized_title="api completion eng",
                status="active",
            )
        )
        await session.commit()

    intent_resp = await async_client.post(
        "/api/v1/application-preparation/intents",
        headers=auth_headers,
        json={"applicant_profile_id": "prof_1", "canonical_job_id": job_id},
    )
    assert intent_resp.status_code in (200, 201)
    intent_id = intent_resp.json()["id"]

    async with async_session_factory() as session:
        gid = f"grant_api33_{uuid4().hex[:8]}"
        session.add(
            AuthorizationGrantRecord(
                id=gid,
                name="API33 Grant",
                grant_type="workflow_scoped",
                subject_type="user",
                subject_id="*",
                workflow_id=intent_id,
                allowed_capabilities_json=["application.form.fill.*"],
                resource_scope_json={"intent_id": intent_id},
                risk_limit="high",
                is_revoked=False,
                created_by="api_test",
            )
        )
        await session.commit()

    html = """
    <html><body>
      <form id="api33-f">
        <label for="email">Email *</label><input id="email" name="email" type="email" required />
        <label for="city">City</label><input id="city" name="city" type="text" />
        <label><input id="cert" name="cert" type="checkbox" required /> I certify information is accurate.</label>
        <button type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    profile_override = {"profile_id": "prof_1", "emails": ["api33@example.com"], "location": {"city": "Denver"}}
    insp_resp = await async_client.post(
        f"/api/v1/application-forms/intents/{intent_id}/inspect",
        headers=auth_headers,
        json={
            "target_url": "https://fixture.local/api33",
            "inspection_mode": "fixture_test",
            "html_fixture_content": html,
            "capture_screenshots": False,
        },
    )
    assert insp_resp.status_code == 201
    snap_id = insp_resp.json()["active_snapshot_id"]

    sess_resp = await async_client.post(
        "/api/v1/application-completion/sessions",
        headers=auth_headers,
        json={
            "intent_id": intent_id,
            "form_snapshot_id": snap_id,
            "target_url": "https://fixture.local/api33",
            "is_fixture_mode": True,
            "html_fixture_content": html,
            "grant_refs": [gid],
            "override_applicant_profile": profile_override,
        },
    )
    assert sess_resp.status_code == 201
    sess_id = sess_resp.json()["id"]

    start_resp = await async_client.post(
        f"/api/v1/application-completion/sessions/{sess_id}/start",
        headers=auth_headers,
        json={"allow_intermediate_navigation": True, "allow_draft_save": False},
    )
    assert start_resp.status_code == 200
    started = start_resp.json()
    assert started["submitted_in_stage33"] is False
    assert started["submission_boundary_locked"] is True
    assert started["state"] == "waiting_for_approval"

    # 5. Inspect Field Actions, Checkpoints, Side-Effects, Pre-Submission Report & Reviews
    fields_resp = await async_client.get(
        f"/api/v1/application-completion/sessions/{sess_id}/fields", headers=auth_headers
    )
    assert fields_resp.status_code == 200
    assert len(fields_resp.json()) >= 2

    chk_resp = await async_client.get(
        f"/api/v1/application-completion/sessions/{sess_id}/checkpoints", headers=auth_headers
    )
    assert chk_resp.status_code == 200
    assert len(chk_resp.json()) >= 2

    se_resp = await async_client.get(
        f"/api/v1/application-completion/sessions/{sess_id}/side-effects", headers=auth_headers
    )
    assert se_resp.status_code == 200
    assert len(se_resp.json()) >= 1

    rep_resp = await async_client.get(
        f"/api/v1/application-completion/sessions/{sess_id}/pre-submission", headers=auth_headers
    )
    assert rep_resp.status_code == 200
    rep = rep_resp.json()
    assert len(rep["checks"]) == 20
    assert rep["stage34_handoff_contract"]["submitted_in_stage33"] is False

    # 6. Resolve sensitive review via HTTP & verify cancel works cleanly
    rev_resp = await async_client.get(
        "/api/v1/application-completion/review-queue?status_filter=pending", headers=auth_headers
    )
    assert rev_resp.status_code == 200
    revs = [r for r in rev_resp.json() if r["session_id"] == sess_id]
    assert len(revs) >= 1

    res_rev = await async_client.post(
        f"/api/v1/application-completion/reviews/{revs[0]['id']}/resolve",
        headers=auth_headers,
        json={"decision": "approve", "approved_value": "true", "notes": "Verified via API test"},
    )
    assert res_rev.status_code == 200
    assert res_rev.json()["status"] == "approved"

    cancel_resp = await async_client.post(
        f"/api/v1/application-completion/sessions/{sess_id}/cancel",
        headers=auth_headers,
        json={"reason": "api_cleanup"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["state"] == "cancelled"
