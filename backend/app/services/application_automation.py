from datetime import datetime, timezone
import json
import re
from typing import Any

from bs4 import BeautifulSoup
import httpx
from sqlalchemy.orm import Session

from app.models import ApplicationRecord, JobPosting
from app.services.discovery_runner import get_setting
from app.services.firecrawl_service import FirecrawlClient, get_active_firecrawl_key, is_restricted_portal_url


_BLOCKER_PATTERNS = re.compile(
    r"(captcha|recaptcha|hcaptcha|turnstile|one[- ]time password|enter otp|verify you are human|cloudflare|sign in to apply)",
    re.IGNORECASE,
)


def _detect_ats_platform(url: str) -> str:
    u = (url or "").lower()
    if "greenhouse.io" in u:
        return "greenhouse"
    if "lever.co" in u:
        return "lever"
    if "ashbyhq.com" in u:
        return "ashby"
    if "workday" in u or "myworkdayjobs" in u:
        return "workday"
    if "naukri.com" in u:
        return "naukri"
    if "linkedin.com" in u:
        return "linkedin"
    return "custom_company_site"


async def inspect_external_application_page(url: str, db: Session | None = None) -> dict[str, Any]:
    """Verify vacancy status and extract supported application fields safely.

    Detects CAPTCHA, OTP, login walls, or closed vacancies and pauses cleanly.
    Uses Firecrawl /v2/scrape for clean form/markdown extraction when configured & permitted.
    """
    ats = _detect_ats_platform(url)
    html = ""
    restricted, reason = is_restricted_portal_url(url)
    fc_key = get_active_firecrawl_key(db) if db is not None else ""
    if fc_key and not restricted:
        try:
            client = FirecrawlClient(api_key=fc_key)
            sc, data = await client.scrape(url, formats=["html", "markdown"])
            if sc in (404, 410):
                return {
                    "vacancy_active": False,
                    "ats_platform": ats,
                    "pause_reason": f"Vacancy appears closed/expired (HTTP {sc}).",
                    "supported_fields": [],
                    "requires_manual_handoff": True,
                }
            if sc == 200 and isinstance(data.get("data"), dict):
                html = data["data"].get("html") or data["data"].get("markdown") or ""
        except Exception:
            html = ""

    if not html:
        try:
            async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
                resp = await client.get(url, headers={"User-Agent": "RameshJobAssistant/1.0"})
        except Exception as exc:
            return {
                "vacancy_active": False,
                "ats_platform": ats,
                "pause_reason": f"Could not reach application URL: {exc}",
                "supported_fields": [],
                "requires_manual_handoff": True,
            }

        if resp.status_code in (404, 410):
            return {
                "vacancy_active": False,
                "ats_platform": ats,
                "pause_reason": f"Vacancy appears closed/expired (HTTP {resp.status_code}).",
                "supported_fields": [],
                "requires_manual_handoff": True,
            }
        html = resp.text or ""
    if _BLOCKER_PATTERNS.search(html):
        return {
            "vacancy_active": True,
            "ats_platform": ats,
            "pause_reason": "Verification gate detected (CAPTCHA / OTP / Sign-in wall). Manual candidate participation required.",
            "supported_fields": [],
            "requires_manual_handoff": True,
        }

    soup = BeautifulSoup(html, "html.parser")
    fields = []
    for inp in soup.find_all(["input", "textarea", "select"]):
        name = inp.get("name") or inp.get("id") or inp.get("placeholder")
        ftype = inp.get("type") or inp.name
        if name and ftype != "hidden":
            fields.append({"name": str(name)[:80], "type": str(ftype)[:30]})

    return {
        "vacancy_active": True,
        "ats_platform": ats,
        "pause_reason": None,
        "supported_fields": fields[:25],
        "requires_manual_handoff": ats not in ("greenhouse", "lever"),
    }


async def execute_approved_application(db: Session, job_id: str, dry_run: bool = False) -> dict[str, Any]:
    """Execute permitted application steps ONLY after explicit individual approval & active mode.

    Never submits before individual job approval. Never marks submitted without confirmation.
    """
    mode = get_setting(db, "system_mode", "standby")
    approved_global = get_setting(db, "explicitly_approved", "false") == "true"
    if not dry_run and (mode in ("standby", "stopped") or not approved_global):
        raise PermissionError("System is in STANDBY MODE. Activate automation before executing external submissions.")

    job = db.query(JobPosting).filter(JobPosting.job_id == job_id).first()
    if not job or not job.application:
        raise ValueError(f"Prepared application record for '{job_id}' not found.")

    app_rec: ApplicationRecord = job.application
    if app_rec.approval_status != "approved":
        raise PermissionError(
            f"Job '{job_id}' requires individual application approval before submission steps can run."
        )

    target_url = app_rec.application_url or job.apply_url or job.original_url
    steps_log = json.loads(app_rec.execution_log_json or "[]")
    now_iso = datetime.now(timezone.utc).isoformat()

    if dry_run:
        inspection = {
            "vacancy_active": True,
            "ats_platform": _detect_ats_platform(target_url),
            "pause_reason": None,
            "supported_fields": [{"name": "full_name", "type": "text"}, {"name": "email", "type": "email"}, {"name": "resume", "type": "file"}],
            "requires_manual_handoff": True,
        }
    else:
        inspection = await inspect_external_application_page(target_url, db=db)

    steps_log.append({
        "timestamp": now_iso,
        "action": "inspect_application_page",
        "url": target_url,
        "ats": inspection["ats_platform"],
        "vacancy_active": inspection["vacancy_active"],
        "pause_reason": inspection["pause_reason"],
    })

    app_rec.vacancy_verified = bool(inspection["vacancy_active"])
    if not inspection["vacancy_active"]:
        job.is_expired = True
        app_rec.pause_reason = inspection["pause_reason"]
        app_rec.submission_mode = "manual_handoff"
        app_rec.execution_log_json = json.dumps(steps_log)
        db.commit()
        return {"status": "paused_expired", "pause_reason": app_rec.pause_reason, "steps": steps_log}

    if inspection["pause_reason"]:
        app_rec.pause_reason = inspection["pause_reason"]
        app_rec.submission_mode = "manual_handoff"
        app_rec.execution_log_json = json.dumps(steps_log)
        db.commit()
        return {"status": "paused_needs_user", "pause_reason": app_rec.pause_reason, "steps": steps_log}

    # For portals without open unauthenticated submit APIs (LinkedIn Easy Apply, Naukri, custom portals),
    # prepare verified handoff and require confirmation reference before marking Application Submitted.
    app_rec.pause_reason = (
        f"Prepared for {inspection['ats_platform']}. Complete final portal submit / verification at the link and record confirmation reference."
    )
    app_rec.submission_mode = "assisted_ats" if inspection["ats_platform"] in ("greenhouse", "lever", "ashby") else "manual_handoff"
    app_rec.execution_log_json = json.dumps(steps_log)
    db.commit()

    return {
        "status": "ready_for_confirmed_submit",
        "ats_platform": inspection["ats_platform"],
        "target_url": target_url,
        "supported_fields": inspection["supported_fields"],
        "pause_reason": app_rec.pause_reason,
        "steps": steps_log,
    }


def record_submission_confirmation(
    db: Session,
    job_id: str,
    confirmation_ref: str,
    notes: str = "",
) -> JobPosting:
    job = db.query(JobPosting).filter(JobPosting.job_id == job_id).first()
    if not job or not job.application:
        raise ValueError("Application not found.")
    if job.application.approval_status != "approved":
        raise PermissionError("Cannot confirm submission before individual application approval.")
    if not confirmation_ref or not confirmation_ref.strip():
        raise ValueError("A confirmation reference or receipt note is required before marking Application Submitted.")

    now = datetime.now(timezone.utc)
    job.application.external_confirmation_ref = confirmation_ref.strip()
    job.application.submitted_at = now
    job.application.pause_reason = None
    if notes:
        job.application.notes = notes
    logs = json.loads(job.application.execution_log_json or "[]")
    logs.append({"timestamp": now.isoformat(), "action": "submission_confirmed", "ref": confirmation_ref.strip()})
    job.application.execution_log_json = json.dumps(logs)
    job.status = "Application Submitted"
    db.commit()
    db.refresh(job)
    return job
