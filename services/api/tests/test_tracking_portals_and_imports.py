"""Tests for Stage 35 Live HTTP Portal Monitoring, Rate Limits, Boundary Detection & CSV/JSON Imports."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from uuid import uuid4

import pytest

from app.recruitment.applications.tracking.contracts import (
    ImportConfirmRequest,
    ImportPreviewRequest,
    ManualTrackingRecordCreateRequest,
    PortalObservationStatus,
    PortalStatusCheckRequest,
)
from app.recruitment.applications.tracking.errors import EmergencyStopActiveError
from app.recruitment.applications.tracking.service import application_tracking_service
from app.security.authorization.emergency import get_emergency_stop_controller


class _PortalStatusHandler(BaseHTTPRequestHandler):
    routes_map = {}

    def do_GET(self):
        spec = self.routes_map.get(self.path, {"code": 404, "headers": {}, "body": "Not Found", "ctype": "text/plain"})
        self.send_response(spec["code"])
        self.send_header("Content-Type", spec.get("ctype", "text/html"))
        for hk, hv in spec.get("headers", {}).items():
            self.send_header(hk, hv)
        self.end_headers()
        self.wfile.write(spec["body"].encode("utf-8"))

    def log_message(self, format, *args):
        return


def _start_local_portal_server(routes_map: dict):
    class _BoundHandler(_PortalStatusHandler):
        pass

    _BoundHandler.routes_map = routes_map
    srv = HTTPServer(("127.0.0.1", 0), _BoundHandler)
    t = Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


@pytest.mark.asyncio
async def test_live_local_http_portal_monitoring_boundaries_and_rate_limits():
    uid = uuid4().hex[:8]
    profile_id = f"prof_portal_{uid}"
    routes = {
        "/status/review": {
            "code": 200,
            "ctype": "application/json",
            "body": json.dumps({"status_label": "Interview Invited"}),
        },
        "/status/auth": {
            "code": 401,
            "ctype": "text/html",
            "body": "<html><body>Please sign in to view your application status.</body></html>",
        },
        "/status/captcha": {
            "code": 200,
            "ctype": "text/html",
            "body": "<html><body>Please verify you are human - CAPTCHA required.</body></html>",
        },
        "/status/429": {
            "code": 429,
            "headers": {"Retry-After": "120"},
            "ctype": "text/plain",
            "body": "Rate limit exceeded",
        },
    }
    srv = _start_local_portal_server(routes)
    base_url = f"http://127.0.0.1:{srv.server_port}"

    try:
        r_ok = await application_tracking_service.create_manual_record(
            ManualTrackingRecordCreateRequest(
                applicant_profile_id=profile_id,
                employer_name="Live ATS Corp",
                job_title="Robotics Software Engineer",
                portal_id=f"greenhouse_{uid}",
                portal_origin=f"{base_url}/status/review",
            )
        )
        r_auth = await application_tracking_service.create_manual_record(
            ManualTrackingRecordCreateRequest(
                applicant_profile_id=profile_id,
                employer_name="Locked Portal Inc",
                job_title="Security Engineer",
                portal_id=f"workday_{uid}",
                portal_origin=f"{base_url}/status/auth",
            )
        )
        r_cap = await application_tracking_service.create_manual_record(
            ManualTrackingRecordCreateRequest(
                applicant_profile_id=profile_id,
                employer_name="Gatekeeper LLC",
                job_title="Site Reliability Engineer",
                portal_id=f"lever_{uid}",
                portal_origin=f"{base_url}/status/captcha",
            )
        )
        r_429 = await application_tracking_service.create_manual_record(
            ManualTrackingRecordCreateRequest(
                applicant_profile_id=profile_id,
                employer_name="Throttled ATS",
                job_title="Staff Go Engineer",
                portal_id=f"ashby_{uid}",
                portal_origin=f"{base_url}/status/429",
            )
        )

        res = await application_tracking_service.check_portal_statuses(
            PortalStatusCheckRequest(tracking_record_ids=[r_ok.id, r_auth.id, r_cap.id, r_429.id]),
            applicant_profile_id=profile_id,
        )
        assert res["checked_count"] == 4
        assert res["updated_count"] == 1
        assert res["blocked_count"] == 2
        assert res["rate_limited_count"] == 1

        detail_ok = await application_tracking_service.get_record_detail(r_ok.id)
        assert detail_ok.record.employer_stage == "interview_invited"
        assert detail_ok.record.provenance_status == "externally_verified"

        # Subsequent check against the 429 portal honors stored Retry-After cooldown immediately!
        res_rl = await application_tracking_service.check_portal_statuses(
            PortalStatusCheckRequest(tracking_record_ids=[r_429.id]),
            applicant_profile_id=profile_id,
        )
        assert res_rl["rate_limited_count"] == 1
        assert res_rl["observations"][0]["observation_status"] == PortalObservationStatus.RATE_LIMITED_429.value

        # Attention queue contains blocked auth & captcha items
        att = await application_tracking_service.list_attention_items(status="open", applicant_profile_id=profile_id)
        blocked_titles = " ".join(a["title"] for a in att)
        assert "auth_required" in blocked_titles or "captcha_required" in blocked_titles

        # Emergency Stop blocks portal checks cleanly
        em = get_emergency_stop_controller()
        await em.activate_emergency_stop("test_runner", "Stage 35 emergency test")
        try:
            with pytest.raises(EmergencyStopActiveError):
                await application_tracking_service.check_portal_statuses(
                    PortalStatusCheckRequest(tracking_record_ids=[r_ok.id])
                )
        finally:
            await em.clear_emergency_stop("test_runner")
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.mark.asyncio
async def test_csv_and_json_import_preview_validation_and_duplicate_skip():
    uid = uuid4().hex[:8]
    profile_id = f"prof_imp_{uid}"

    # Pre-seed an existing record so import detects duplicate accurately
    await application_tracking_service.create_manual_record(
        ManualTrackingRecordCreateRequest(
            applicant_profile_id=profile_id,
            employer_name="Existing Co",
            job_title="Senior Python Dev",
        )
    )

    csv_content = (
        "employer_name,job_title,status,submitted_at\n"
        "Existing Co,Senior Python Dev,Submitted,2026-03-01\n"
        "New Valid Co,AI Systems Engineer,Interview Invited,2026-03-05\n"
        ",Missing Employer,Submitted,2026-03-02\n"
        "Bad Date Co,Backend Engineer,Under Review,not-a-valid-date\n"
    )
    prev = await application_tracking_service.preview_import(
        ImportPreviewRequest(applicant_profile_id=profile_id, source_format="csv", content=csv_content)
    )
    assert prev["total_rows"] == 4
    assert prev["valid_rows"] == 1
    assert prev["duplicate_rows"] == 1
    assert prev["invalid_rows"] == 2

    conf = await application_tracking_service.confirm_import(prev["batch_id"], ImportConfirmRequest())
    assert conf["imported_count"] == 1

    # Re-confirming same batch is strictly idempotent (zero duplicate rows added)
    conf2 = await application_tracking_service.confirm_import(prev["batch_id"], ImportConfirmRequest())
    assert conf2.get("already_confirmed") is True

    # JSON import with unrecognized status produces warning without guessing rejection
    json_content = json.dumps(
        [
            {
                "employer_name": f"Json Org {uid}",
                "job_title": "Kernel Architect",
                "status": "Mystic Portal Limbo State",
                "applied_date": "2026-03-10",
            }
        ]
    )
    jprev = await application_tracking_service.preview_import(
        ImportPreviewRequest(applicant_profile_id=profile_id, source_format="json", content=json_content)
    )
    assert jprev["valid_rows"] == 1
    assert len(jprev["rows"][0]["warnings"]) == 1
    jconf = await application_tracking_service.confirm_import(jprev["batch_id"], ImportConfirmRequest())
    assert jconf["imported_count"] == 1
