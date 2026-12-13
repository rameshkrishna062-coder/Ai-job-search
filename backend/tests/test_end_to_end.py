from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
import httpx
from openpyxl import load_workbook
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings
from app.connectors.cutshort_connector import parse_cutshort_alert_html
from app.connectors.foundit_connector import parse_foundit_alert_html
from app.connectors.glassdoor_connector import parse_glassdoor_alert_html
from app.connectors.hirist_connector import parse_hirist_alert_html
from app.connectors.indeed_connector import parse_indeed_alert_html
from app.connectors.instahyre_connector import parse_instahyre_alert_html
from app.connectors.linkedin_connector import parse_linkedin_alert_email_html
from app.connectors.linkedin_post_discovery import classify_poster_role
from app.connectors.naukri_connector import parse_naukri_alert_html
from app.connectors.wellfound_connector import parse_wellfound_alert_html
from app.database import Base, ensure_schema_columns, get_db
from app.main import app
from app.models import CandidateProfile, PortalConnection
from app.services.auth_service import hash_password
from app.services.discovery_runner import ACTIVATION_PHRASE, ingest_raw_jobs, set_setting
from app.services.excel_sync import WORKSHEET_NAMES, sync_excel_workbook
from app.services.firecrawl_service import (
    get_firecrawl_summary,
    is_restricted_portal_url,
    monitor_tracked_urls_with_firecrawl,
    run_firecrawl_search_and_extract,
)
from app.services.gmail_service import send_approved_gmail
from app.services.location_filter import evaluate_location
from app.services.portal_connections import (
    decrypt_token_payload,
    disconnect_linkedin,
    ensure_portal_connections,
    finish_linkedin_oauth,
    serialize_portal_connection,
    start_linkedin_oauth,
)
from app.services.profile_service import ensure_default_profiles, get_resume_bytes_and_name, save_uploaded_resume


@pytest.fixture()
def test_client(tmp_path, monkeypatch):
    db_path = tmp_path / "test_jobs.db"
    xlsx_path = tmp_path / "Ramesh_AI_Job_Tracker.xlsx"
    resumes_dir = tmp_path / "resumes"
    resumes_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(settings, "excel_workbook_path", str(xlsx_path))
    monkeypatch.setattr(settings, "resume_dir", str(resumes_dir))
    monkeypatch.setattr(settings, "public_discovery_only", True)
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "firecrawl_api_key", "")
    monkeypatch.setattr(settings, "linkedin_client_id", "")
    monkeypatch.setattr(settings, "linkedin_client_secret", "")

    test_engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)
    ensure_schema_columns(test_engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestingSession() as db:
        ensure_default_profiles(db)
        ensure_portal_connections(db)
        set_setting(db, "system_mode", "standby")
        set_setting(db, "explicitly_approved", "false")
        set_setting(db, "monitoring_paused", "true")
        set_setting(db, "cloud_deployment_verified", "false")
        sync_excel_workbook(db)

    with TestClient(app) as client:
        yield client, TestingSession, xlsx_path

    app.dependency_overrides.clear()


def test_standby_mode_and_master_control_gates(test_client):
    client, _, _ = test_client
    health = client.get("/api/health").json()
    assert health["system_mode"] == "standby"
    assert health["scheduler_running"] is False
    assert health["total_job_sources"] == 11

    mc = client.get("/api/system/master-control").json()
    assert mc["status_banner"] == "STANDBY – AUTOMATION NOT STARTED"
    assert mc["can_activate"] is False

    assert client.post("/api/discovery/run").status_code == 409
    assert client.post("/api/system/activate", json={"confirmation_phrase": ACTIVATION_PHRASE}).status_code == 400


def test_strict_location_filtering():
    assert evaluate_location("Bengaluru, Karnataka").normalized_city == "Bangalore"
    assert evaluate_location("Chennai, Tamil Nadu").normalized_city == "Chennai"
    assert evaluate_location("Mumbai, Maharashtra").allowed is False
    assert evaluate_location("Remote").allowed is False
    remote_chn = evaluate_location("Remote", "Open to candidates based in Chennai.")
    assert remote_chn.allowed is True and remote_chn.normalized_city == "Chennai"


def test_mock_alert_parsers_ten_sources():
    assert len(parse_linkedin_alert_email_html("A", '<a href="https://www.linkedin.com/comm/jobs/view/123">UI/UX Designer</a>')) == 1
    assert len(parse_naukri_alert_html("A", '<a href="https://www.naukri.com/job-listings-ui-ux-designer-1">UI/UX Designer</a>')) == 1
    assert len(parse_foundit_alert_html("A", '<a href="https://www.foundit.in/job/product-designer-2">Product Designer</a>')) == 1
    assert len(parse_indeed_alert_html("A", '<a href="https://in.indeed.com/viewjob?jk=3">UX Designer</a>')) == 1
    assert len(parse_instahyre_alert_html("A", '<a href="https://www.instahyre.com/job-4-ui-ux-designer">UI/UX Designer</a>')) == 1
    assert len(parse_cutshort_alert_html("A", '<a href="https://cutshort.io/job/product-designer-5">Product Designer</a>')) == 1
    assert len(parse_wellfound_alert_html("A", '<a href="https://wellfound.com/jobs/6-ui-ux-designer">UI/UX Designer</a>')) == 1
    assert len(parse_hirist_alert_html("A", '<a href="https://www.hirist.tech/j/ux-designer-7">UX Designer</a>')) == 1
    assert len(parse_glassdoor_alert_html("A", '<a href="https://www.glassdoor.co.in/job-listing/product-designer-8">Product Designer</a>')) == 1


def test_linkedin_post_discovery_poster_classification_and_dm_approval(test_client, monkeypatch):
    client, _, xlsx_path = test_client
    monkeypatch.setattr(settings, "public_discovery_only", False)

    # Role classification never assumes post author is hiring manager
    assert classify_poster_role(poster_profile_url="https://linkedin.com/in/jane", poster_designation="", post_text="Sharing an opening at Acme") == "Post Author"
    assert classify_poster_role(poster_profile_url="https://linkedin.com/in/rec", poster_designation="Senior Talent Acquisition Partner", post_text="We are hiring") == "Recruiter"
    assert classify_poster_role(poster_profile_url="https://linkedin.com/in/hm", poster_designation="Design Lead", post_text="I am the hiring manager looking to hire for my team") == "Hiring Manager"
    assert classify_poster_role(poster_profile_url="https://linkedin.com/company/acme", poster_designation="", post_text="Hiring") == "Company Page"

    # Import mock LinkedIn Job Post in Chennai
    post_res = client.post(
        "/api/linkedin-posts/import",
        json={
            "post_url": "https://www.linkedin.com/posts/priya-sharma-ux_hiring-chennai-123",
            "title": "UI/UX Product Designer",
            "company": "MockSaaS Chennai",
            "location": "Chennai, Tamil Nadu",
            "description": "We are hiring a UI/UX Product Designer (3+ years, Figma, SaaS dashboards) in Chennai.",
            "poster_name": "Priya Sharma",
            "poster_profile_url": "https://www.linkedin.com/in/priya-sharma-hr-mock/",
            "poster_designation": "Talent Acquisition Lead",
            "post_date": "2026-12-10",
        },
    )
    assert post_res.status_code == 200
    job_id = post_res.json()["ingested_ids"][0]

    posts = client.get("/api/linkedin-posts").json()
    assert len(posts) == 1
    assert posts[0]["poster_role_type"] == "Recruiter"
    assert posts[0]["poster_profile_id"] == "priya-sharma-hr-mock"

    # Prepare DM & check separate DM approval requirement
    client.post(f"/api/jobs/{job_id}/prepare")
    dms = client.get("/api/linkedin-dms").json()
    assert len(dms) == 1
    assert dms[0]["approval_status"] == "pending"

    app_dm = client.post(f"/api/linkedin-dms/{job_id}/approve").json()
    assert app_dm["approval_status"] == "approved"
    assert client.post(f"/api/linkedin-dms/{job_id}/send").status_code == 409  # Blocked in Standby

    # Portal connections check
    conns = client.get("/api/connections").json()
    assert {c["portal_code"] for c in conns} == {"linkedin", "naukri", "company_careers"}
    nk = client.post("/api/connections/naukri", json={"account_label": "Ramesh Mock Naukri"}).json()
    assert nk["portal_code"] == "naukri"

    # Verify all 10 Excel worksheets
    wb = load_workbook(xlsx_path, data_only=False)
    assert wb.sheetnames == WORKSHEET_NAMES
    assert len(WORKSHEET_NAMES) == 10
    assert wb["LinkedIn Public Jobs"]["C2"].value == "UI/UX Product Designer"


def test_individual_application_approval_and_confirmation_gate(test_client, monkeypatch):
    client, _, _ = test_client
    monkeypatch.setattr(settings, "public_discovery_only", False)

    res = client.post(
        "/api/jobs/import-manual",
        json={
            "source": "Company Careers",
            "title": "Product Designer",
            "company": "MockPay Bengaluru",
            "location": "Bengaluru, Karnataka",
            "original_url": "https://boards.greenhouse.io/mockpay/jobs/999",
            "description": "3+ years Product Designer with Figma and Framer in Bengaluru.",
        },
    )
    job_id = res.json()["ingested_ids"][0]

    # Dry-run execute blocked before individual approval
    assert client.post(f"/api/applications/{job_id}/execute?dry_run=true").status_code == 409
    assert client.post(f"/api/applications/{job_id}/confirm-submission", json={"confirmation_ref": "REF-1"}).status_code == 400

    # Approve individual job -> dry-run execution -> confirm submission with reference
    assert client.post(f"/api/applications/{job_id}/decision", json={"decision": "approve"}).status_code == 200
    exec_res = client.post(f"/api/applications/{job_id}/execute?dry_run=true").json()
    assert exec_res["status"] == "ready_for_confirmed_submit"

    conf = client.post(
        f"/api/applications/{job_id}/confirm-submission",
        json={"confirmation_ref": "GH-CONF-999"},
    ).json()
    assert conf["status"] == "Application Submitted"
    assert conf["application"]["external_confirmation_ref"] == "GH-CONF-999"

    with pytest.raises(PermissionError):
        send_approved_gmail(to_email="hr@mock.example", subject="Test", body="Test", approval_confirmed=False)


def test_cloud_auth_and_db_resume_excel_persistence(test_client, monkeypatch):
    client, TestingSession, _ = test_client

    # Enable production authentication
    pw_hash = hash_password("StrongTestPass!2026")
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "dashboard_admin_email", "rameshkrishna062@gmail.com")
    monkeypatch.setattr(settings, "dashboard_password_hash", pw_hash)
    monkeypatch.setattr(settings, "auth_secret_key", "test-hmac-secret-key-0123456789abcdef")

    # Protected routes MUST reject unauthenticated requests
    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/excel/download").status_code == 401
    assert client.get("/api/auth/status").json()["authenticated"] is False

    # Wrong password rejected
    assert client.post("/api/auth/login", json={"email": "rameshkrishna062@gmail.com", "password": "wrong"}).status_code == 401

    # Valid login sets session cookie + returns token
    login = client.post("/api/auth/login", json={"email": "rameshkrishna062@gmail.com", "password": "StrongTestPass!2026"})
    assert login.status_code == 200
    assert client.get("/api/auth/status").json()["authenticated"] is True
    assert client.get("/api/overview").status_code == 200

    # Excel download streams valid 21-sheet workbook directly from DB
    dl = client.get("/api/excel/download")
    assert dl.status_code == 200
    wb = load_workbook(BytesIO(dl.content), data_only=False)
    assert wb.sheetnames == WORKSHEET_NAMES

    # Uploaded resume persists inside DB even if ephemeral local file is deleted
    with TestingSession() as db:
        prof = save_uploaded_resume(db, "PROFILE_01", "mock_resume.txt", b"Ramesh Krishna UI/UX Portfolio Figma")
        Path(prof.resume_path).unlink(missing_ok=True)
        reloaded = db.query(CandidateProfile).filter(CandidateProfile.profile_code == "PROFILE_01").first()
        raw_bytes, fname = get_resume_bytes_and_name(reloaded)
        assert raw_bytes == b"Ramesh Krishna UI/UX Portfolio Figma"
        assert fname == "PROFILE_01_mock_resume.txt"

    # Logout clears session
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/overview").status_code == 401


@pytest.mark.anyio
async def test_firecrawl_mock_discovery_dedup_monitoring_and_standby(test_client):
    client, TestingSession, xlsx_path = test_client

    # Standby gate blocks live Firecrawl monitor endpoint
    assert client.post("/api/firecrawl/monitor").status_code == 409

    # Restricted URLs must never be accessed
    restricted, _ = is_restricted_portal_url("https://www.linkedin.com/in/some-private-user/")
    assert restricted is True

    # Mock Firecrawl v2 HTTP endpoints (/v2/search, /v2/map, /v2/scrape, changeTracking)
    def mock_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = json.loads(request.content.decode("utf-8")) if request.content else {}
        if path.endswith("/search"):
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "creditsUsed": 2,
                    "data": [
                        {
                            "url": "https://boards.greenhouse.io/mockfintech/jobs/444",
                            "title": "AI Product Designer - MockFinTech",
                            "markdown": "Looking for AI Product Designer (3+ years, Figma, Framer) in Bengaluru. Salary ₹7.5 LPA.",
                        }
                    ],
                },
            )
        if path.endswith("/map"):
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "creditsUsed": 1,
                    "links": ["https://jobs.lever.co/mockcloud/ui-ux-designer-555"],
                },
            )
        if path.endswith("/scrape"):
            formats = body.get("formats") or []
            if "changeTracking" in formats:
                status = "removed" if "444" in body.get("url", "") else "changed"
                return httpx.Response(
                    200,
                    json={
                        "success": True,
                        "creditsUsed": 1,
                        "data": {"markdown": "Updated", "changeTracking": {"changeStatus": status}},
                    },
                )
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "creditsUsed": 5,
                    "data": {
                        "markdown": "Senior UI/UX Designer in Chennai with 3+ years Figma experience.",
                        "json": {
                            "job_title": "UI/UX Designer",
                            "company_name": "MockCloud Chennai",
                            "company_website": "https://mockcloud.example",
                            "job_description": "Design SaaS dashboards and mobile apps in Figma in Chennai.",
                            "required_skills": ["Figma", "SaaS", "Prototyping"],
                            "required_experience": "3+ years",
                            "location": "Chennai, Tamil Nadu",
                            "work_arrangement": "Hybrid",
                            "salary_range": "₹7 LPA",
                            "posted_date": "2026-12-10",
                            "application_url": "https://jobs.lever.co/mockcloud/ui-ux-designer-555/apply",
                        },
                    },
                },
            )
        return httpx.Response(404, json={"error": "Not mocked"})

    transport = httpx.MockTransport(mock_handler)

    with TestingSession() as db:
        fc_res = await run_firecrawl_search_and_extract(
            db,
            queries=["UI/UX Designer Bangalore"],
            map_urls=["https://jobs.lever.co/mockcloud", "https://www.linkedin.com/in/blocked/"],
            mock_transport=transport,
        )
        assert fc_res["credits_used"] == 8
        assert len(fc_res["items"]) == 2

        stats = ingest_raw_jobs(db, fc_res["items"], auto_analyze=True, auto_prepare_above_score=80)
        assert stats["new_jobs"] == 2

        # Duplicate check via same application URL even with altered title
        dup_item = fc_res["items"][1]
        dup_item.title = "UI/UX Designer (Re-posted)"
        dup_stats = ingest_raw_jobs(db, [dup_item], auto_analyze=True)
        assert dup_stats["duplicates_skipped"] == 1

        # Change tracking monitor marks job 444 as removed/expired
        mon_res = await monitor_tracked_urls_with_firecrawl(
            db,
            urls=[
                "https://boards.greenhouse.io/mockfintech/jobs/444",
                "https://www.linkedin.com/in/private-profile/",
            ],
            mock_transport=transport,
        )
        assert mon_res["expired_detected"] == 1
        assert mon_res["credits_used"] == 1

        summary = get_firecrawl_summary(db)
        assert summary["discovered_jobs_count"] == 2
        assert summary["total_credits_used"] == 9
        assert summary["successful_requests"] >= 4

        sync_excel_workbook(db)
        wb = load_workbook(xlsx_path, data_only=False)
        assert "Company Career Jobs" in wb.sheetnames
        assert wb["Company Career Jobs"]["A2"].value is not None
        assert wb["Duplicate Jobs"]["B2"].value is not None


@pytest.mark.anyio
async def test_linkedin_encrypted_oauth_permissions_expiry_and_naukri_handoff(test_client, monkeypatch):
    client, TestingSession, _ = test_client
    monkeypatch.setattr(settings, "public_discovery_only", False)
    monkeypatch.setattr(settings, "linkedin_client_id", "mock-li-client-id")
    monkeypatch.setattr(settings, "linkedin_client_secret", "mock-li-client-secret")

    # Initial statuses
    conns = {c["portal_code"]: c for c in client.get("/api/connections").json()}
    assert conns["linkedin"]["connection_status"] == "Not Connected"
    assert conns["naukri"]["connection_status"] == "Not Connected"

    # Start official OAuth -> sets Connecting + generates single-use CSRF state
    start = client.get("/api/connections/linkedin/oauth/start")
    assert start.status_code == 200
    auth_url = start.json()["auth_url"]
    state = parse_qs(urlparse(auth_url).query)["state"][0]
    conns = {c["portal_code"]: c for c in client.get("/api/connections").json()}
    assert conns["linkedin"]["connection_status"] == "Connecting"

    def li_mock_handler(request: httpx.Request) -> httpx.Response:
        if "accessToken" in request.url.path:
            return httpx.Response(
                200,
                json={
                    "access_token": "mock-secret-li-access-token-xyz",
                    "expires_in": 3600,
                    "scope": "openid profile email",
                },
            )
        if "userinfo" in request.url.path:
            return httpx.Response(
                200,
                json={"name": "Ramesh Krishna (Mock)", "email": "rameshkrishna062@gmail.com"},
            )
        if "revoke" in request.url.path:
            return httpx.Response(200, json={"revoked": True})
        return httpx.Response(404)

    li_transport = httpx.MockTransport(li_mock_handler)

    with TestingSession() as db:
        # Mock OAuth callback succeeds -> Permission Restricted (messaging & job discovery stay Restricted!)
        res = await finish_linkedin_oauth(db, state=state, code="mock-code-123", mock_transport=li_transport)
        assert res["connection_status"] == "Permission Restricted"
        assert res["account_label"] == "Ramesh Krishna (Mock)"
        assert res["account_email"] == "rameshkrishna062@gmail.com"
        assert res["dm_sending_permitted"] is False
        assert res["permission_details"]["linkedin_account_authentication"] == "Granted"
        assert res["permission_details"]["linkedin_messaging"] == "Restricted"
        assert res["permission_details"]["public_job_post_discovery"] == "Restricted"

        # Verify token is encrypted at rest (no plaintext token stored)
        row = db.query(PortalConnection).filter(PortalConnection.portal_code == "linkedin").first()
        assert row.encrypted_token_blob is not None
        assert "mock-secret-li-access-token-xyz" not in row.encrypted_token_blob
        assert decrypt_token_payload(row.encrypted_token_blob)["access_token"] == "mock-secret-li-access-token-xyz"

        # Token expiry triggers Reconnection Required
        row.token_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
        exp_info = serialize_portal_connection(row, db)
        assert exp_info["connection_status"] == "Reconnection Required"
        assert exp_info["reconnection_required"] is True

        # Single-use state replay rejected -> Connection Error
        with pytest.raises(ValueError):
            await finish_linkedin_oauth(db, state=state, code="mock-code-123", mock_transport=li_transport)
        db.refresh(row)
        assert row.connection_status == "Connection Error"

        # Disconnect revokes & clears encrypted token
        disc = await disconnect_linkedin(db, mock_transport=li_transport)
        assert disc["connection_status"] == "Disconnected"
        assert disc["token_present"] is False

    # Naukri user-controlled browser handoff (never stores passwords)
    handoff = client.post("/api/connections/naukri/handoff").json()
    assert handoff["login_url"] == "https://www.naukri.com/nlogin/login"
    assert handoff["connection"]["connection_status"] == "Connecting"

    nk_conf = client.post(
        "/api/connections/naukri",
        json={"account_label": "Ramesh Naukri (Mock)", "account_email": "rameshkrishna062@gmail.com"},
    ).json()
    assert nk_conf["connection_status"] == "Permission Restricted"
    assert nk_conf["account_email"] == "rameshkrishna062@gmail.com"

    nk_disc = client.post("/api/connections/naukri/disconnect").json()
    assert nk_disc["connection_status"] == "Disconnected"


@pytest.mark.anyio
async def test_cloud_24x7_separated_gates_oauth_redirects_and_worker(test_client, monkeypatch):
    client, TestingSession, _ = test_client

    # 1. All 9 component statuses must be exposed separately in Standby
    mon = client.get("/api/monitoring/status").json()
    comp_ids = {c["id"] for c in mon["component_statuses"]}
    assert comp_ids == {
        "dashboard_hosting",
        "backend_health",
        "cloud_scheduler",
        "job_discovery_worker",
        "gemini_api",
        "firecrawl_api",
        "gmail_connection",
        "linkedin_connection",
        "naukri_connection",
    }
    assert mon["cloud_24x7_active"] is False

    # 2. Separated module activation gates:
    # Configuring ONLY Gemini unlocks Job Discovery without requiring Gmail/LinkedIn/Naukri!
    assert client.put("/api/settings", json={"gemini_api_key": "mock-gemini-key"}).status_code == 200
    mc = client.get("/api/system/master-control").json()
    mods = mc["readiness"]["module_activations"]
    assert mods["job_discovery"]["ready"] is True
    assert mods["gmail"]["ready"] is False
    assert mods["linkedin"]["ready"] is False
    assert mods["naukri"]["ready"] is False
    assert mc["can_activate"] is True
    assert mc["cloud_24x7_active"] is False

    # Also disabling AI matching lets Job Discovery activate even without Gemini key
    with TestingSession() as db:
        set_setting(db, "gemini_api_key", "")
    assert client.put("/api/settings", json={"ai_matching_enabled": False}).status_code == 200
    mc_no_ai = client.get("/api/system/master-control").json()
    assert mc_no_ai["readiness"]["module_activations"]["job_discovery"]["ready"] is True

    # 3. Cloud Scheduler tick & worker are strictly blocked in STANDBY MODE
    assert client.post("/api/monitoring/cloud-tick", headers={"X-Scheduler-Secret": settings.cloud_scheduler_secret}).status_code == 409

    # 4. Separate OAuth redirect URIs for Local Dev vs Production HTTPS Cloud Run
    assert settings.effective_gmail_redirect_uri == "http://localhost:8000/api/gmail/oauth/callback"
    assert settings.effective_linkedin_redirect_uri == "http://localhost:8000/api/connections/linkedin/oauth/callback"

    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "monitoring_mode", "cloud")
    monkeypatch.setattr(settings, "public_base_url", "https://ramesh-job-automation-cloud.a.run.app")
    monkeypatch.setattr(settings, "dashboard_password_hash", hash_password("CloudProdPass!2026"))
    monkeypatch.setattr(settings, "auth_secret_key", "prod-test-hmac-secret-0123456789abcdef")
    assert settings.effective_gmail_redirect_uri == "https://ramesh-job-automation-cloud.a.run.app/api/gmail/oauth/callback"
    assert settings.effective_linkedin_redirect_uri == "https://ramesh-job-automation-cloud.a.run.app/api/connections/linkedin/oauth/callback"

    # Fail-closed auth enforced in production
    assert client.post("/api/system/activate", json={"confirmation_phrase": ACTIVATION_PHRASE}).status_code == 401
    login = client.post("/api/auth/login", json={"email": "rameshkrishna062@gmail.com", "password": "CloudProdPass!2026"})
    assert login.status_code == 200
    auth_hdrs = {"Authorization": f"Bearer {login.json()['token']}"}

    # 5. Activating in production mode does NOT mark 24/7 Cloud Active until real cloud-tick succeeds
    act = client.post("/api/system/activate", json={"confirmation_phrase": ACTIVATION_PHRASE}, headers=auth_hdrs)
    assert act.status_code == 200
    assert act.json()["cloud_24x7_active"] is False

    # 6. Simulate real Cloud Scheduler tick in production with mocked discovery result
    from app.connectors.base import ConnectorResult, RawJobItem
    import app.services.discovery_runner as dr

    async def mock_company_boards(_boards=None):
        return ConnectorResult(
            source="Company Careers",
            status="success",
            raw_count=1,
            message="Mock ATS tick OK",
            jobs=[
                RawJobItem(
                    source="Company Careers",
                    title="Product Designer",
                    company="MockCloudProd",
                    location="Bengaluru",
                    original_url="https://boards.greenhouse.io/mockprod/jobs/101",
                    description="Figma UI/UX Product Designer in Bengaluru.",
                )
            ],
        )

    monkeypatch.setattr(dr, "discover_company_career_jobs", mock_company_boards)
    tick = client.post(
        "/api/monitoring/cloud-tick",
        headers={"X-Scheduler-Secret": settings.cloud_scheduler_secret},
    )
    assert tick.status_code == 200
    assert tick.json()["cloud_24x7_verified"] is True

    mon_after = client.get("/api/monitoring/status", headers=auth_hdrs).json()
    assert mon_after["cloud_24x7_active"] is True
    assert mon_after["worker_status"]["last_trigger"] == "cloud_scheduler"
    assert mon_after["worker_status"]["state"] == "idle"


def test_public_discovery_only_excel_10_sheets_and_outbound_blocks(test_client):
    client, _, _ = test_client

    # 1. Verify Public Discovery + Excel Only mode disables personal OAuth & outbound submit/send (403)
    assert client.get("/api/connections/linkedin/oauth/start").status_code == 403
    assert client.post("/api/connections/naukri/handoff").status_code == 403
    assert client.get("/api/gmail/oauth/start").status_code == 403
    assert client.post("/api/applications/JOB-2026-0001/execute").status_code == 403
    assert client.post("/api/linkedin-dms/JOB-2026-0001/send").status_code == 403
    assert client.post("/api/gmail/drafts/JOB-2026-0001/approve-and-send").status_code == 403

    # 2. Import public listings across LinkedIn, Naukri, Other Portals (Foundit), and Company Careers
    r1 = client.post("/api/jobs/import-manual", json={
        "source": "LinkedIn",
        "title": "UI/UX Designer",
        "company": "MockPublicLI",
        "location": "Bengaluru",
        "original_url": "https://www.linkedin.com/jobs/view/999001",
        "description": "3+ years Figma UI/UX Designer in Bengaluru.",
    })
    assert r1.status_code == 200
    r2 = client.post("/api/jobs/import-manual", json={
        "source": "Naukri",
        "title": "AI Product Designer",
        "company": "MockPublicNaukri",
        "location": "Chennai",
        "original_url": "https://www.naukri.com/job-listings-ai-product-designer-999002",
        "description": "AI Product Designer in Chennai working on SaaS dashboards.",
    })
    assert r2.status_code == 200
    r3 = client.post("/api/jobs/import-manual", json={
        "source": "Foundit",
        "title": "Product Designer",
        "company": "MockPublicFoundit",
        "location": "Bangalore",
        "original_url": "https://www.foundit.in/job/product-designer-999003",
        "description": "Product Designer using Figma and Framer in Bangalore.",
    })
    assert r3.status_code == 200

    # Duplicate URL import should be logged into Duplicate Jobs without adding a 4th job
    r_dup = client.post("/api/jobs/import-manual", json={
        "source": "LinkedIn",
        "title": "UI/UX Designer",
        "company": "MockPublicLI",
        "location": "Bengaluru",
        "original_url": "https://www.linkedin.com/jobs/view/999001",
        "description": "Duplicate check",
    })
    assert r_dup.status_code == 200
    assert r_dup.json()["duplicates_skipped"] == 1
    assert len(client.get("/api/duplicates").json()) == 1

    # 3. Verify 10-sheet Ramesh_AI_Job_Tracker.xlsx download & structure
    info = client.get("/api/excel/info").json()
    assert info["filename"] == "Ramesh_AI_Job_Tracker.xlsx"
    assert info["worksheets"] == [
        "Dashboard",
        "All Jobs",
        "Profile 01 Matches",
        "Profile 02 Matches",
        "LinkedIn Public Jobs",
        "Naukri Public Jobs",
        "Other Job Portals",
        "Company Career Jobs",
        "Duplicate Jobs",
        "Search History",
    ]
    dl = client.get("/api/excel/download")
    assert dl.status_code == 200
    assert "Ramesh_AI_Job_Tracker.xlsx" in dl.headers.get("content-disposition", "")
    wb = load_workbook(BytesIO(dl.content), data_only=False)
    assert wb.sheetnames == info["worksheets"]
    assert wb["LinkedIn Public Jobs"]["C2"].value == "UI/UX Designer"
    assert wb["Naukri Public Jobs"]["C2"].value == "AI Product Designer"
    assert wb["Other Job Portals"]["C2"].value == "Product Designer"
    assert wb["Duplicate Jobs"]["D2"].value == "UI/UX Designer"

    # 4. Verify source accessibility report & that LinkedIn/Naukri/Gmail are NOT required for activation
    mon = client.get("/api/monitoring/status").json()
    assert mon["public_discovery_only"] is True
    assert "Company Careers" in mon["source_accessibility"]
    assert client.get("/api/system/master-control").json()["readiness"]["module_activations"]["gmail"]["ready"] is False

