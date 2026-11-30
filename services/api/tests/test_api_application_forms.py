"""Stage 32 FastAPI Endpoints Integration Tests."""

from uuid import uuid4
import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel


@pytest.mark.asyncio
async def test_application_forms_api_lifecycle_and_no_submit_endpoints(async_client, auth_headers):
    # 1. Verify status & invariants
    st = await async_client.get("/api/v1/application-forms/status", headers=auth_headers)
    assert st.status_code == 200
    body = st.json()
    assert body["forms_filled_count"] == 0
    assert body["documents_uploaded_count"] == 0
    assert body["submissions_executed_count"] == 0

    # 2. Portals endpoint
    portals = await async_client.get("/api/v1/application-forms/portals", headers=auth_headers)
    assert portals.status_code == 200
    assert any(p["provider_id"] == "greenhouse" for p in portals.json())

    # 3. Create intent via Stage 31 API and trigger fixture inspection via HTTP POST
    job_id = f"job_api_{uuid4().hex[:8]}"
    async with async_session_factory() as session:
        job = CanonicalJobModel(id=job_id, display_title="API Eng", normalized_title="api eng", status="active")
        session.add(job)
        await session.commit()

    intent_resp = await async_client.post(
        "/api/v1/application-preparation/intents",
        headers=auth_headers,
        json={"applicant_profile_id": "prof_1", "canonical_job_id": job_id},
    )
    assert intent_resp.status_code in (200, 201)
    intent_id = intent_resp.json()["id"]

    html = """
    <html><body>
      <form id="api-f">
        <label for="fn">First Name</label><input id="fn" type="text" required />
        <label for="em">Email</label><input id="em" type="email" required />
        <button type="submit">Submit Application</button>
      </form>
    </body></html>
    """
    insp_resp = await async_client.post(
        f"/api/v1/application-forms/intents/{intent_id}/inspect",
        headers=auth_headers,
        json={
            "target_url": "https://fixture.local/api",
            "inspection_mode": "fixture_test",
            "html_fixture_content": html,
            "capture_screenshots": False,
        },
    )
    assert insp_resp.status_code == 201
    insp_data = insp_resp.json()
    snap_id = insp_data["active_snapshot_id"]
    assert snap_id is not None
    assert insp_data["submission_confirmed"] is False

    # 4. Query snapshot, fields, mappings, readiness, diagnostics
    form_resp = await async_client.get(f"/api/v1/application-forms/forms/{snap_id}", headers=auth_headers)
    assert form_resp.status_code == 200
    assert len(form_resp.json()["fields"]) >= 3

    maps_resp = await async_client.get(f"/api/v1/application-forms/forms/{snap_id}/mappings", headers=auth_headers)
    assert maps_resp.status_code == 200

    ready_resp = await async_client.get(f"/api/v1/application-forms/forms/{snap_id}/readiness", headers=auth_headers)
    assert ready_resp.status_code == 200
    assert ready_resp.json()["submission_confirmed"] is False
    assert ready_resp.json()["stage33_handoff_contract"]["requires_live_revalidation_in_stage33"] is True

    diag_resp = await async_client.get("/api/v1/application-forms/diagnostics", headers=auth_headers)
    assert diag_resp.status_code == 200
    assert diag_resp.json()["stage_boundary"] == "stage_32_read_only_inspection_only"

    # 5. SSRF attempt via API must return 403
    ssrf_resp = await async_client.post(
        f"/api/v1/application-forms/intents/{intent_id}/inspect",
        headers=auth_headers,
        json={
            "target_url": "http://169.254.169.254/latest/meta-data",
            "inspection_mode": "hybrid",
        },
    )
    assert ssrf_resp.status_code == 403
