"""REST API Integration Tests for Stage 31 Application Preparation Endpoints."""

from uuid import uuid4
import pytest
from httpx import ASGITransport, AsyncClient
from app.core.config import settings
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.main import app


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.api_key}"}


@pytest.mark.asyncio
async def test_application_preparation_auth_required():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Request without auth should return 401
        res = await client.get("/api/v1/application-preparation/status")
        assert res.status_code == 401


@pytest.mark.asyncio
async def test_application_preparation_status_endpoint(auth_headers):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/v1/application-preparation/status", headers=auth_headers)
        assert res.status_code == 200
        data = res.json()
        assert "active_intents" in data
        assert "locally_prepared_dossiers" in data
        assert "external_submissions_confirmed" in data
        assert data["external_submissions_confirmed"] == 0
        assert data["external_submissions_attempted"] == 0
        assert data["system_readiness"] == "operational"


@pytest.mark.asyncio
async def test_application_preparation_full_lifecycle_api(auth_headers):
    job_id = f"job_api_test_{uuid4().hex[:8]}"
    # 1. Seed test job in database
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id=job_id,
            display_title="Senior Python Backend Engineer",
            normalized_title="senior python backend engineer",
            status="active",
        )
        session.add(job)
        await session.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 2. Create Application Intent
        create_res = await client.post(
            "/api/v1/application-preparation/intents",
            headers=auth_headers,
            json={
                "applicant_profile_id": "prof_primary_applicant",
                "canonical_job_id": job_id,
                "career_strategy_id": "strat_backend",
                "preparation_mode": "supervised",
            },
        )
        assert create_res.status_code in (200, 201)
        intent_data = create_res.json()
        intent_id = intent_data["id"]
        assert intent_data["canonical_job_id"] == job_id

        # 3. Get Intent by ID
        get_res = await client.get(
            f"/api/v1/application-preparation/intents/{intent_id}",
            headers=auth_headers,
        )
        assert get_res.status_code == 200
        assert get_res.json()["id"] == intent_id

        # 4. Run Preflight
        preflight_res = await client.post(
            f"/api/v1/application-preparation/preflight?intent_id={intent_id}",
            headers=auth_headers,
        )
        assert preflight_res.status_code == 200
        preflight_data = preflight_res.json()
        assert "overall_result" in preflight_data

        # 5. Prepare Dossier
        prepare_res = await client.post(
            f"/api/v1/application-preparation/intents/{intent_id}/prepare",
            headers=auth_headers,
        )
        assert prepare_res.status_code == 200
        dossier_data = prepare_res.json()
        dossier_id = dossier_data["id"]
        assert dossier_data["intent_id"] == intent_id

        # 6. Evaluate Readiness
        readiness_res = await client.post(
            f"/api/v1/application-preparation/readiness/{intent_id}/evaluate",
            headers=auth_headers,
        )
        assert readiness_res.status_code == 200
        readiness_data = readiness_res.json()
        assert readiness_data["submission_confirmed"] is False
        assert "readiness_state" in readiness_data
        assert "checks" in readiness_data

        # 7. Create Workflow Plan
        plan_res = await client.post(
            f"/api/v1/application-preparation/plans?intent_id={intent_id}&dossier_id={dossier_id}",
            headers=auth_headers,
        )
        assert plan_res.status_code in (200, 201)
        plan_data = plan_res.json()
        plan_id = plan_data["id"]
        assert len(plan_data["steps"]) == 10

        # 8. Execute Local Plan
        exec_res = await client.post(
            f"/api/v1/application-preparation/plans/{plan_id}/execute-local",
            headers=auth_headers,
        )
        assert exec_res.status_code == 200
        exec_data = exec_res.json()
        assert exec_data["plan_status"] == "local_preparation_completed"

        # 9. Export Dossier
        export_res = await client.post(
            f"/api/v1/application-preparation/dossiers/{dossier_id}/export",
            headers=auth_headers,
        )
        assert export_res.status_code == 200
        export_data = export_res.json()
        assert export_data["export_path"] is not None


@pytest.mark.asyncio
async def test_diagnostics_endpoint(auth_headers):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/v1/application-preparation/diagnostics", headers=auth_headers)
        assert res.status_code == 200
        diag = res.json()
        assert "stage" in diag
        assert diag["status"] == "healthy"
