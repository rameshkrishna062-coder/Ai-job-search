from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
from pathlib import Path
from typing import Optional
import uuid

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import BackgroundTasks, Depends, FastAPI, File, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.config import settings
from app.connectors.company_careers import DEFAULT_COMPANY_BOARDS
from app.connectors.import_connector import build_manual_job_item, parse_alert_email_for_source
from app.connectors.linkedin_post_discovery import build_linkedin_post_item
from app.database import Base, SessionLocal, engine, ensure_schema_columns, get_db
from app.models import (
    APPLICATION_STATUSES,
    JOB_SOURCES,
    AIMatchResult,
    ApplicationRecord,
    CandidateProfile,
    DuplicateJobRecord,
    GmailDraft,
    JobPosting,
    LinkedInDMDraft,
    LinkedInJobPost,
    MonitoringLog,
    PortalConnection,
    RecruiterContact,
)
from app.schemas import (
    AlertEmailImportRequest,
    ApplicationApprovalRequest,
    ApplicationConfirmSubmitRequest,
    DiscoveryTriggerRequest,
    GmailDraftUpdateRequest,
    JobImportManualRequest,
    JobStatusUpdateRequest,
    LinkedInDMUpdateRequest,
    LinkedInPostImportRequest,
    LoginRequest,
    NaukriConnectRequest,
    RecruiterCreateRequest,
    SettingsUpdateRequest,
    SystemActivateRequest,
)
from app.services import gmail_service
from app.services.ai_matcher import analyze_job_match, get_active_gemini_key
from app.services.application_automation import execute_approved_application, record_submission_confirmation
from app.services.application_prep import prepare_application_package
from app.services.auth_service import (
    SESSION_COOKIE_NAME,
    create_session_token,
    verify_password,
    verify_session_token,
)
from app.services.discovery_runner import (
    ACTIVATION_PHRASE,
    DEFAULT_SOURCE_INTERVALS,
    StandbyBlockedError,
    get_component_statuses,
    get_master_control_state,
    get_setting,
    get_source_accessibility_report,
    ingest_raw_jobs,
    is_ai_matching_enabled,
    is_cloud_24x7_verified,
    run_discovery_cycle,
    set_setting,
)
from app.worker import run_cloud_worker_once
from app.services.excel_sync import WORKSHEET_NAMES, build_excel_workbook_bytes, sync_excel_workbook
from app.services.firecrawl_service import (
    DEFAULT_FIRECRAWL_WATCH_URLS,
    get_active_firecrawl_key,
    get_firecrawl_summary,
    monitor_tracked_urls_with_firecrawl,
)
from app.services.portal_connections import (
    confirm_naukri_handoff,
    disconnect_linkedin,
    disconnect_naukri,
    ensure_portal_connections,
    finish_linkedin_oauth,
    serialize_portal_connection,
    start_linkedin_oauth,
    start_naukri_browser_handoff,
)
from app.services.profile_service import ensure_default_profiles, get_resume_bytes_and_name, save_uploaded_resume


scheduler = AsyncIOScheduler()


async def _scheduled_local_discovery():
    db = SessionLocal()
    try:
        await run_discovery_cycle(db, trigger_type="local_scheduler")
    except StandbyBlockedError:
        pass
    finally:
        db.close()


def _ensure_scheduler_running(interval_minutes: int, *, run_immediately: bool = False):
    global scheduler
    interval = max(15, min(120, interval_minutes))
    if scheduler.state == 2:  # STATE_PAUSED
        scheduler.resume()
    elif not scheduler.running:
        try:
            scheduler.start()
        except Exception:
            scheduler = AsyncIOScheduler()
            scheduler.start()
    now = datetime.now(timezone.utc)
    first_run = (now + timedelta(seconds=2)) if run_immediately else (now + timedelta(minutes=interval))
    scheduler.add_job(
        _scheduled_local_discovery,
        "interval",
        minutes=interval,
        id="local_job_discovery",
        replace_existing=True,
        next_run_time=first_run,
    )
    return first_run


def _stop_scheduler():
    global scheduler
    if scheduler.running:
        try:
            scheduler.remove_all_jobs()
        except Exception:
            pass
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass
        scheduler = AsyncIOScheduler()


def _init_defaults():
    Base.metadata.create_all(bind=engine)
    ensure_schema_columns(engine)
    db = SessionLocal()
    try:
        ensure_default_profiles(db)
        ensure_portal_connections(db)
        if not get_setting(db, "system_mode"):
            set_setting(db, "system_mode", "standby", "standby | active | paused | stopped")
        if not get_setting(db, "explicitly_approved"):
            set_setting(db, "explicitly_approved", "false", "Requires explicit user confirmation")
        if not get_setting(db, "ai_matching_enabled"):
            set_setting(db, "ai_matching_enabled", "true", "Enable Gemini AI matching when API key is configured")
        if not get_setting(db, "worker_state"):
            set_setting(db, "worker_state", "standby", "Cloud/local discovery worker state")
        if not get_setting(db, "company_career_boards"):
            set_setting(
                db,
                "company_career_boards",
                json.dumps(DEFAULT_COMPANY_BOARDS, indent=2),
                "Official public ATS company career boards (Greenhouse/Lever/Ashby)",
            )
        if not get_setting(db, "source_intervals"):
            set_setting(
                db,
                "source_intervals",
                json.dumps(DEFAULT_SOURCE_INTERVALS, indent=2),
                "Per-source monitoring interval (minutes)",
            )
        if not get_setting(db, "monitoring_paused"):
            set_setting(db, "monitoring_paused", "true", "Paused/Standby until explicitly activated")
        if not get_setting(db, "cloud_deployment_verified"):
            set_setting(
                db,
                "cloud_deployment_verified",
                "false",
                "True only after Cloud Run + Cloud Scheduler scheduled test succeeds",
            )
        if not get_setting(db, "scheduler_interval_minutes"):
            set_setting(db, "scheduler_interval_minutes", str(settings.scheduler_interval_minutes), "Polling interval in minutes")
        sync_excel_workbook(db)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # STANDBY MODE: Initialize schema, profiles, portal connections, and workbook ONLY.
    # Never start APScheduler or background discovery automatically.
    _init_defaults()
    yield
    _stop_scheduler()


app = FastAPI(
    title="Ramesh AI Job Search & Application Automation API",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


_AUTH_EXEMPT_PATHS = {
    "/api/health",
    "/api/auth/status",
    "/api/auth/login",
    "/api/auth/logout",
    "/api/monitoring/cloud-tick",
    "/api/gmail/oauth/callback",
    "/api/connections/linkedin/oauth/callback",
}


@app.middleware("http")
async def security_and_auth_middleware(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and request.method != "OPTIONS" and path not in _AUTH_EXEMPT_PATHS:
        if settings.is_auth_required:
            if not settings.dashboard_password_hash.strip():
                return JSONResponse(
                    status_code=503,
                    content={"detail": "Dashboard authentication is enabled but DASHBOARD_PASSWORD_HASH is not configured."},
                )
            cookie_tok = request.cookies.get(SESSION_COOKIE_NAME)
            auth_hdr = request.headers.get("authorization", "")
            bearer_tok = auth_hdr[7:].strip() if auth_hdr.lower().startswith("bearer ") else None
            user = verify_session_token(cookie_tok) or verify_session_token(bearer_tok)
            if not user:
                return JSONResponse(status_code=401, content={"detail": "Authentication required."})

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


def _require_active_system(db: Session) -> None:
    mode = get_setting(db, "system_mode", "standby")
    approved = get_setting(db, "explicitly_approved", "false") == "true"
    if mode in ("standby", "stopped") or not approved:
        raise HTTPException(
            status_code=409,
            detail="System is in STANDBY MODE. Explicit user activation is required before running live external actions.",
        )


def _require_outbound_enabled() -> None:
    if settings.public_discovery_only:
        raise HTTPException(
            status_code=403,
            detail="Disabled in Public Job Discovery + Excel Only phase (no private logins, application submission, LinkedIn messages, or emails allowed).",
        )


def _serialize_job(job: JobPosting) -> dict:
    m = job.match_result
    a = job.application
    dm = job.linkedin_draft
    em = job.gmail_draft
    lp = job.linkedin_post
    return {
        "job_id": job.job_id,
        "source": job.source,
        "listing_kind": job.listing_kind,
        "apply_method": job.apply_method,
        "apply_url": job.apply_url or job.original_url,
        "company_website": job.company_website,
        "required_skills": json.loads(job.required_skills or "[]"),
        "work_arrangement": job.work_arrangement,
        "posted_date": job.posted_date,
        "source_website": job.source_website,
        "last_checked_at": job.last_checked_at.isoformat() if job.last_checked_at else None,
        "change_status": job.change_status,
        "is_expired": job.is_expired,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "normalized_city": job.normalized_city,
        "is_remote_eligible": job.is_remote_eligible,
        "experience_required": job.experience_required,
        "salary_text": job.salary_text,
        "employment_type": job.employment_type,
        "description": job.description,
        "original_url": job.original_url,
        "recruiter_name": job.recruiter_name,
        "recruiter_email": job.recruiter_email,
        "recruiter_linkedin": job.recruiter_linkedin,
        "status": job.status,
        "is_duplicate": job.is_duplicate,
        "discovered_at": job.discovered_at.isoformat() if job.discovered_at else None,
        "linkedin_post": {
            "post_id": lp.post_id,
            "poster_name": lp.poster_name,
            "poster_profile_url": lp.poster_profile_url,
            "poster_profile_id": lp.poster_profile_id,
            "poster_role_type": lp.poster_role_type,
            "poster_designation": lp.poster_designation,
            "poster_contact_info": lp.poster_contact_info,
            "post_url": lp.post_url,
            "post_date": lp.post_date,
            "original_source": lp.original_source,
        }
        if lp
        else None,
        "match": {
            "profile_01_score": m.profile_01_score,
            "profile_02_score": m.profile_02_score,
            "recommended_profile": m.recommended_profile,
            "best_score": m.best_score,
            "classification": m.classification,
            "breakdown": json.loads(m.breakdown_json or "{}"),
            "matching_strengths": json.loads(m.matching_strengths or "[]"),
            "missing_gaps": json.loads(m.missing_gaps or "[]"),
            "reasoning": m.reasoning,
            "engine_used": m.engine_used,
            "analyzed_at": m.analyzed_at.isoformat() if m.analyzed_at else None,
        }
        if m
        else None,
        "application": {
            "selected_profile_code": a.selected_profile_code,
            "selected_resume_filename": a.selected_resume_filename,
            "portal_type": a.portal_type,
            "application_url": a.application_url,
            "submission_mode": a.submission_mode,
            "vacancy_verified": a.vacancy_verified,
            "external_confirmation_ref": a.external_confirmation_ref,
            "pause_reason": a.pause_reason,
            "execution_log": json.loads(a.execution_log_json or "[]"),
            "cover_letter": a.cover_letter,
            "form_answers": json.loads(a.form_answers_json or "{}"),
            "approval_status": a.approval_status,
            "approved_at": a.approved_at.isoformat() if a.approved_at else None,
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            "follow_up_date": a.follow_up_date,
            "follow_up_status": a.follow_up_status,
            "notes": a.notes,
        }
        if a
        else None,
        "linkedin_dm": {
            "recruiter_name": dm.recruiter_name,
            "linkedin_url": dm.linkedin_url,
            "poster_profile_id": dm.poster_profile_id,
            "post_url": dm.post_url,
            "recommended_profile": dm.recommended_profile,
            "message_body": dm.message_body,
            "approval_status": dm.approval_status,
            "approved_at": dm.approved_at.isoformat() if dm.approved_at else None,
            "send_method": dm.send_method,
            "status": dm.status,
        }
        if dm
        else None,
        "gmail_draft": {
            "to_email": em.to_email,
            "subject": em.subject,
            "body": em.body,
            "resume_filename": em.resume_filename,
            "gmail_draft_id": em.gmail_draft_id,
            "approval_status": em.approval_status,
            "status": em.status,
            "error_detail": em.error_detail,
        }
        if em
        else None,
    }


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    ctrl = get_master_control_state(db)
    return {
        "ok": True,
        "app_env": settings.app_env,
        "monitoring_mode": settings.monitoring_mode,
        "public_discovery_only": settings.public_discovery_only,
        "auth_required": settings.is_auth_required,
        "system_mode": ctrl["system_mode"],
        "status_banner": ctrl["status_banner"],
        "cloud_24x7_active": ctrl["cloud_24x7_active"],
        "scheduler_running": scheduler.running,
        "database_dialect": engine.dialect.name,
        "ai_matching_enabled": is_ai_matching_enabled(db),
        "gemini_configured": bool(get_active_gemini_key(db)),
        "firecrawl_configured": bool(get_active_firecrawl_key(db)),
        "gmail_connected": gmail_service.is_gmail_connected(db),
        "total_job_sources": len(JOB_SOURCES),
        "component_statuses": get_component_statuses(db, scheduler.running),
    }


# ---------------- AUTHENTICATION ----------------
@app.get("/api/auth/status")
def auth_status(request: Request):
    if not settings.is_auth_required:
        return {
            "auth_required": False,
            "authenticated": True,
            "email": settings.dashboard_admin_email,
            "app_env": settings.app_env,
        }
    cookie_tok = request.cookies.get(SESSION_COOKIE_NAME)
    auth_hdr = request.headers.get("authorization", "")
    bearer_tok = auth_hdr[7:].strip() if auth_hdr.lower().startswith("bearer ") else None
    user = verify_session_token(cookie_tok) or verify_session_token(bearer_tok)
    return {
        "auth_required": True,
        "authenticated": bool(user),
        "email": user["sub"] if user else None,
        "configured": bool(settings.dashboard_password_hash.strip()),
        "app_env": settings.app_env,
    }


@app.post("/api/auth/login")
def auth_login(payload: LoginRequest, response: Response):
    if not settings.dashboard_password_hash.strip():
        raise HTTPException(status_code=503, detail="DASHBOARD_PASSWORD_HASH is not configured on the server.")
    if payload.email.strip().lower() != settings.dashboard_admin_email.strip().lower():
        raise HTTPException(status_code=401, detail="Invalid authorised email or password.")
    if not verify_password(payload.password, settings.dashboard_password_hash):
        raise HTTPException(status_code=401, detail="Invalid authorised email or password.")

    token = create_session_token(payload.email.strip().lower())
    is_https = settings.is_production or settings.public_base_url.startswith("https://")
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=is_https,
        samesite="none" if is_https else "lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )
    return {"ok": True, "email": payload.email.strip().lower(), "token": token}


@app.post("/api/auth/logout")
def auth_logout(response: Response):
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


# ---------------- MASTER CONTROL SYSTEM ----------------
@app.get("/api/system/master-control")
def get_master_control(db: Session = Depends(get_db)):
    return get_master_control_state(db)


@app.post("/api/system/prepare")
def prepare_system(db: Session = Depends(get_db)):
    ensure_default_profiles(db)
    ensure_portal_connections(db)
    excel_path = sync_excel_workbook(db)
    db.add(
        MonitoringLog(
            run_id=f"PREP-{uuid.uuid4().hex[:6].upper()}",
            source="System",
            trigger_type="prepare",
            status="success",
            message="System prepared in STANDBY MODE (Public Discovery sources, profiles, and 10-sheet Ramesh_AI_Job_Tracker.xlsx verified; no external calls executed).",
        )
    )
    db.commit()
    return {"ok": True, "excel_path": excel_path, "master_control": get_master_control_state(db)}


@app.post("/api/system/activate")
async def activate_system(payload: SystemActivateRequest, db: Session = Depends(get_db)):
    ctrl = get_master_control_state(db)
    if not ctrl["can_activate"]:
        raise HTTPException(
            status_code=400,
            detail="Cannot activate automation yet. Missing required items: " + ", ".join(ctrl["readiness"]["missing_items"]),
        )
    if payload.confirmation_phrase.strip() != ACTIVATION_PHRASE:
        raise HTTPException(status_code=400, detail=f"Exact confirmation phrase required: '{ACTIVATION_PHRASE}'")
    set_setting(db, "explicitly_approved", "true")
    set_setting(db, "system_mode", "active")
    set_setting(db, "monitoring_paused", "false")
    set_setting(db, "worker_state", "idle")
    interval = int(get_setting(db, "scheduler_interval_minutes", "45") or 45)
    # Only run in-process APScheduler in local dev mode; production relies independently on Cloud Scheduler + Cloud Run Worker
    if not settings.is_production and settings.monitoring_mode.lower() != "cloud":
        first_run = _ensure_scheduler_running(interval, run_immediately=True)
        set_setting(db, "next_scheduled_search", first_run.isoformat(), "Next scheduled local discovery run")
    else:
        set_setting(
            db,
            "next_scheduled_search",
            (datetime.now(timezone.utc) + timedelta(minutes=interval)).isoformat(),
            "Estimated next scheduled discovery run",
        )
    db.add(
        MonitoringLog(
            run_id=f"ACT-{uuid.uuid4().hex[:6].upper()}",
            source="System",
            trigger_type="activation",
            status="success",
            message=f"Job discovery activation approved by candidate ({settings.monitoring_mode} mode).",
        )
    )
    db.commit()
    return get_master_control_state(db)


@app.post("/api/system/pause")
async def pause_system(db: Session = Depends(get_db)):
    set_setting(db, "system_mode", "paused")
    set_setting(db, "monitoring_paused", "true")
    if scheduler.running:
        scheduler.pause()
    db.add(MonitoringLog(run_id=f"CTRL-{uuid.uuid4().hex[:6]}", source="System", trigger_type="manual", status="paused", message="Monitoring paused by user."))
    db.commit()
    return get_master_control_state(db)


@app.post("/api/system/resume")
async def resume_system(db: Session = Depends(get_db)):
    if get_setting(db, "explicitly_approved", "false") != "true":
        raise HTTPException(status_code=409, detail="Cannot resume in STANDBY MODE. Activate Automation explicitly first.")
    set_setting(db, "system_mode", "active")
    set_setting(db, "monitoring_paused", "false")
    interval = int(get_setting(db, "scheduler_interval_minutes", "45") or 45)
    if scheduler.running:
        scheduler.resume()
        next_run = _ensure_scheduler_running(interval, run_immediately=True)
        set_setting(db, "next_scheduled_search", next_run.isoformat(), "Next scheduled local discovery run")
    elif not settings.is_production and settings.monitoring_mode.lower() != "cloud":
        next_run = _ensure_scheduler_running(interval, run_immediately=True)
        set_setting(db, "next_scheduled_search", next_run.isoformat(), "Next scheduled local discovery run")
    db.add(MonitoringLog(run_id=f"CTRL-{uuid.uuid4().hex[:6]}", source="System", trigger_type="manual", status="success", message="Monitoring resumed by user."))
    db.commit()
    return get_master_control_state(db)


@app.post("/api/system/stop")
async def stop_all_automation(db: Session = Depends(get_db)):
    set_setting(db, "system_mode", "standby")
    set_setting(db, "explicitly_approved", "false")
    set_setting(db, "monitoring_paused", "true")
    set_setting(db, "worker_state", "standby")
    _stop_scheduler()
    db.add(
        MonitoringLog(
            run_id=f"STOP-{uuid.uuid4().hex[:6].upper()}",
            source="System",
            trigger_type="manual",
            status="paused",
            message="All automation stopped and returned to STANDBY MODE.",
        )
    )
    db.commit()
    return get_master_control_state(db)


@app.get("/api/overview")
def get_overview(db: Session = Depends(get_db)):
    jobs = db.query(JobPosting).all()
    posts = db.query(LinkedInJobPost).all()
    matches = db.query(AIMatchResult).all()
    apps = db.query(ApplicationRecord).all()
    recruiters = db.query(RecruiterContact).all()
    dms = db.query(LinkedInDMDraft).all()
    emails = db.query(GmailDraft).all()

    by_source = {s: 0 for s in JOB_SOURCES}
    for j in jobs:
        by_source[j.source] = by_source.get(j.source, 0) + 1

    today_utc = datetime.now(timezone.utc).date()
    jobs_today = sum(1 for j in jobs if j.discovered_at and j.discovered_at.date() == today_utc)
    failed_searches = db.query(MonitoringLog).filter(MonitoringLog.status == "failed").count()
    distinct_posters = len({(p.poster_profile_url or p.poster_name) for p in posts if p.poster_profile_url or p.poster_name})

    return {
        "total_job_sources": len(JOB_SOURCES),
        "total_jobs_found": len(jobs),
        "jobs_by_source": by_source,
        "linkedin_job_posts_found": len(posts),
        "individual_posters_identified": distinct_posters,
        "recruiters_identified": len(recruiters),
        "dms_prepared": len(dms),
        "dms_approved": sum(1 for d in dms if d.approval_status == "approved"),
        "bangalore_opportunities": sum(1 for j in jobs if j.normalized_city == "Bangalore"),
        "chennai_opportunities": sum(1 for j in jobs if j.normalized_city == "Chennai"),
        "jobs_above_80_match": sum(1 for m in matches if m.best_score >= 80),
        "applications_prepared": len(apps),
        "pending_approval": sum(1 for j in jobs if j.status == "Approval Pending"),
        "applications_submitted": sum(1 for j in jobs if j.status == "Application Submitted"),
        "company_website_applications": sum(1 for a in apps if a.portal_type == "company_careers"),
        "naukri_applications": sum(1 for a in apps if a.portal_type == "naukri"),
        "linkedin_applications": sum(1 for a in apps if a.portal_type == "linkedin_jobs"),
        "recruiters_contacted": sum(1 for r in recruiters if "contacted" in (r.outreach_status or "").lower()),
        "emails_sent": sum(1 for e in emails if e.status == "Approved & Sent"),
        "interviews_scheduled": sum(1 for j in jobs if j.status == "Interview Scheduled"),
        "offers_received": sum(1 for j in jobs if j.status == "Offer Received"),
        "jobs_found_today": jobs_today,
        "failed_searches": failed_searches,
    }


# ---------------- PROFILES & RESUMES ----------------
@app.get("/api/profiles")
def list_profiles(db: Session = Depends(get_db)):
    profiles = ensure_default_profiles(db)
    return [
        {
            "profile_code": p.profile_code,
            "profile_name": p.profile_name,
            "target_role_focus": p.target_role_focus,
            "resume_filename": p.resume_filename,
            "has_uploaded_pdf": bool(p.resume_path and Path(p.resume_path).exists()),
            "verified_summary": p.verified_summary,
            "skills": json.loads(p.skills_json or "[]"),
            "tools": json.loads(p.tools_json or "[]"),
            "experience_years": p.experience_years,
            "portfolio_url": p.portfolio_url,
            "source_of_truth_notes": p.source_of_truth_notes,
            "resume_text_preview": p.resume_text[:1200],
        }
        for p in profiles
    ]


@app.post("/api/profiles/{profile_code}/resume")
async def upload_resume(profile_code: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        prof = save_uploaded_resume(db, profile_code, file.filename or "resume.pdf", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    sync_excel_workbook(db)
    return {"ok": True, "profile_code": prof.profile_code, "resume_filename": prof.resume_filename, "extracted_chars": len(prof.resume_text)}


# ---------------- PORTAL CONNECTIONS (LINKEDIN / NAUKRI / COMPANY) ----------------
@app.get("/api/connections")
def list_portal_connections(db: Session = Depends(get_db)):
    rows = ensure_portal_connections(db)
    return [serialize_portal_connection(r, db) for r in rows]


@app.get("/api/connections/linkedin/oauth/start")
def start_linkedin_connection(db: Session = Depends(get_db)):
    _require_outbound_enabled()
    try:
        return {"auth_url": start_linkedin_oauth(db)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/connections/linkedin/oauth/callback")
async def linkedin_oauth_callback(
    state: str,
    code: Optional[str] = None,
    error: Optional[str] = None,
    error_description: Optional[str] = None,
    db: Session = Depends(get_db),
):
    try:
        info = await finish_linkedin_oauth(
            db,
            state=state,
            code=code,
            error=error,
            error_description=error_description,
        )
        dash_url = settings.effective_dashboard_url
        return HTMLResponse(
            f"<html><body style='font-family:sans-serif;padding:24px;'>"
            f"<h2>LinkedIn Connection Updated</h2>"
            f"<p>Status: <b>{info.get('connection_status')}</b></p>"
            f"<p>Account: <b>{info.get('account_label') or ''} ({info.get('account_email') or 'email not shared'})</b></p>"
            f"<p>Return to <a href='{dash_url}'>the dashboard</a>.</p></body></html>"
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/connections/linkedin/disconnect")
async def disconnect_linkedin_connection(db: Session = Depends(get_db)):
    res = await disconnect_linkedin(db)
    sync_excel_workbook(db)
    return res


@app.post("/api/connections/naukri/handoff")
def begin_naukri_handoff(db: Session = Depends(get_db)):
    _require_outbound_enabled()
    return start_naukri_browser_handoff(db)


@app.post("/api/connections/naukri")
def connect_naukri_account(payload: NaukriConnectRequest, db: Session = Depends(get_db)):
    _require_outbound_enabled()
    res = confirm_naukri_handoff(
        db,
        account_label=payload.account_label,
        account_email=payload.account_email,
        api_token=payload.api_token,
    )
    sync_excel_workbook(db)
    return res


@app.post("/api/connections/naukri/disconnect")
def disconnect_naukri_connection(db: Session = Depends(get_db)):
    res = disconnect_naukri(db)
    sync_excel_workbook(db)
    return res


# ---------------- JOBS, LINKEDIN POSTS & DISCOVERY ----------------
@app.get("/api/jobs")
def list_jobs(
    source: Optional[str] = None,
    listing_kind: Optional[str] = None,
    city: Optional[str] = None,
    status: Optional[str] = None,
    min_score: Optional[int] = None,
    search: Optional[str] = None,
    sort_by: str = "discovered_at",
    db: Session = Depends(get_db),
):
    q = db.query(JobPosting)
    if source and source != "All":
        q = q.filter(JobPosting.source == source)
    if listing_kind and listing_kind != "All":
        q = q.filter(JobPosting.listing_kind == listing_kind)
    if city and city != "All":
        q = q.filter(JobPosting.normalized_city == city)
    if status and status != "All":
        q = q.filter(JobPosting.status == status)
    jobs = q.order_by(JobPosting.discovered_at.desc()).all()

    serialized = [_serialize_job(j) for j in jobs]
    if min_score is not None:
        serialized = [j for j in serialized if j["match"] and j["match"]["best_score"] >= min_score]
    if search:
        s = search.lower().strip()
        serialized = [
            j for j in serialized
            if s in j["title"].lower() or s in j["company"].lower() or s in j["location"].lower() or s in j["job_id"].lower()
        ]
    if sort_by == "score":
        serialized.sort(key=lambda j: (j["match"]["best_score"] if j["match"] else -1), reverse=True)
    return serialized


@app.get("/api/jobs/{job_id}")
def get_job_detail(job_id: str, db: Session = Depends(get_db)):
    job = db.query(JobPosting).filter(JobPosting.job_id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _serialize_job(job)


@app.post("/api/jobs/import-manual")
def import_manual_job(payload: JobImportManualRequest, db: Session = Depends(get_db)):
    raw = build_manual_job_item(**payload.model_dump())
    stats = ingest_raw_jobs(db, [raw], auto_analyze=True, auto_prepare_above_score=80)
    sync_excel_workbook(db)
    if stats["rejected_location"] > 0:
        raise HTTPException(
            status_code=422,
            detail=f"Job rejected by strict Bangalore/Chennai location filter (location='{payload.location}').",
        )
    return stats


@app.post("/api/jobs/import-alert-email")
def import_alert_email(payload: AlertEmailImportRequest, db: Session = Depends(get_db)):
    items = parse_alert_email_for_source(payload.source, payload.subject, payload.html_or_text)
    if not items:
        return {"new_jobs": 0, "duplicates_skipped": 0, "rejected_location": 0, "message": "No target UI/UX/Product Designer job URLs found."}
    stats = ingest_raw_jobs(db, items, auto_analyze=True, auto_prepare_above_score=80)
    sync_excel_workbook(db)
    return stats


@app.get("/api/linkedin-posts")
def list_linkedin_posts(db: Session = Depends(get_db)):
    posts = db.query(LinkedInJobPost).order_by(LinkedInJobPost.created_at.desc()).all()
    return [
        {
            "post_id": p.post_id,
            "job_id": p.job_id,
            "poster_name": p.poster_name,
            "poster_profile_url": p.poster_profile_url,
            "poster_profile_id": p.poster_profile_id,
            "poster_role_type": p.poster_role_type,
            "poster_designation": p.poster_designation,
            "poster_contact_info": p.poster_contact_info,
            "post_url": p.post_url,
            "post_date": p.post_date,
            "company": p.company,
            "title": p.title,
            "location": p.location,
            "normalized_city": p.normalized_city,
            "description": p.description,
            "original_source": p.original_source,
            "match_score": p.job.match_result.best_score if p.job and p.job.match_result else None,
            "dm_status": p.job.linkedin_draft.status if p.job and p.job.linkedin_draft else "Not Prepared",
            "dm_approval_status": p.job.linkedin_draft.approval_status if p.job and p.job.linkedin_draft else "pending",
        }
        for p in posts
    ]


@app.post("/api/linkedin-posts/import")
def import_linkedin_post(payload: LinkedInPostImportRequest, db: Session = Depends(get_db)):
    raw = build_linkedin_post_item(**payload.model_dump())
    stats = ingest_raw_jobs(db, [raw], auto_analyze=True, auto_prepare_above_score=0)
    if stats["rejected_location"] > 0:
        raise HTTPException(
            status_code=422,
            detail=f"LinkedIn Post rejected by strict Bangalore/Chennai location filter (location='{payload.location}').",
        )
    sync_excel_workbook(db)
    return stats


@app.patch("/api/jobs/{job_id}/status")
def update_job_status(job_id: str, payload: JobStatusUpdateRequest, db: Session = Depends(get_db)):
    if payload.status not in APPLICATION_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status '{payload.status}'.")
    job = db.query(JobPosting).filter(JobPosting.job_id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    job.status = payload.status
    if job.application and payload.notes is not None:
        job.application.notes = payload.notes
    db.commit()
    sync_excel_workbook(db)
    return _serialize_job(job)


@app.post("/api/jobs/{job_id}/analyze")
def trigger_ai_match(job_id: str, db: Session = Depends(get_db)):
    job = db.query(JobPosting).filter(JobPosting.job_id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    profiles = {p.profile_code: p for p in ensure_default_profiles(db)}
    analyze_job_match(db, job, profiles["PROFILE_01"], profiles["PROFILE_02"])
    sync_excel_workbook(db)
    return _serialize_job(job)


@app.post("/api/jobs/{job_id}/prepare")
def trigger_prepare_application(job_id: str, db: Session = Depends(get_db)):
    try:
        res = prepare_application_package(db, job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    sync_excel_workbook(db)
    return res


@app.post("/api/discovery/run")
async def trigger_discovery(payload: Optional[DiscoveryTriggerRequest] = None, db: Session = Depends(get_db)):
    try:
        return await run_discovery_cycle(db, trigger_type="manual", sources=payload.sources if payload else None)
    except StandbyBlockedError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


# ---------------- APPROVAL, EXECUTION & CONFIRMATION ----------------
@app.get("/api/applications")
def list_applications(portal_type: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(ApplicationRecord)
    if portal_type:
        q = q.filter(ApplicationRecord.portal_type == portal_type)
    apps = q.order_by(ApplicationRecord.updated_at.desc()).all()
    return [_serialize_job(a.job) for a in apps if a.job is not None]


@app.post("/api/applications/{job_id}/decision")
def decide_application(job_id: str, payload: ApplicationApprovalRequest, db: Session = Depends(get_db)):
    job = db.query(JobPosting).filter(JobPosting.job_id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if not job.application:
        prepare_application_package(db, job_id)
        db.refresh(job)

    app_rec = job.application
    if payload.cover_letter is not None:
        app_rec.cover_letter = payload.cover_letter
    if payload.notes is not None:
        app_rec.notes = payload.notes
    if payload.follow_up_date is not None:
        app_rec.follow_up_date = payload.follow_up_date
        app_rec.follow_up_status = "Scheduled"

    now = datetime.now(timezone.utc)
    if payload.decision == "approve":
        app_rec.approval_status = "approved"
        app_rec.approved_at = now
        job.status = "Approved"
    elif payload.decision == "reject":
        app_rec.approval_status = "rejected"
        job.status = "Rejected"
    elif payload.decision == "mark_submitted":
        if app_rec.approval_status != "approved":
            raise HTTPException(status_code=400, detail="Application must be explicitly approved before submission.")
        app_rec.submitted_at = now
        job.status = "Application Submitted"

    db.commit()
    sync_excel_workbook(db)
    return _serialize_job(job)


@app.post("/api/applications/{job_id}/execute")
async def run_application_automation(job_id: str, dry_run: bool = False, db: Session = Depends(get_db)):
    _require_outbound_enabled()
    try:
        res = await execute_approved_application(db, job_id, dry_run=dry_run)
        sync_excel_workbook(db)
        return res
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/applications/{job_id}/confirm-submission")
def confirm_application_submission(job_id: str, payload: ApplicationConfirmSubmitRequest, db: Session = Depends(get_db)):
    _require_outbound_enabled()
    try:
        job = record_submission_confirmation(db, job_id, payload.confirmation_ref, payload.notes or "")
        sync_excel_workbook(db)
        return _serialize_job(job)
    except PermissionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------- RECRUITERS & LINKEDIN DM MANAGEMENT ----------------
@app.get("/api/recruiters")
def list_recruiters(db: Session = Depends(get_db)):
    rows = db.query(RecruiterContact).order_by(RecruiterContact.created_at.desc()).all()
    return [
        {
            "recruiter_id": r.recruiter_id,
            "job_id": r.job_id,
            "name": r.name,
            "role_type": r.role_type,
            "designation": r.designation,
            "company": r.company,
            "job_title": r.job_title,
            "email": r.email,
            "linkedin_url": r.linkedin_url,
            "public_profile_id": r.public_profile_id,
            "source": r.source,
            "outreach_status": r.outreach_status,
            "last_contacted_at": r.last_contacted_at.isoformat() if r.last_contacted_at else None,
        }
        for r in rows
    ]


@app.post("/api/recruiters")
def create_recruiter(payload: RecruiterCreateRequest, db: Session = Depends(get_db)):
    rec = RecruiterContact(
        recruiter_id=f"REC-{uuid.uuid4().hex[:8].upper()}",
        job_id=payload.job_id,
        name=payload.name,
        company=payload.company,
        job_title=payload.job_title,
        email=payload.email,
        linkedin_url=payload.linkedin_url,
        source=payload.source,
        outreach_status="Identified",
    )
    db.add(rec)
    if payload.job_id:
        job = db.query(JobPosting).filter(JobPosting.job_id == payload.job_id).first()
        if job:
            if payload.name:
                job.recruiter_name = payload.name
            if payload.email:
                job.recruiter_email = payload.email
            if payload.linkedin_url:
                job.recruiter_linkedin = payload.linkedin_url
            if job.gmail_draft and payload.email:
                job.gmail_draft.to_email = payload.email
                if job.gmail_draft.status == "Missing Recruiter Email":
                    job.gmail_draft.status = "Approval Pending"
            if job.linkedin_draft and payload.linkedin_url:
                job.linkedin_draft.linkedin_url = payload.linkedin_url
                job.linkedin_draft.recruiter_name = payload.name
    db.commit()
    sync_excel_workbook(db)
    return {"ok": True, "recruiter_id": rec.recruiter_id}


@app.get("/api/linkedin-dms")
def list_linkedin_dms(db: Session = Depends(get_db)):
    rows = db.query(LinkedInDMDraft).order_by(LinkedInDMDraft.created_at.desc()).all()
    return [
        {
            "job_id": d.job_id,
            "recruiter_name": d.recruiter_name,
            "company": d.company,
            "linkedin_url": d.linkedin_url,
            "poster_profile_id": d.poster_profile_id,
            "post_url": d.post_url,
            "recommended_profile": d.recommended_profile,
            "job_title": d.job_title,
            "message_body": d.message_body,
            "approval_status": d.approval_status,
            "approved_at": d.approved_at.isoformat() if d.approved_at else None,
            "send_method": d.send_method,
            "status": d.status,
            "updated_at": d.updated_at.isoformat() if d.updated_at else None,
        }
        for d in rows
    ]


@app.patch("/api/linkedin-dms/{job_id}")
def update_linkedin_dm(job_id: str, payload: LinkedInDMUpdateRequest, db: Session = Depends(get_db)):
    dm = db.query(LinkedInDMDraft).filter(LinkedInDMDraft.job_id == job_id).first()
    if not dm:
        raise HTTPException(status_code=404, detail="LinkedIn DM draft not found")
    if payload.recruiter_name is not None:
        dm.recruiter_name = payload.recruiter_name
    if payload.linkedin_url is not None:
        dm.linkedin_url = payload.linkedin_url
    if payload.message_body is not None:
        dm.message_body = payload.message_body
    if payload.status is not None:
        dm.status = payload.status
        if payload.status == "Sent Manually":
            dm.sent_at = datetime.now(timezone.utc)
            job = db.query(JobPosting).filter(JobPosting.job_id == job_id).first()
            if job and job.status in ("Approved", "Application Submitted", "Approval Pending"):
                job.status = "Recruiter Contacted"
            rec = db.query(RecruiterContact).filter(RecruiterContact.job_id == job_id).first()
            if rec:
                rec.outreach_status = "Contacted via LinkedIn"
                rec.last_contacted_at = datetime.now(timezone.utc)
    db.commit()
    sync_excel_workbook(db)
    return {"ok": True, "job_id": job_id, "status": dm.status, "approval_status": dm.approval_status}


@app.post("/api/linkedin-dms/{job_id}/approve")
def approve_linkedin_dm(job_id: str, db: Session = Depends(get_db)):
    dm = db.query(LinkedInDMDraft).filter(LinkedInDMDraft.job_id == job_id).first()
    if not dm:
        raise HTTPException(status_code=404, detail="LinkedIn DM draft not found")
    dm.approval_status = "approved"
    dm.approved_at = datetime.now(timezone.utc)
    dm.status = "Approved for Outreach"
    db.commit()
    sync_excel_workbook(db)
    return {"ok": True, "job_id": job_id, "approval_status": dm.approval_status, "status": dm.status}


@app.post("/api/linkedin-dms/{job_id}/send")
def send_linkedin_dm_authorised(job_id: str, db: Session = Depends(get_db)):
    _require_outbound_enabled()
    _require_active_system(db)
    dm = db.query(LinkedInDMDraft).filter(LinkedInDMDraft.job_id == job_id).first()
    if not dm:
        raise HTTPException(status_code=404, detail="LinkedIn DM draft not found")
    if dm.approval_status != "approved":
        raise HTTPException(status_code=400, detail="LinkedIn DM requires its own explicit approval before sending.")

    conn = db.query(PortalConnection).filter(PortalConnection.portal_code == "linkedin").first()
    info = serialize_portal_connection(conn) if conn else {"dm_sending_permitted": False}
    if not info.get("dm_sending_permitted"):
        raise HTTPException(
            status_code=403,
            detail=(
                "LinkedIn personal 1:1 messaging permission is not granted on the current OAuth connection. "
                "Use 'Open Profile' + 'Copy Message' for permitted manual sending."
            ),
        )
    return {"ok": False, "detail": "Authorised partner messaging dispatch endpoint placeholder."}


# ---------------- GMAIL OAUTH, DRAFTS & APPROVED SENDING ----------------
@app.get("/api/gmail/status")
def get_gmail_connection_status(db: Session = Depends(get_db)):
    return gmail_service.get_gmail_status(db)


@app.get("/api/gmail/oauth/start")
def start_gmail_oauth(db: Session = Depends(get_db)):
    _require_outbound_enabled()
    try:
        return {"auth_url": gmail_service.start_gmail_oauth(db)}
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/gmail/oauth/callback")
def gmail_oauth_callback(state: str, code: str, db: Session = Depends(get_db)):
    try:
        status = gmail_service.finish_gmail_oauth(state=state, code=code, db=db)
        dash_url = settings.effective_dashboard_url
        return HTMLResponse(
            f"<html><body style='font-family:sans-serif;padding:24px;'>"
            f"<h2>Gmail Connected Successfully</h2>"
            f"<p>Connected account: <b>{status.get('account_email') or 'Authorized'}</b></p>"
            f"<p>Return to <a href='{dash_url}'>the dashboard</a>.</p></body></html>"
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/gmail/drafts")
def list_gmail_drafts(db: Session = Depends(get_db)):
    rows = db.query(GmailDraft).order_by(GmailDraft.created_at.desc()).all()
    return [
        {
            "job_id": e.job_id,
            "company": e.job.company if e.job else "",
            "job_title": e.job.title if e.job else "",
            "to_email": e.to_email,
            "subject": e.subject,
            "body": e.body,
            "resume_filename": e.resume_filename,
            "gmail_draft_id": e.gmail_draft_id,
            "gmail_message_id": e.gmail_message_id,
            "approval_status": e.approval_status,
            "status": e.status,
            "approved_at": e.approved_at.isoformat() if e.approved_at else None,
            "sent_at": e.sent_at.isoformat() if e.sent_at else None,
            "error_detail": e.error_detail,
        }
        for e in rows
    ]


@app.patch("/api/gmail/drafts/{job_id}")
def update_gmail_draft(job_id: str, payload: GmailDraftUpdateRequest, db: Session = Depends(get_db)):
    em = db.query(GmailDraft).filter(GmailDraft.job_id == job_id).first()
    if not em:
        raise HTTPException(status_code=404, detail="Email draft not found")
    if payload.to_email is not None:
        em.to_email = payload.to_email.strip() or None
        if em.to_email and em.status == "Missing Recruiter Email":
            em.status = "Approval Pending"
    if payload.subject is not None:
        em.subject = payload.subject
    if payload.body is not None:
        em.body = payload.body
    db.commit()
    sync_excel_workbook(db)
    return {"ok": True, "job_id": job_id, "status": em.status}


@app.post("/api/gmail/drafts/{job_id}/save-to-gmail")
def save_draft_to_gmail(job_id: str, db: Session = Depends(get_db)):
    _require_outbound_enabled()
    _require_active_system(db)
    em = db.query(GmailDraft).filter(GmailDraft.job_id == job_id).first()
    if not em:
        raise HTTPException(status_code=404, detail="Email draft not found")
    if not em.to_email:
        raise HTTPException(status_code=400, detail="Verified recruiter email is required (never guessed).")

    attachment_bytes = None
    attachment_filename = None
    if em.job and em.job.application:
        prof = db.query(CandidateProfile).filter(
            CandidateProfile.profile_code == em.job.application.selected_profile_code
        ).first()
        attachment_bytes, attachment_filename = get_resume_bytes_and_name(prof)

    try:
        draft_id = gmail_service.create_gmail_draft(
            to_email=em.to_email,
            subject=em.subject,
            body=em.body,
            attachment_bytes=attachment_bytes,
            attachment_filename=attachment_filename,
            db=db,
        )
        em.gmail_draft_id = draft_id
        em.status = "Gmail Draft Saved"
        em.error_detail = None
        db.commit()
        sync_excel_workbook(db)
        return {"ok": True, "gmail_draft_id": draft_id, "status": em.status}
    except Exception as exc:
        em.error_detail = str(exc)
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/gmail/drafts/{job_id}/approve-and-send")
def approve_and_send_gmail(job_id: str, db: Session = Depends(get_db)):
    _require_outbound_enabled()
    _require_active_system(db)
    em = db.query(GmailDraft).filter(GmailDraft.job_id == job_id).first()
    if not em:
        raise HTTPException(status_code=404, detail="Email draft not found")
    if not em.to_email:
        raise HTTPException(status_code=400, detail="Verified recruiter email is required before sending.")

    attachment_bytes = None
    attachment_filename = None
    if em.job and em.job.application:
        prof = db.query(CandidateProfile).filter(
            CandidateProfile.profile_code == em.job.application.selected_profile_code
        ).first()
        attachment_bytes, attachment_filename = get_resume_bytes_and_name(prof)

    try:
        now = datetime.now(timezone.utc)
        em.approval_status = "approved"
        em.approved_at = now
        msg_id = gmail_service.send_approved_gmail(
            to_email=em.to_email,
            subject=em.subject,
            body=em.body,
            approval_confirmed=True,
            gmail_draft_id=em.gmail_draft_id,
            attachment_bytes=attachment_bytes,
            attachment_filename=attachment_filename,
            db=db,
        )
        em.gmail_message_id = msg_id
        em.sent_at = now
        em.status = "Approved & Sent"
        em.error_detail = None

        if em.job:
            em.job.status = "Recruiter Contacted"
        rec = db.query(RecruiterContact).filter(RecruiterContact.job_id == job_id).first()
        if rec:
            rec.outreach_status = "Contacted via Email"
            rec.last_contacted_at = now

        db.commit()
        sync_excel_workbook(db)
        return {"ok": True, "gmail_message_id": msg_id, "status": em.status}
    except Exception as exc:
        em.error_detail = str(exc)
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------- EXCEL WORKBOOK (CLOUD DB STREAMING) ----------------
@app.get("/api/excel/info")
def excel_info(db: Session = Depends(get_db)):
    xlsx_bytes = build_excel_workbook_bytes(db)
    last_sync = get_setting(db, "last_excel_synced_at", "") or datetime.now(timezone.utc).isoformat()
    return {
        "filename": "Ramesh_AI_Job_Tracker.xlsx",
        "path": "Cloud Database Generated (Cross-Device Ready)",
        "exists": True,
        "size_bytes": len(xlsx_bytes),
        "last_synced_at": last_sync,
        "total_records": db.query(JobPosting).count(),
        "duplicates_blocked": db.query(DuplicateJobRecord).count(),
        "worksheets": WORKSHEET_NAMES,
    }


@app.get("/api/excel/preview")
def excel_preview(sheet: str = "Dashboard", limit: int = 25, db: Session = Depends(get_db)):
    from openpyxl import load_workbook

    if sheet not in WORKSHEET_NAMES:
        raise HTTPException(status_code=400, detail=f"Unknown worksheet '{sheet}'.")

    xlsx_bytes = build_excel_workbook_bytes(db)
    wb = load_workbook(BytesIO(xlsx_bytes), data_only=False, read_only=True)
    ws = wb[sheet]
    rows = []
    for idx, row in enumerate(ws.iter_rows(values_only=True)):
        if idx >= limit + 5:
            break
        rows.append(["" if v is None else str(v) for v in row])
    wb.close()
    return {"sheet": sheet, "rows": rows}


@app.post("/api/excel/sync")
def trigger_excel_sync(db: Session = Depends(get_db)):
    out = sync_excel_workbook(db)
    return {"ok": True, "path": out, "worksheets": WORKSHEET_NAMES}


@app.get("/api/excel/download")
def download_excel(db: Session = Depends(get_db)):
    xlsx_bytes = build_excel_workbook_bytes(db)
    return StreamingResponse(
        BytesIO(xlsx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="Ramesh_AI_Job_Tracker.xlsx"'},
    )


@app.get("/api/duplicates")
def list_duplicate_jobs(limit: int = 100, db: Session = Depends(get_db)):
    rows = db.query(DuplicateJobRecord).order_by(DuplicateJobRecord.detected_at.desc()).limit(limit).all()
    return [
        {
            "id": d.id,
            "matched_job_id": d.matched_job_id,
            "source": d.source,
            "title": d.title,
            "company": d.company,
            "location": d.location,
            "original_url": d.original_url,
            "apply_url": d.apply_url,
            "duplicate_reason": d.duplicate_reason,
            "detected_at": d.detected_at.isoformat() if d.detected_at else None,
        }
        for d in rows
    ]


@app.post("/api/jobs/{job_id}/toggle-save")
def toggle_saved_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(JobPosting).filter(JobPosting.job_id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    raw = get_setting(db, "saved_job_ids", "[]")
    try:
        saved = list(json.loads(raw))
    except Exception:
        saved = []
    if job_id in saved:
        saved.remove(job_id)
        is_saved = False
    else:
        saved.append(job_id)
        is_saved = True
    set_setting(db, "saved_job_ids", json.dumps(saved), "Saved job IDs bookmarked by user")
    return {"ok": True, "job_id": job_id, "is_saved": is_saved, "saved_job_ids": saved}


@app.get("/api/jobs/saved/list")
def get_saved_job_ids(db: Session = Depends(get_db)):
    raw = get_setting(db, "saved_job_ids", "[]")
    try:
        return {"saved_job_ids": list(json.loads(raw))}
    except Exception:
        return {"saved_job_ids": []}


@app.get("/api/notifications")
def get_notifications(db: Session = Depends(get_db)):
    items = []
    jobs = db.query(JobPosting).order_by(JobPosting.discovered_at.desc()).limit(25).all()
    for j in jobs:
        if j.discovered_at:
            items.append({
                "id": f"job-{j.job_id}",
                "type": "new_job",
                "title": f"New job discovered: {j.title}",
                "detail": f"{j.company} • {j.normalized_city} • {j.source}",
                "status": "info",
                "timestamp": j.discovered_at.isoformat(),
                "job_id": j.job_id,
            })
        if j.match_result and j.match_result.best_score >= 80:
            items.append({
                "id": f"match-{j.job_id}",
                "type": "high_match",
                "title": f"High-match job found ({j.match_result.best_score}%)",
                "detail": f"{j.title} at {j.company} ({j.match_result.classification})",
                "status": "success",
                "timestamp": (j.match_result.analyzed_at or j.discovered_at).isoformat(),
                "job_id": j.job_id,
            })
        if j.status == "Approval Pending":
            items.append({
                "id": f"approval-{j.job_id}",
                "type": "approval_pending",
                "title": "Application awaiting approval",
                "detail": f"{j.title} at {j.company} ({j.job_id})",
                "status": "warning",
                "timestamp": (j.application.updated_at if j.application else j.discovered_at).isoformat(),
                "job_id": j.job_id,
            })
        if j.application and j.application.follow_up_date:
            items.append({
                "id": f"followup-{j.job_id}",
                "type": "follow_up",
                "title": f"Recruiter follow-up scheduled ({j.application.follow_up_date})",
                "detail": f"{j.title} at {j.company} • {j.application.follow_up_status}",
                "status": "info",
                "timestamp": j.application.updated_at.isoformat(),
                "job_id": j.job_id,
            })
        if j.gmail_draft and j.gmail_draft.status in ("Approval Pending", "Gmail Draft Saved"):
            items.append({
                "id": f"email-{j.job_id}",
                "type": "email_draft",
                "title": f"Email draft prepared ({j.gmail_draft.status})",
                "detail": f"{j.gmail_draft.subject}",
                "status": "info",
                "timestamp": j.gmail_draft.updated_at.isoformat(),
                "job_id": j.job_id,
            })

    err_logs = db.query(MonitoringLog).filter(MonitoringLog.status == "failed").order_by(MonitoringLog.created_at.desc()).limit(10).all()
    for l in err_logs:
        items.append({
            "id": f"err-{l.id}",
            "type": "monitoring_error",
            "title": f"Monitoring error ({l.source})",
            "detail": l.message,
            "status": "error",
            "timestamp": l.created_at.isoformat(),
        })
    items.sort(key=lambda x: x.get("timestamp") or "", reverse=True)
    return items[:30]


# ---------------- MONITORING & 24/7 CLOUD SCHEDULER ----------------
@app.get("/api/monitoring/status")
def get_monitoring_status(db: Session = Depends(get_db)):
    ctrl = get_master_control_state(db)
    paused = ctrl["system_mode"] == "paused"
    cloud_verified = is_cloud_24x7_verified(db)
    last_success = get_setting(db, "last_successful_search", "")
    next_sched = get_setting(db, "next_scheduled_search", "")
    gmail_info = gmail_service.get_gmail_status(db)

    source_status = {}
    default_notes = {
        "LinkedIn": "Standby — Authorised OAuth/Job Alert ingestion & LinkedIn Job Post import",
        "Naukri": "Standby — Authorised Job Alert/Partner feed & manual handoff ready",
        "Foundit": "Standby — Authorised Job Alert & feed import ready",
        "Indeed": "Standby — Authorised RSS/Publisher/Alert import ready",
        "Instahyre": "Standby — Authorised Job Alert & feed import ready",
        "Cutshort": "Standby — Authorised Job Alert & feed import ready",
        "Wellfound": "Standby — Authorised Job Alert & feed import ready",
        "Hirist": "Standby — Authorised Job Alert & feed import ready",
        "Glassdoor": "Standby — Authorised Job Alert & feed import ready",
        "Company Careers": "Standby — 13 official Greenhouse/Lever/Ashby ATS boards + form assistant",
        "Firecrawl": "Standby — Firecrawl v2 (/v2/search, /v2/map, /v2/scrape, changeTracking) configured",
    }
    for src in JOB_SOURCES:
        latest = db.query(MonitoringLog).filter(MonitoringLog.source == src).order_by(MonitoringLog.created_at.desc()).first()
        source_status[src] = {
            "status": latest.status if latest else "standby",
            "message": latest.message if latest else default_notes[src],
            "last_run": latest.created_at.isoformat() if latest and latest.created_at else None,
        }

    return {
        "health_label": ctrl["status_banner"],
        "system_mode": ctrl["system_mode"],
        "monitoring_mode": settings.monitoring_mode,
        "public_discovery_only": settings.public_discovery_only,
        "app_env": settings.app_env,
        "paused": paused,
        "scheduler_running": scheduler.running,
        "cloud_deployment_verified": cloud_verified,
        "cloud_24x7_active": cloud_verified,
        "last_successful_search": last_success or None,
        "next_scheduled_search": next_sched or None,
        "scheduler_interval_minutes": int(get_setting(db, "scheduler_interval_minutes", str(settings.scheduler_interval_minutes)) or settings.scheduler_interval_minutes),
        "source_intervals": json.loads(get_setting(db, "source_intervals", json.dumps(DEFAULT_SOURCE_INTERVALS))),
        "source_connection_status": source_status,
        "source_accessibility": get_source_accessibility_report(db),
        "component_statuses": get_component_statuses(db, scheduler.running),
        "worker_status": {
            "state": get_setting(db, "worker_state", "standby"),
            "last_run_id": get_setting(db, "last_worker_run_id", "") or None,
            "last_trigger": get_setting(db, "last_worker_trigger", "") or None,
            "last_run_at": get_setting(db, "last_worker_at", "") or None,
            "last_duration_ms": int(get_setting(db, "last_worker_duration_ms", "0") or 0),
            "last_message": get_setting(db, "last_worker_message", "") or None,
        },
        "oauth_redirect_uris": {
            "gmail_local": settings.gmail_oauth_redirect_uri,
            "gmail_production": gmail_info.get("production_redirect_uri"),
            "gmail_effective": gmail_info.get("redirect_uri"),
            "linkedin_local": settings.linkedin_oauth_redirect_uri,
            "linkedin_production": (
                settings.linkedin_oauth_redirect_uri_prod.strip()
                or (
                    f"{settings.public_base_url.rstrip('/')}/api/connections/linkedin/oauth/callback"
                    if settings.public_base_url.startswith("https://")
                    else "Set PUBLIC_BASE_URL=https://... after Cloud Run deploy"
                )
            ),
        },
        "pending_applications": db.query(JobPosting).filter(JobPosting.status == "Approval Pending").count(),
    }


@app.post("/api/monitoring/control")
async def control_monitoring(action: str = Query(..., pattern="^(pause|resume|stop)$"), db: Session = Depends(get_db)):
    if action == "pause":
        return await pause_system(db)
    if action == "resume":
        return await resume_system(db)
    return await stop_all_automation(db)


@app.post("/api/monitoring/cloud-tick")
async def cloud_scheduler_tick(
    background_tasks: BackgroundTasks,
    async_worker: bool = False,
    x_scheduler_secret: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    if x_scheduler_secret != settings.cloud_scheduler_secret:
        raise HTTPException(status_code=403, detail="Invalid X-Scheduler-Secret")
    _require_active_system(db)
    if async_worker:
        set_setting(db, "worker_state", "running")
        set_setting(db, "last_worker_trigger", "cloud_scheduler")
        background_tasks.add_task(run_cloud_worker_once, "cloud_scheduler")
        return {"ok": True, "queued": True, "worker_state": "running", "trigger_type": "cloud_scheduler"}
    try:
        return await run_discovery_cycle(db, trigger_type="cloud_scheduler")
    except StandbyBlockedError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.post("/api/monitoring/cloud-worker-trigger")
async def cloud_worker_trigger(
    background_tasks: BackgroundTasks,
    x_scheduler_secret: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    if x_scheduler_secret != settings.cloud_scheduler_secret:
        raise HTTPException(status_code=403, detail="Invalid X-Scheduler-Secret")
    _require_active_system(db)
    set_setting(db, "worker_state", "running")
    set_setting(db, "last_worker_trigger", "cloud_worker")
    background_tasks.add_task(run_cloud_worker_once, "cloud_worker")
    return {"ok": True, "queued": True, "worker_state": "running", "trigger_type": "cloud_worker"}


@app.get("/api/monitoring/logs")
def get_monitoring_logs(limit: int = 100, db: Session = Depends(get_db)):
    logs = db.query(MonitoringLog).order_by(MonitoringLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "run_id": l.run_id,
            "source": l.source,
            "trigger_type": l.trigger_type,
            "status": l.status,
            "jobs_found": l.jobs_found,
            "new_jobs": l.new_jobs,
            "duplicates_skipped": l.duplicates_skipped,
            "rejected_location": l.rejected_location,
            "expired_jobs": l.expired_jobs,
            "duration_ms": l.duration_ms,
            "message": l.message,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]


# ---------------- FIRECRAWL WEB DATA API ----------------
@app.get("/api/firecrawl/status")
def firecrawl_status(db: Session = Depends(get_db)):
    return get_firecrawl_summary(db)


@app.post("/api/firecrawl/monitor")
async def firecrawl_monitor_urls(db: Session = Depends(get_db)):
    try:
        res = await monitor_tracked_urls_with_firecrawl(db)
        sync_excel_workbook(db)
        return res
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------- SETTINGS ----------------
@app.get("/api/settings")
def get_system_settings(db: Session = Depends(get_db)):
    return {
        "ai_matching_enabled": is_ai_matching_enabled(db),
        "gemini_configured": bool(get_active_gemini_key(db)),
        "gemini_model": settings.gemini_model,
        "firecrawl_configured": bool(get_active_firecrawl_key(db)),
        "firecrawl_watch_urls": json.loads(
            get_setting(db, "firecrawl_watch_urls", json.dumps(DEFAULT_FIRECRAWL_WATCH_URLS))
        ),
        "naukri_alert_feed_urls": get_setting(db, "naukri_alert_feed_urls", settings.naukri_alert_feed_urls),
        "foundit_alert_feed_urls": get_setting(db, "foundit_alert_feed_urls", settings.foundit_alert_feed_urls),
        "indeed_rss_feeds": get_setting(db, "indeed_rss_feeds", settings.indeed_rss_feeds),
        "instahyre_alert_feed_urls": get_setting(db, "instahyre_alert_feed_urls", settings.instahyre_alert_feed_urls),
        "cutshort_alert_feed_urls": get_setting(db, "cutshort_alert_feed_urls", settings.cutshort_alert_feed_urls),
        "wellfound_alert_feed_urls": get_setting(db, "wellfound_alert_feed_urls", settings.wellfound_alert_feed_urls),
        "hirist_alert_feed_urls": get_setting(db, "hirist_alert_feed_urls", settings.hirist_alert_feed_urls),
        "glassdoor_alert_feed_urls": get_setting(db, "glassdoor_alert_feed_urls", settings.glassdoor_alert_feed_urls),
        "company_career_boards": get_setting(db, "company_career_boards", json.dumps(DEFAULT_COMPANY_BOARDS, indent=2)),
        "scheduler_interval_minutes": int(get_setting(db, "scheduler_interval_minutes", "45") or 45),
        "source_intervals": json.loads(get_setting(db, "source_intervals", json.dumps(DEFAULT_SOURCE_INTERVALS))),
        "allowed_cities": list(settings.allowed_cities),
        "expected_salary_lpa": settings.expected_salary_lpa,
        "portfolio_url": settings.candidate_portfolio,
    }


@app.put("/api/settings")
def update_system_settings(payload: SettingsUpdateRequest, db: Session = Depends(get_db)):
    if payload.ai_matching_enabled is not None:
        set_setting(db, "ai_matching_enabled", "true" if payload.ai_matching_enabled else "false", "Enable Gemini AI matching")
    if payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        set_setting(db, "gemini_api_key", payload.gemini_api_key.strip(), "Gemini API key")
    if payload.firecrawl_api_key is not None and payload.firecrawl_api_key.strip():
        set_setting(db, "firecrawl_api_key", payload.firecrawl_api_key.strip(), "Firecrawl API key")
    if payload.firecrawl_watch_urls is not None:
        set_setting(db, "firecrawl_watch_urls", json.dumps(payload.firecrawl_watch_urls, indent=2), "Watched URLs for Firecrawl changeTracking")
    for field_name in (
        "naukri_alert_feed_urls",
        "foundit_alert_feed_urls",
        "indeed_rss_feeds",
        "instahyre_alert_feed_urls",
        "cutshort_alert_feed_urls",
        "wellfound_alert_feed_urls",
        "hirist_alert_feed_urls",
        "glassdoor_alert_feed_urls",
    ):
        val = getattr(payload, field_name)
        if val is not None:
            set_setting(db, field_name, val.strip())
    if payload.company_career_boards is not None:
        json.loads(payload.company_career_boards)
        set_setting(db, "company_career_boards", payload.company_career_boards)
    if payload.scheduler_interval_minutes is not None:
        val = max(15, min(120, payload.scheduler_interval_minutes))
        set_setting(db, "scheduler_interval_minutes", str(val))
    if payload.source_intervals is not None:
        set_setting(db, "source_intervals", json.dumps(payload.source_intervals, indent=2))
    sync_excel_workbook(db)
    return {"ok": True}


# ---------------- PRODUCTION SPA SERVING (CLOUD RUN SINGLE-CONTAINER) ----------------
_FRONTEND_DIST = Path(settings.frontend_dist_dir)
if _FRONTEND_DIST.exists() and (_FRONTEND_DIST / "index.html").exists():
    _assets_dir = _FRONTEND_DIST / "assets"
    if _assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="frontend_assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        candidate = _FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))
