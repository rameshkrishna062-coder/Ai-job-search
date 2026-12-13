import json
from pathlib import Path
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.connectors.base import ConnectorResult, RawJobItem
from app.connectors.company_careers import discover_company_career_jobs
from app.connectors.cutshort_connector import discover_cutshort_jobs
from app.connectors.firecrawl_connector import discover_firecrawl_jobs
from app.connectors.foundit_connector import discover_foundit_jobs
from app.connectors.glassdoor_connector import discover_glassdoor_jobs
from app.connectors.hirist_connector import discover_hirist_jobs
from app.connectors.indeed_connector import discover_indeed_jobs
from app.connectors.instahyre_connector import discover_instahyre_jobs
from app.connectors.linkedin_connector import discover_linkedin_jobs
from app.connectors.naukri_connector import discover_naukri_jobs
from app.connectors.wellfound_connector import discover_wellfound_jobs
from app.database import engine
from app.models import (
    JOB_SOURCES,
    ApplicationRecord,
    DuplicateJobRecord,
    JobPosting,
    LinkedInJobPost,
    MonitoringLog,
    PortalConnection,
    SystemSetting,
)
from app.services import gmail_service
from app.services.ai_matcher import analyze_job_match, get_active_gemini_key
from app.services.application_prep import prepare_application_package
from app.services.excel_sync import sync_excel_workbook
from app.services.firecrawl_service import get_active_firecrawl_key
from app.services.location_filter import canonicalize_url, compute_dedup_hash, evaluate_location
from app.services.portal_connections import ensure_portal_connections, serialize_portal_connection
from app.services.profile_service import ensure_default_profiles, get_resume_bytes_and_name


ACTIVATION_PHRASE = "YES, I APPROVE. START THE AUTOMATION."

DEFAULT_SOURCE_INTERVALS = {
    "LinkedIn": 45,
    "Naukri": 45,
    "Foundit": 60,
    "Indeed": 60,
    "Instahyre": 60,
    "Cutshort": 60,
    "Wellfound": 60,
    "Hirist": 60,
    "Glassdoor": 60,
    "Company Careers": 30,
    "Firecrawl": 60,
}


class StandbyBlockedError(PermissionError):
    pass


def _next_job_id(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"JOB-{year}-"
    count = db.query(JobPosting).filter(JobPosting.job_id.like(f"{prefix}%")).count()
    seq = count + 1
    while db.query(JobPosting).filter(JobPosting.job_id == f"{prefix}{seq:04d}").first() is not None:
        seq += 1
    return f"{prefix}{seq:04d}"


def _next_post_id(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"POST-{year}-"
    count = db.query(LinkedInJobPost).filter(LinkedInJobPost.post_id.like(f"{prefix}%")).count()
    seq = count + 1
    while db.query(LinkedInJobPost).filter(LinkedInJobPost.post_id == f"{prefix}{seq:04d}").first() is not None:
        seq += 1
    return f"{prefix}{seq:04d}"


def get_setting(db: Session, key: str, default: str = "") -> str:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    return row.value if row else default


def set_setting(db: Session, key: str, value: str, description: str = "") -> None:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not row:
        row = SystemSetting(key=key, value=value, description=description)
        db.add(row)
    else:
        row.value = value
        if description:
            row.description = description
    db.commit()


def is_ai_matching_enabled(db: Session) -> bool:
    return get_setting(db, "ai_matching_enabled", "true").lower() != "false"


def _has_configured_search_sources(db: Session) -> tuple[bool, int]:
    from app.connectors.company_careers import DEFAULT_COMPANY_BOARDS

    boards_raw = get_setting(db, "company_career_boards", "")
    if not boards_raw.strip():
        board_count = len(DEFAULT_COMPANY_BOARDS)
    else:
        try:
            parsed = json.loads(boards_raw)
            board_count = len(parsed) if isinstance(parsed, list) else 0
        except Exception:
            board_count = 0

    feed_keys = (
        "naukri_alert_feed_urls",
        "foundit_alert_feed_urls",
        "indeed_rss_feeds",
        "instahyre_alert_feed_urls",
        "cutshort_alert_feed_urls",
        "wellfound_alert_feed_urls",
        "hirist_alert_feed_urls",
        "glassdoor_alert_feed_urls",
    )
    feed_count = sum(1 for k in feed_keys if get_setting(db, k, "").strip())
    firecrawl_watch = 0
    try:
        fc_urls = json.loads(get_setting(db, "firecrawl_watch_urls", "[]"))
        if isinstance(fc_urls, list):
            firecrawl_watch = len([u for u in fc_urls if str(u).strip()])
    except Exception:
        firecrawl_watch = 0

    total = board_count + feed_count + firecrawl_watch
    return total > 0, total


def is_cloud_24x7_verified(db: Session) -> bool:
    mode = get_setting(db, "system_mode", "standby")
    explicitly_approved = get_setting(db, "explicitly_approved", "false") == "true"
    cloud_verified = get_setting(db, "cloud_deployment_verified", "false") == "true"
    return (
        mode == "active"
        and explicitly_approved
        and cloud_verified
        and settings.is_production
        and settings.public_base_url.startswith("https://")
    )


def get_system_readiness(db: Session) -> dict:
    profiles = {p.profile_code: p for p in ensure_default_profiles(db)}
    conns = {c.portal_code: serialize_portal_connection(c, db) for c in ensure_portal_connections(db)}
    p1 = profiles.get("PROFILE_01")
    p2 = profiles.get("PROFILE_02")
    p1_bytes, _ = get_resume_bytes_and_name(p1)
    p2_bytes, _ = get_resume_bytes_and_name(p2)
    p1_pdf = bool(p1_bytes)
    p2_pdf = bool(p2_bytes)

    ai_enabled = is_ai_matching_enabled(db)
    gemini_ok = bool(get_active_gemini_key(db))
    gmail_info = gmail_service.get_gmail_status(db)
    gmail_ok = bool(gmail_info.get("connected"))
    excel_ok = True  # Dynamically built from central DB on every sync/download
    cloud_ok = is_cloud_24x7_verified(db)
    sources_ok, source_config_count = _has_configured_search_sources(db)

    li_conn = conns.get("linkedin", {})
    li_status = li_conn.get("connection_status", "Not Connected")
    li_perms = li_conn.get("permission_details") or {}
    li_auth_ok = li_perms.get("linkedin_account_authentication") == "Granted" and li_status in (
        "Connected",
        "Permission Restricted",
    )
    li_full_ok = bool(li_conn.get("dm_sending_permitted")) and li_status == "Connected"

    nk_conn = conns.get("naukri", {})
    nk_status = nk_conn.get("connection_status", "Not Connected")
    nk_ok = nk_status in ("Connected", "Permission Restricted")

    # 1. Job Discovery Activation (strictly independent of Gmail, LinkedIn, and Naukri)
    discovery_checks = [
        {"id": "database", "label": f"Persistent database initialized ({engine.dialect.name})", "passed": True, "required": True},
        {"id": "search_sources", "label": f"Permitted search sources configured ({source_config_count} targets)", "passed": sources_ok, "required": True},
        {
            "id": "gemini_ai",
            "label": "Gemini AI API key configured" if ai_enabled else "Gemini AI matching disabled (keyword rubric mode)",
            "passed": (gemini_ok if ai_enabled else True),
            "required": ai_enabled,
        },
    ]
    discovery_ready = all(c["passed"] for c in discovery_checks if c["required"])

    # 2. Gmail Activation (disabled in Public Discovery + Excel Only Phase)
    if settings.public_discovery_only:
        gmail_checks = [{"id": "gmail_disabled", "label": "Gmail & recruiter email outreach disabled for this phase", "passed": True, "required": False}]
        gmail_ready = False
        linkedin_checks = [{"id": "linkedin_disabled", "label": "Personal LinkedIn OAuth & DMs disabled (public job discovery only)", "passed": True, "required": False}]
        linkedin_ready = False
        naukri_checks = [{"id": "naukri_disabled", "label": "Personal Naukri login disabled (public job discovery only)", "passed": True, "required": False}]
        naukri_ready = False
        app_checks = [{"id": "apply_disabled", "label": "Auto-applications disabled (discover, analyse & export to Excel only)", "passed": True, "required": False}]
        app_ready = False
    else:
        gmail_checks = [
            {"id": "gmail_secrets", "label": "Gmail OAuth client credentials provided (server-side)", "passed": bool(gmail_info.get("client_secrets_present")), "required": True},
            {"id": "gmail_oauth", "label": "Gmail OAuth2 account authorized & token persisted", "passed": gmail_ok, "required": True},
        ]
        gmail_ready = all(c["passed"] for c in gmail_checks)

        linkedin_checks = [
            {"id": "linkedin_app", "label": "LinkedIn Developer OAuth Client ID & Secret set", "passed": bool(li_conn.get("oauth_configured")), "required": True},
            {"id": "linkedin_auth", "label": "LinkedIn OAuth 2.0 account connected", "passed": li_auth_ok, "required": True},
            {"id": "linkedin_perms", "label": "Approved partner messaging / jobs permissions", "passed": li_full_ok, "required": False},
        ]
        linkedin_ready = li_auth_ok

        naukri_checks = [
            {"id": "naukri_conn", "label": "Verified browser handoff or permitted Naukri connection", "passed": nk_ok, "required": True},
        ]
        naukri_ready = nk_ok

        approved_apps_count = db.query(ApplicationRecord).filter(ApplicationRecord.approval_status == "approved").count()
        app_checks = [
            {"id": "profile_01_pdf", "label": "Profile 01 (UI/UX Product Designer) PDF persisted in DB", "passed": p1_pdf, "required": True},
            {"id": "profile_02_pdf", "label": "Profile 02 (AI Product Designer) PDF persisted in DB", "passed": p2_pdf, "required": True},
            {"id": "individual_approval", "label": f"Individual per-job approval gate enforced ({approved_apps_count} approved)", "passed": True, "required": True},
        ]
        app_ready = p1_pdf and p2_pdf

    module_activations = {
        "job_discovery": {
            "title": "Public Job Discovery Activation",
            "ready": discovery_ready,
            "status": "Ready for Activation" if discovery_ready else "Configuration Required",
            "requires_text": "Public search sources + Gemini AI (independent of LinkedIn/Naukri/Gmail)",
            "checks": discovery_checks,
            "missing_items": [c["label"] for c in discovery_checks if not c["passed"] and c["required"]],
        },
        "gmail": {
            "title": "Gmail Outreach",
            "ready": gmail_ready,
            "status": "Disabled (Discovery-Only Phase)" if settings.public_discovery_only else ("Active & Authorised" if gmail_ready else "Gmail OAuth Required"),
            "requires_text": "Not required for Public Job Discovery + Excel export" if settings.public_discovery_only else "Gmail OAuth 2.0 credentials + consent",
            "checks": gmail_checks,
            "missing_items": [] if settings.public_discovery_only else [c["label"] for c in gmail_checks if not c["passed"] and c["required"]],
        },
        "linkedin": {
            "title": "Personal LinkedIn Account",
            "ready": linkedin_ready,
            "status": (
                "Disabled (Public Listings Only)"
                if settings.public_discovery_only
                else (
                    "Full Permissions Granted"
                    if li_full_ok
                    else ("Identity Connected (DM/Jobs Restricted)" if li_auth_ok else "LinkedIn OAuth Required")
                )
            ),
            "requires_text": "Public LinkedIn job pages discovered without personal login" if settings.public_discovery_only else "Official LinkedIn OAuth 2.0 + approved scope permissions",
            "checks": linkedin_checks,
            "missing_items": [] if settings.public_discovery_only else [c["label"] for c in linkedin_checks if not c["passed"]],
        },
        "naukri": {
            "title": "Personal Naukri Account",
            "ready": naukri_ready,
            "status": "Disabled (Public Listings Only)" if settings.public_discovery_only else (f"Permitted ({nk_status})" if nk_ok else "Account Handoff Required"),
            "requires_text": "Public Naukri job listings discovered without login" if settings.public_discovery_only else "Verified user-controlled Naukri browser session or permitted token",
            "checks": naukri_checks,
            "missing_items": [] if settings.public_discovery_only else [c["label"] for c in naukri_checks if not c["passed"]],
        },
        "application_automation": {
            "title": "Application Submission",
            "ready": app_ready,
            "status": "Disabled (Discover & Export Only)" if settings.public_discovery_only else ("Per-Job Approval Gate Ready" if app_ready else "Resume PDFs Required"),
            "requires_text": "Disabled in Public Job Discovery + Excel Only phase" if settings.public_discovery_only else "Resume PDFs + explicit approval for each individual job",
            "checks": app_checks,
            "missing_items": [] if settings.public_discovery_only else [c["label"] for c in app_checks if not c["passed"] and c["required"]],
        },
    }

    checks = [
        {"id": "database", "label": f"Persistent database initialized ({engine.dialect.name})", "passed": True, "required_for_activation": True},
        {"id": "excel", "label": "10-sheet Ramesh_AI_Job_Tracker.xlsx synchronized", "passed": excel_ok, "required_for_activation": True},
        {"id": "search_sources", "label": f"Public search sources configured ({source_config_count} targets)", "passed": sources_ok, "required_for_activation": True},
        {
            "id": "gemini_api",
            "label": "Gemini API key configured (AI matching enabled)" if ai_enabled else "AI matching disabled (Gemini optional)",
            "passed": gemini_ok if ai_enabled else True,
            "required_for_activation": ai_enabled,
        },
        {"id": "profile_01_pdf", "label": "Profile 01 PDF resume stored in DB", "passed": p1_pdf, "required_for_activation": False},
        {"id": "profile_02_pdf", "label": "Profile 02 PDF resume stored in DB", "passed": p2_pdf, "required_for_activation": False},
        {"id": "cloud_verified", "label": "24/7 Cloud Run + Cloud Scheduler verified", "passed": cloud_ok, "required_for_activation": False},
    ]
    missing_required = [c["label"] for c in checks if not c["passed"] and c["required_for_activation"]]
    return {
        "checks": checks,
        "all_required_passed": discovery_ready,
        "missing_items": missing_required,
        "ai_matching_enabled": ai_enabled,
        "public_discovery_only": settings.public_discovery_only,
        "module_activations": module_activations,
    }


def get_component_statuses(db: Session, scheduler_running: bool = False) -> list[dict[str, str]]:
    conns = {c.portal_code: serialize_portal_connection(c, db) for c in ensure_portal_connections(db)}
    mode = get_setting(db, "system_mode", "standby")
    explicitly_approved = get_setting(db, "explicitly_approved", "false") == "true"
    cloud_24x7 = is_cloud_24x7_verified(db)
    ai_enabled = is_ai_matching_enabled(db)
    gemini_ok = bool(get_active_gemini_key(db))
    firecrawl_ok = bool(get_active_firecrawl_key(db))
    gmail_info = gmail_service.get_gmail_status(db)
    worker_state = get_setting(db, "worker_state", "standby")
    last_worker_at = get_setting(db, "last_worker_at", "")
    last_worker_trigger = get_setting(db, "last_worker_trigger", "")

    dashboard_url = settings.effective_dashboard_url
    is_cloud_frontend = dashboard_url.startswith("https://")
    dash_status = "Cloud HTTPS Active" if is_cloud_frontend else "Local Dev (localhost:3000)"
    dash_detail = f"URL: {dashboard_url}"

    db_kind = "Cloud PostgreSQL" if engine.dialect.name == "postgresql" else "Local SQLite (Dev)"
    backend_status = "Healthy (Cloud Ready)" if settings.is_production and engine.dialect.name == "postgresql" else f"Healthy ({db_kind})"
    backend_detail = f"Env: {settings.app_env} • Auth: {'Enforced' if settings.is_auth_required else 'Dev Optional'}"

    if cloud_24x7:
        sched_status = "Verified Active (24/7)"
        sched_detail = "Google Cloud Scheduler + HTTPS Cloud Run verified"
    elif settings.is_production and settings.monitoring_mode == "cloud":
        sched_status = "Standby (Awaiting Approval & Tick)" if mode in ("standby", "stopped") else "Pending First Cloud Tick"
        sched_detail = "Independent of local laptop; paused until activated & verified"
    else:
        sched_status = "Not Deployed Yet (Standby)" if not settings.is_production else "Standby (Unverified)"
        sched_detail = (
            "Local APScheduler active (not 24/7 Cloud)"
            if (mode == "active" and explicitly_approved and scheduler_running)
            else "Cloud Scheduler not verified in production yet"
        )

    if mode in ("standby", "stopped") or not explicitly_approved:
        worker_status = "Standby (Idle)"
        worker_detail = "Background worker blocked in Standby mode"
    elif worker_state == "running":
        worker_status = "Running"
        worker_detail = f"Executing via {last_worker_trigger or 'cloud_worker'}"
    elif mode == "paused":
        worker_status = "Paused"
        worker_detail = "Worker paused by user"
    elif worker_state == "failed":
        worker_status = "Last Run Failed"
        worker_detail = get_setting(db, "last_worker_message", "Worker reported an error")
    else:
        worker_status = "Ready (Idle)" if not last_worker_at else "Last Run Succeeded"
        worker_detail = f"Last run: {last_worker_at}" if last_worker_at else "Cloud Run worker ready for Cloud Scheduler ticks"

    gmail_status = (
        f"Connected ({gmail_info['account_email']})"
        if gmail_info.get("connected") and gmail_info.get("account_email")
        else ("Connected" if gmail_info.get("connected") else ("Secrets Missing" if not gmail_info.get("client_secrets_present") else "Not Connected"))
    )
    li_conn = conns.get("linkedin", {})
    nk_conn = conns.get("naukri", {})

    return [
        {"id": "dashboard_hosting", "label": "Dashboard Hosting", "status": dash_status, "detail": dash_detail},
        {"id": "backend_health", "label": "Backend Health", "status": backend_status, "detail": backend_detail},
        {"id": "cloud_scheduler", "label": "Cloud Scheduler (24/7)", "status": sched_status, "detail": sched_detail},
        {"id": "job_discovery_worker", "label": "Job Discovery Worker", "status": worker_status, "detail": worker_detail},
        {
            "id": "gemini_api",
            "label": "Gemini API",
            "status": "Configured" if gemini_ok else ("Disabled (Optional)" if not ai_enabled else "Not Configured"),
            "detail": f"Model: {settings.gemini_model} • AI Matching: {'On' if ai_enabled else 'Off'}",
        },
        {
            "id": "firecrawl_api",
            "label": "Firecrawl API",
            "status": "Configured" if firecrawl_ok else "Not Configured",
            "detail": "Server-side Firecrawl v2 (/v2/search, /v2/map, /v2/scrape)",
        },
        {
            "id": "gmail_connection",
            "label": "Gmail Connection",
            "status": "Disabled (Not Required)" if settings.public_discovery_only else gmail_status,
            "detail": "Email outreach disabled in Public Discovery + Excel Only phase" if settings.public_discovery_only else f"Callback: {gmail_info.get('redirect_uri', '')}",
        },
        {
            "id": "linkedin_connection",
            "label": "LinkedIn Connection",
            "status": "Disabled (Public Only)" if settings.public_discovery_only else li_conn.get("connection_status", "Not Connected"),
            "detail": "Personal login disabled; public job pages searched without OAuth" if settings.public_discovery_only else f"Callback: {li_conn.get('redirect_uri', '')}",
        },
        {
            "id": "naukri_connection",
            "label": "Naukri Connection",
            "status": "Disabled (Public Only)" if settings.public_discovery_only else nk_conn.get("connection_status", "Not Connected"),
            "detail": "Personal login disabled; public Naukri job pages only" if settings.public_discovery_only else (nk_conn.get("account_label") or "Browser handoff & Gmail alert ingestion"),
        },
    ]


def get_source_accessibility_report(db: Session) -> dict[str, dict[str, str]]:
    fc_ok = bool(get_active_firecrawl_key(db))
    report: dict[str, dict[str, str]] = {}
    for src in JOB_SOURCES:
        latest = db.query(MonitoringLog).filter(MonitoringLog.source == src).order_by(MonitoringLog.created_at.desc()).first()
        if src == "Company Careers":
            acc = "Accessible" if (not latest or latest.status == "success") else "Restricted / Partial"
            note = latest.message if latest else "Public Greenhouse, Lever & Ashby ATS job APIs accessible without login."
        elif src == "Firecrawl":
            acc = "Accessible" if (fc_ok and latest and latest.status == "success") else ("Ready (Public Search)" if fc_ok else "Not Configured")
            note = latest.message if latest else ("Firecrawl v2 configured for public portal & ATS discovery." if fc_ok else "Add FIRECRAWL_API_KEY in Settings or Secret Manager.")
        else:
            if latest and latest.status == "success":
                acc = "Accessible"
            elif latest and latest.status in ("restricted_or_incomplete", "failed"):
                acc = "Restricted / Incomplete"
            elif fc_ok:
                acc = "Public Discovery via Firecrawl"
            else:
                acc = "Restricted / Feed Required"
            note = latest.message if latest else (
                f"Public {src} listings discovered via Firecrawl where unauthenticated; login/CAPTCHA pages skipped."
                if fc_ok
                else f"Configure FIRECRAWL_API_KEY for public {src} search, or supply authorized RSS/public feed."
            )
        report[src] = {
            "accessibility": acc,
            "status": latest.status if latest else "standby",
            "message": note,
            "last_checked": latest.created_at.isoformat() if latest and latest.created_at else None,
        }
    return report


def get_master_control_state(db: Session) -> dict:
    mode = get_setting(db, "system_mode", "standby")
    explicitly_approved = get_setting(db, "explicitly_approved", "false") == "true"
    cloud_24x7 = is_cloud_24x7_verified(db)
    readiness = get_system_readiness(db)

    if mode == "standby":
        banner = "STANDBY – AUTOMATION NOT STARTED"
    elif mode == "stopped":
        banner = "STOPPED – AUTOMATION DISABLED"
    elif mode == "paused":
        banner = "PAUSED – SCHEDULED DISCOVERY SUSPENDED"
    elif mode == "active" and explicitly_approved:
        if cloud_24x7:
            banner = "24/7 CLOUD MONITORING ACTIVE (VERIFIED)"
        elif settings.is_production and settings.monitoring_mode == "cloud":
            banner = "CLOUD STANDBY RELEASED – AWAITING VERIFIED SCHEDULED TICK"
        else:
            banner = "LOCAL AUTHORISED MODE (24/7 CLOUD NOT VERIFIED)"
    else:
        banner = "STANDBY – AUTOMATION NOT STARTED"

    return {
        "system_mode": mode,
        "monitoring_mode": settings.monitoring_mode,
        "app_env": settings.app_env,
        "status_banner": banner,
        "explicitly_approved": explicitly_approved,
        "cloud_24x7_active": cloud_24x7,
        "can_activate": readiness["all_required_passed"],
        "activation_phrase_required": ACTIVATION_PHRASE,
        "readiness": readiness,
    }


def ingest_raw_jobs(
    db: Session,
    raw_jobs: list[RawJobItem],
    auto_analyze: bool = True,
    auto_prepare_above_score: int = 80,
) -> dict:
    profiles = ensure_default_profiles(db)
    p_map = {p.profile_code: p for p in profiles}
    p1, p2 = p_map["PROFILE_01"], p_map["PROFILE_02"]

    new_jobs = 0
    duplicates_skipped = 0
    rejected_location = 0
    ingested_ids: list[str] = []

    for item in raw_jobs:
        loc_dec = evaluate_location(item.location, item.description, item.title)
        if not loc_dec.allowed:
            rejected_location += 1
            continue

        dedup_hash = compute_dedup_hash(
            title=item.title,
            company=item.company,
            normalized_city=loc_dec.normalized_city,
            original_url=item.original_url,
        )
        existing = db.query(JobPosting).filter(JobPosting.dedup_hash == dedup_hash).first()
        dup_reason = "Identical normalized job signature (hash)"
        if not existing:
            norm_orig = canonicalize_url(item.original_url)
            norm_apply = canonicalize_url(item.apply_url or item.original_url)
            for cand in db.query(JobPosting.job_id, JobPosting.original_url, JobPosting.apply_url).all():
                if norm_orig and canonicalize_url(cand.original_url) == norm_orig:
                    existing = cand
                    dup_reason = "Duplicate Original Job URL"
                    break
                if norm_apply and canonicalize_url(cand.apply_url or "") == norm_apply:
                    existing = cand
                    dup_reason = "Duplicate Application URL"
                    break
        if existing:
            duplicates_skipped += 1
            db.add(
                DuplicateJobRecord(
                    dedup_hash=dedup_hash,
                    matched_job_id=getattr(existing, "job_id", None),
                    source=item.source,
                    title=item.title[:255],
                    company=item.company[:255],
                    location=(item.location or loc_dec.normalized_city)[:255],
                    original_url=item.original_url[:1000],
                    apply_url=(item.apply_url or item.original_url)[:1000],
                    duplicate_reason=dup_reason,
                )
            )
            db.commit()
            continue

        job_id = _next_job_id(db)
        job = JobPosting(
            job_id=job_id,
            dedup_hash=dedup_hash,
            external_id=item.external_id,
            source=item.source,
            listing_kind=item.listing_kind,
            apply_method=item.apply_method,
            apply_url=item.apply_url or item.original_url,
            company_website=item.company_website,
            required_skills=json.dumps(item.required_skills or []),
            work_arrangement=item.work_arrangement,
            posted_date=item.posted_date,
            source_website=item.source_website,
            last_checked_at=item.discovered_at,
            title=item.title,
            company=item.company,
            location=item.location or loc_dec.normalized_city,
            normalized_city=loc_dec.normalized_city,
            is_remote_eligible=loc_dec.is_remote_eligible,
            experience_required=item.experience_required,
            salary_text=item.salary_text,
            employment_type=item.employment_type,
            description=item.description,
            original_url=item.original_url,
            recruiter_name=item.recruiter_name or item.poster_name,
            recruiter_email=item.recruiter_email or item.poster_contact_info,
            recruiter_linkedin=item.recruiter_linkedin or item.poster_profile_url,
            status="New Job",
            is_duplicate=False,
            discovered_at=item.discovered_at,
            raw_payload_json=json.dumps(item.raw_payload),
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        if item.listing_kind == "linkedin_post":
            post_row = LinkedInJobPost(
                post_id=_next_post_id(db),
                job_id=job.job_id,
                poster_name=item.poster_name,
                poster_profile_url=item.poster_profile_url,
                poster_profile_id=item.poster_profile_id,
                poster_role_type=item.poster_role_type,
                poster_designation=item.poster_designation,
                poster_contact_info=item.poster_contact_info,
                post_url=item.post_url or item.original_url,
                post_date=item.post_date,
                company=item.company,
                title=item.title,
                location=item.location or loc_dec.normalized_city,
                normalized_city=loc_dec.normalized_city,
                description=item.description,
                original_source=str(item.raw_payload.get("via", "LinkedIn Post")),
            )
            db.add(post_row)
            db.commit()

        new_jobs += 1
        ingested_ids.append(job.job_id)

        if auto_analyze:
            match = analyze_job_match(db, job, p1, p2)
            if not settings.public_discovery_only and match.best_score >= auto_prepare_above_score:
                prepare_application_package(db, job.job_id)

    return {
        "new_jobs": new_jobs,
        "duplicates_skipped": duplicates_skipped,
        "rejected_location": rejected_location,
        "ingested_ids": ingested_ids,
    }


async def run_discovery_cycle(
    db: Session,
    *,
    trigger_type: str = "manual",
    sources: Optional[list[str]] = None,
) -> dict:
    mode = get_setting(db, "system_mode", "standby")
    explicitly_approved = get_setting(db, "explicitly_approved", "false") == "true"

    if mode in ("standby", "stopped") or not explicitly_approved:
        raise StandbyBlockedError(
            "System is in STANDBY MODE. Live job discovery and scheduled searches are disabled until you explicitly activate automation."
        )

    if mode == "paused":
        run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
        db.add(
            MonitoringLog(
                run_id=run_id,
                source="All Sources",
                trigger_type=trigger_type,
                status="paused",
                message="Discovery skipped because monitoring is paused.",
            )
        )
        db.commit()
        return {"run_id": run_id, "status": "paused", "results": []}

    run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
    t_worker_start = time.perf_counter()
    set_setting(db, "worker_state", "running")
    set_setting(db, "last_worker_run_id", run_id)
    set_setting(db, "last_worker_trigger", trigger_type)
    selected = set(sources or JOB_SOURCES)
    boards_json = get_setting(db, "company_career_boards", "")

    dispatch = {
        "LinkedIn": lambda: discover_linkedin_jobs(gmail_service),
        "Naukri": lambda: discover_naukri_jobs(gmail_service, get_setting(db, "naukri_alert_feed_urls", "") or None),
        "Foundit": lambda: discover_foundit_jobs(gmail_service, get_setting(db, "foundit_alert_feed_urls", "") or None),
        "Indeed": lambda: discover_indeed_jobs(gmail_service, get_setting(db, "indeed_rss_feeds", "") or None),
        "Instahyre": lambda: discover_instahyre_jobs(gmail_service, get_setting(db, "instahyre_alert_feed_urls", "") or None),
        "Cutshort": lambda: discover_cutshort_jobs(gmail_service, get_setting(db, "cutshort_alert_feed_urls", "") or None),
        "Wellfound": lambda: discover_wellfound_jobs(gmail_service, get_setting(db, "wellfound_alert_feed_urls", "") or None),
        "Hirist": lambda: discover_hirist_jobs(gmail_service, get_setting(db, "hirist_alert_feed_urls", "") or None),
        "Glassdoor": lambda: discover_glassdoor_jobs(gmail_service, get_setting(db, "glassdoor_alert_feed_urls", "") or None),
        "Company Careers": lambda: discover_company_career_jobs(boards_json or None),
        "Firecrawl": lambda: discover_firecrawl_jobs(db, run_id=run_id),
    }

    results_summary = []
    any_success = False
    any_failure = False

    for source_name in JOB_SOURCES:
        if source_name not in selected:
            continue
        t0 = time.perf_counter()
        try:
            conn_res: ConnectorResult = await dispatch[source_name]()
            stats = ingest_raw_jobs(db, conn_res.jobs, auto_analyze=True, auto_prepare_above_score=80)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)

            if conn_res.status == "success":
                any_success = True

            db.add(
                MonitoringLog(
                    run_id=run_id,
                    source=source_name,
                    trigger_type=trigger_type,
                    status=conn_res.status,
                    jobs_found=conn_res.raw_count,
                    new_jobs=stats["new_jobs"],
                    duplicates_skipped=stats["duplicates_skipped"],
                    rejected_location=stats["rejected_location"],
                    duration_ms=elapsed_ms,
                    message=conn_res.message,
                )
            )
            db.commit()

            results_summary.append({
                "source": source_name,
                "status": conn_res.status,
                "raw_jobs_found": conn_res.raw_count,
                "new_jobs_saved": stats["new_jobs"],
                "duplicates_skipped": stats["duplicates_skipped"],
                "rejected_location": stats["rejected_location"],
                "duration_ms": elapsed_ms,
                "message": conn_res.message,
            })
        except Exception as exc:
            any_failure = True
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            db.add(
                MonitoringLog(
                    run_id=run_id,
                    source=source_name,
                    trigger_type=trigger_type,
                    status="failed",
                    duration_ms=elapsed_ms,
                    message=str(exc),
                )
            )
            db.commit()
            results_summary.append({"source": source_name, "status": "failed", "error": str(exc)})

    now = datetime.now(timezone.utc)
    worker_ms = int((time.perf_counter() - t_worker_start) * 1000)
    set_setting(db, "last_worker_at", now.isoformat())
    set_setting(db, "last_worker_duration_ms", str(worker_ms))
    if any_success:
        set_setting(db, "worker_state", "idle")
        set_setting(db, "last_worker_status", "success")
        set_setting(db, "last_worker_message", f"Worker run {run_id} completed via {trigger_type}.")
        set_setting(db, "last_successful_search", now.isoformat(), "Last discovery run with a live source success")
    elif any_failure:
        set_setting(db, "worker_state", "failed")
        set_setting(db, "last_worker_status", "failed")
        set_setting(db, "last_worker_message", f"Worker run {run_id} had connector errors.")
    else:
        set_setting(db, "worker_state", "idle")
        set_setting(db, "last_worker_status", "standby")
        set_setting(db, "last_worker_message", f"Worker run {run_id} completed with no live sources ready.")

    interval_mins = int(get_setting(db, "scheduler_interval_minutes", "45") or 45)
    set_setting(
        db,
        "next_scheduled_search",
        (now + timedelta(minutes=interval_mins)).isoformat(),
        "Estimated next scheduled discovery run",
    )

    # Strictly verify 24/7 cloud execution ONLY when actually triggered in HTTPS Cloud Run production
    if (
        trigger_type in ("cloud_scheduler", "cloud_worker")
        and any_success
        and settings.is_production
        and settings.monitoring_mode.lower() == "cloud"
        and settings.public_base_url.startswith("https://")
    ):
        set_setting(db, "cloud_deployment_verified", "true", "Confirmed Cloud Run + Cloud Scheduler execution succeeded")

    excel_path = sync_excel_workbook(db)
    return {
        "run_id": run_id,
        "trigger_type": trigger_type,
        "cloud_24x7_verified": is_cloud_24x7_verified(db),
        "duration_ms": worker_ms,
        "excel_path": excel_path,
        "results": results_summary,
    }
