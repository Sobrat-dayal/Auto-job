"""Stage 34 Tests: Comprehensive FastAPI REST API Tests for /api/v1/application-submission/*."""

import pytest

from app.db.engine import async_session_factory
from app.recruitment.applications.submission.contracts import SubmissionAuthorizationMode
from tests._submission_fixtures import ControlledPortalServer, seed_ready_submission_pipeline


@pytest.mark.asyncio
async def test_api_application_submission_end_to_end_lifecycle(async_client, auth_headers):
    """Tests all Stage 34 FastAPI endpoints: intents, preflight, authorization, approval, execute, attempts, receipt, budgets, diagnostics."""
    with ControlledPortalServer(mode="confirmed") as portal:
        async with async_session_factory() as session:
            seeded = await seed_ready_submission_pipeline(
                session,
                owner_id="autonom-desktop-local",
                destination_url=portal.apply_url,
                is_fixture_mode=False,
                auth_mode=SubmissionAuthorizationMode.MANUAL_APPROVAL,
                create_submission_intent=False,
            )

        # 1. Create submission intent via API
        create_resp = await async_client.post(
            "/api/v1/application-submission/intents",
            headers=auth_headers,
            json={
                "application_intent_id": seeded["app_intent"].id,
                "completion_session_id": seeded["comp_session"].id,
                "authorization_mode": "manual_approval",
                "target_url": portal.apply_url,
                "is_fixture_mode": False,
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        intent_id = create_resp.json()["id"]

        # 2. Overview status + list intents
        st_resp = await async_client.get("/api/v1/application-submission/status", headers=auth_headers)
        assert st_resp.status_code == 200
        assert st_resp.json()["status"] == "operational"

        lst_resp = await async_client.get("/api/v1/application-submission/intents", headers=auth_headers)
        assert lst_resp.status_code == 200
        assert any(i["id"] == intent_id for i in lst_resp.json())

        # 3. Preflight before manual approval -> needs_authorization
        pre_resp = await async_client.post(
            f"/api/v1/application-submission/intents/{intent_id}/preflight",
            headers=auth_headers,
            json={"revalidate_live_dom": False},
        )
        assert pre_resp.status_code == 200
        assert pre_resp.json()["outcome"] == "needs_authorization"

        get_pre = await async_client.get(
            f"/api/v1/application-submission/intents/{intent_id}/preflight", headers=auth_headers
        )
        assert get_pre.status_code == 200
        assert len(get_pre.json()["checks"]) == 24

        # 4. Execute blocked (403) before explicit approval
        exec_blocked = await async_client.post(
            f"/api/v1/application-submission/intents/{intent_id}/execute",
            headers=auth_headers,
            json={},
        )
        assert exec_blocked.status_code == 403

        # 5. Request approval & approve via Approval Center endpoints
        req_ap = await async_client.post(
            f"/api/v1/application-submission/intents/{intent_id}/request-approval",
            headers=auth_headers,
            json={"scope_notes": "Approve submission via API"},
        )
        assert req_ap.status_code == 200
        approval_id = req_ap.json()["id"]

        list_ap = await async_client.get("/api/v1/application-submission/approvals", headers=auth_headers)
        assert list_ap.status_code == 200
        assert any(a["id"] == approval_id for a in list_ap.json())

        dec_ap = await async_client.post(
            f"/api/v1/application-submission/approvals/{approval_id}/decide",
            headers=auth_headers,
            json={"decision": "approved", "notes": "Approved"},
        )
        assert dec_ap.status_code == 200
        assert dec_ap.json()["decision"] == "approved"

        # 6. Execute controlled submission -> ConfirmedSubmitted!
        exec_ok = await async_client.post(
            f"/api/v1/application-submission/intents/{intent_id}/execute",
            headers=auth_headers,
            json={"bypass_preflight_cache": True},
        )
        assert exec_ok.status_code == 200, exec_ok.text
        att = exec_ok.json()
        assert att["outcome_classification"] == "confirmed_submitted"
        assert att["confirmation_id_observed"] == "CONF-APP-77412"

        # 7. Attempt detail, evidence, receipt & Stage 35 handoff, duplicates, budgets, settings, diagnostics
        att_det = await async_client.get(
            f"/api/v1/application-submission/attempts/{att['id']}", headers=auth_headers
        )
        assert att_det.status_code == 200
        assert len(att_det.json()["evidence"]) == 1

        rec_resp = await async_client.get(
            f"/api/v1/application-submission/intents/{intent_id}/receipt", headers=auth_headers
        )
        assert rec_resp.status_code == 200
        assert rec_resp.json()["stage35_handoff"]["employer_application_id"] == "CONF-APP-77412"

        # Retry after confirmed -> HTTP 409 Conflict (Duplicate prevented!)
        dup_retry = await async_client.post(
            f"/api/v1/application-submission/intents/{intent_id}/execute",
            headers=auth_headers,
            json={},
        )
        assert dup_retry.status_code == 409

        assert (await async_client.get("/api/v1/application-submission/duplicates", headers=auth_headers)).status_code == 200
        assert (await async_client.get("/api/v1/application-submission/budgets", headers=auth_headers)).status_code == 200
        assert (await async_client.get("/api/v1/application-submission/settings", headers=auth_headers)).status_code == 200
        diag = await async_client.get("/api/v1/application-submission/diagnostics", headers=auth_headers)
        assert diag.status_code == 200
        assert len(diag.json()["checkpoints"]) >= 1
