from datetime import datetime, timezone
import json
import re
from typing import Any, Callable, Optional
from urllib.parse import urlparse
import uuid

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.connectors.base import (
    RawJobItem,
    extract_experience,
    extract_legitimate_recruiter_info,
    extract_salary,
)
from app.models import FirecrawlRequestLog, JobPosting, MonitoringLog, SystemSetting
from app.services.location_filter import is_target_design_role


FIRECRAWL_JOB_SCHEMA = {
    "type": "object",
    "properties": {
        "job_title": {"type": "string"},
        "company_name": {"type": "string"},
        "company_website": {"type": "string"},
        "job_description": {"type": "string"},
        "required_skills": {"type": "array", "items": {"type": "string"}},
        "required_experience": {"type": "string"},
        "location": {"type": "string"},
        "work_arrangement": {"type": "string"},
        "salary_range": {"type": "string"},
        "posted_date": {"type": "string"},
        "application_url": {"type": "string"},
    },
}

DEFAULT_FIRECRAWL_SEARCH_QUERIES = [
    '(site:boards.greenhouse.io OR site:jobs.lever.co OR site:jobs.ashbyhq.com) ("UI/UX Designer" OR "Product Designer" OR "UX Designer" OR "AI Product Designer" OR "AI UX Designer") (Bangalore OR Bengaluru OR Chennai)',
    '(site:linkedin.com/jobs/view OR site:naukri.com/job-listings OR site:foundit.in/job OR site:in.indeed.com/viewjob) ("UI/UX Designer" OR "Product Designer" OR "AI Product Designer") (Bangalore OR Bengaluru OR Chennai)',
    '(site:instahyre.com OR site:cutshort.io OR site:wellfound.com OR site:hirist.tech OR site:glassdoor.co.in) ("UI/UX Designer" OR "Product Designer" OR "UX Designer") (Bangalore OR Bengaluru OR Chennai)',
    '("UI/UX Designer" OR "Product Designer" OR "Senior UI/UX Designer" OR "AI Product Designer") careers (Bangalore OR Bengaluru OR Chennai) -site:linkedin.com/in',
]

DEFAULT_FIRECRAWL_WATCH_URLS = [
    "https://boards.greenhouse.io/razorpaysoftwareprivatelimited",
    "https://jobs.lever.co/cred",
    "https://jobs.lever.co/meesho",
    "https://boards.greenhouse.io/freshworks",
    "https://boards.greenhouse.io/postman",
]

_RESTRICTED_URL_PATTERNS = re.compile(
    r"(linkedin\.com/in/|linkedin\.com/messaging|linkedin\.com/mynetwork|"
    r"naukri\.com/mnjuser|my\.indeed\.com|accounts\.google\.com|/login|/signin|/auth/)",
    re.IGNORECASE,
)


def get_active_firecrawl_key(db: Session | None = None) -> str:
    if db is not None:
        row = db.query(SystemSetting).filter(SystemSetting.key == "firecrawl_api_key").first()
        if row and row.value.strip():
            return row.value.strip()
    return settings.firecrawl_api_key.strip()


def is_restricted_portal_url(url: str) -> tuple[bool, str]:
    u = (url or "").strip()
    if not u.startswith(("http://", "https://")):
        return True, "URL must start with http:// or https://"
    if _RESTRICTED_URL_PATTERNS.search(u):
        return True, "Restricted/authenticated URL skipped to respect website terms and privacy."
    return False, ""


def _require_active_or_mock(db: Session, mock_transport: Any = None) -> None:
    if mock_transport is not None:
        return
    mode_row = db.query(SystemSetting).filter(SystemSetting.key == "system_mode").first()
    app_row = db.query(SystemSetting).filter(SystemSetting.key == "explicitly_approved").first()
    mode = mode_row.value if mode_row else "standby"
    approved = (app_row.value if app_row else "false") == "true"
    if mode in ("standby", "stopped") or not approved:
        raise PermissionError(
            "System is in STANDBY MODE. Live Firecrawl API requests are blocked until explicit activation."
        )


def _infer_work_arrangement(text: str) -> str:
    t = (text or "").lower()
    if "hybrid" in t:
        return "Hybrid"
    if "remote" in t or "work from home" in t:
        return "Remote"
    if "on-site" in t or "onsite" in t or "in-office" in t:
        return "On-site"
    return "Not disclosed"


def _extract_skills_from_text(text: str) -> list[str]:
    vocab = [
        "Figma", "Framer", "Adobe XD", "Photoshop", "Illustrator", "Balsamiq",
        "Sketch", "Wireframing", "Prototyping", "User Research", "Design Systems",
        "UI Design", "UX Design", "Information Architecture", "Usability Testing",
        "SaaS", "Mobile App", "AI Product Design", "Interaction Design",
    ]
    tl = (text or "").lower()
    return [skill for skill in vocab if skill.lower() in tl]


def extract_job_from_firecrawl_payload(
    *,
    url: str,
    markdown: str = "",
    json_data: Optional[dict[str, Any]] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> Optional[RawJobItem]:
    """Extract structured job fields strictly from Firecrawl response without inventing missing data."""
    meta = metadata or {}
    jd = json_data or {}
    text = (jd.get("job_description") or markdown or meta.get("description") or "").strip()
    title = (jd.get("job_title") or meta.get("title") or "").strip()
    # Clean common ATS title suffixes like "UI/UX Designer - Acme | Lever"
    if " - " in title and len(title.split(" - ")[0]) >= 5 and is_target_design_role(title.split(" - ")[0]):
        title = title.split(" - ")[0].strip()

    if not title or not is_target_design_role(title):
        return None

    parsed_url = urlparse(url)
    domain = parsed_url.netloc.lower()
    company = (jd.get("company_name") or "").strip()
    if not company:
        if "greenhouse.io" in domain or "lever.co" in domain or "ashbyhq.com" in domain:
            parts = [p for p in parsed_url.path.split("/") if p]
            company = parts[0].replace("-", " ").title() if parts else domain
        else:
            company = domain.replace("www.", "").split(".")[0].title()

    location = (jd.get("location") or "").strip()
    if not location:
        loc_match = re.search(r"\b(Bangalore|Bengaluru|Chennai)\b", f"{title} {text[:1500]}", re.IGNORECASE)
        location = loc_match.group(1) if loc_match else "Unspecified"

    skills = jd.get("required_skills")
    if not isinstance(skills, list) or not skills:
        skills = _extract_skills_from_text(text)

    exp = (jd.get("required_experience") or "").strip() or extract_experience(text)
    sal = (jd.get("salary_range") or "").strip() or extract_salary(text)
    work_arr = (jd.get("work_arrangement") or "").strip() or _infer_work_arrangement(f"{location} {text[:1000]}")
    posted_date = (jd.get("posted_date") or meta.get("publishedTime") or None)
    if posted_date:
        posted_date = str(posted_date)[:64]

    company_site = (jd.get("company_website") or "").strip() or None
    apply_url = (jd.get("application_url") or "").strip() or url

    email, li_url = extract_legitimate_recruiter_info(text)

    return RawJobItem(
        source="Firecrawl",
        listing_kind="job_listing",
        apply_method="external_ats",
        apply_url=apply_url,
        title=title[:250],
        company=company[:250],
        company_website=company_site,
        required_skills=[str(s) for s in skills[:20]],
        work_arrangement=work_arr,
        posted_date=posted_date,
        source_website=domain,
        location=location[:250],
        original_url=url,
        description=text[:15000] if text else "No job description body extracted.",
        experience_required=exp,
        salary_text=sal,
        recruiter_email=email,
        recruiter_linkedin=li_url,
        raw_payload={"via": "firecrawl_v2", "source_domain": domain},
    )


class FirecrawlClient:
    """Server-side wrapper for official Firecrawl v2 REST API (https://docs.firecrawl.dev/)."""

    def __init__(self, api_key: str, base_url: str = "", transport: Any = None):
        self.api_key = api_key
        self.base_url = (base_url or settings.firecrawl_base_url).rstrip("/")
        self.transport = transport

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def _post(self, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=10.0),
            transport=self.transport,
        ) as client:
            resp = await client.post(f"{self.base_url}{path}", headers=self._headers(), json=payload)
            data = resp.json() if resp.content else {}
            return resp.status_code, data

    async def _get(self, path: str) -> tuple[int, dict[str, Any]]:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=10.0),
            transport=self.transport,
        ) as client:
            resp = await client.get(f"{self.base_url}{path}", headers=self._headers())
            data = resp.json() if resp.content else {}
            return resp.status_code, data

    async def search(self, query: str, limit: int = 8) -> tuple[int, dict[str, Any]]:
        return await self._post(
            "/search",
            {
                "query": query,
                "limit": limit,
                "scrapeOptions": {"formats": ["markdown"]},
            },
        )

    async def scrape(
        self,
        url: str,
        *,
        formats: Optional[list[Any]] = None,
    ) -> tuple[int, dict[str, Any]]:
        return await self._post(
            "/scrape",
            {
                "url": url,
                "formats": formats or ["markdown", {"type": "json", "schema": FIRECRAWL_JOB_SCHEMA}],
            },
        )

    async def map_site(self, url: str, search: Optional[str] = None, limit: int = 30) -> tuple[int, dict[str, Any]]:
        body: dict[str, Any] = {"url": url, "limit": limit}
        if search:
            body["search"] = search
        return await self._post("/map", body)

    async def crawl(self, url: str, limit: int = 10) -> tuple[int, dict[str, Any]]:
        return await self._post(
            "/crawl",
            {
                "url": url,
                "limit": limit,
                "scrapeOptions": {"formats": ["markdown"]},
            },
        )

    async def get_crawl_status(self, crawl_id: str) -> tuple[int, dict[str, Any]]:
        return await self._get(f"/crawl/{crawl_id}")

    async def monitor_change_tracking(self, url: str) -> tuple[int, dict[str, Any]]:
        """Official Firecrawl v2 change monitoring via /v2/scrape changeTracking format."""
        return await self.scrape(url, formats=["markdown", "changeTracking"])


def log_firecrawl_request(
    db: Session,
    *,
    run_id: str,
    endpoint: str,
    status: str,
    target_url: Optional[str] = None,
    query: Optional[str] = None,
    http_status: Optional[int] = None,
    credits_used: int = 0,
    jobs_discovered: int = 0,
    jobs_extracted: int = 0,
    duplicates_skipped: int = 0,
    error_message: Optional[str] = None,
) -> FirecrawlRequestLog:
    row = FirecrawlRequestLog(
        run_id=run_id,
        endpoint=endpoint,
        target_url=target_url,
        query=query,
        status=status,
        http_status=http_status,
        credits_used=credits_used,
        jobs_discovered=jobs_discovered,
        jobs_extracted=jobs_extracted,
        duplicates_skipped=duplicates_skipped,
        error_message=error_message,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _extract_credits(resp_data: dict[str, Any], default_estimate: int = 1) -> int:
    if isinstance(resp_data.get("creditsUsed"), int):
        return resp_data["creditsUsed"]
    data = resp_data.get("data")
    if isinstance(data, dict):
        meta = data.get("metadata") or {}
        if isinstance(meta.get("creditsUsed"), int):
            return meta["creditsUsed"]
    return default_estimate


async def run_firecrawl_search_and_extract(
    db: Session,
    *,
    queries: Optional[list[str]] = None,
    map_urls: Optional[list[str]] = None,
    run_id: Optional[str] = None,
    mock_transport: Any = None,
) -> dict[str, Any]:
    """Execute Firecrawl /v2/search + /v2/map + /v2/scrape job discovery.

    Strictly refuses live calls in STANDBY MODE unless mock_transport is supplied for tests.
    """
    _require_active_or_mock(db, mock_transport=mock_transport)
    api_key = get_active_firecrawl_key(db)
    if not api_key and mock_transport is None:
        raise ValueError("FIRECRAWL_API_KEY is not configured in server environment or Settings.")

    rid = run_id or f"FC-{uuid.uuid4().hex[:8].upper()}"
    client = FirecrawlClient(api_key=api_key or "fc-mock-test", transport=mock_transport)
    raw_items: list[RawJobItem] = []
    total_credits = 0
    candidate_urls: list[str] = []

    for q in (queries or DEFAULT_FIRECRAWL_SEARCH_QUERIES):
        status_code, data = await client.search(q, limit=8)
        credits = _extract_credits(data, default_estimate=2 if status_code == 200 else 0)
        total_credits += credits
        if status_code >= 400 or data.get("success") is False:
            log_firecrawl_request(
                db, run_id=rid, endpoint="/v2/search", query=q, status="failed",
                http_status=status_code, credits_used=credits,
                error_message=str(data.get("error") or f"HTTP {status_code}"),
            )
            continue

        results = data.get("data") or []
        if isinstance(results, dict):
            results = results.get("web") or []

        extracted_here = 0
        for item in results:
            u = (item.get("url") or "").strip()
            restricted, _ = is_restricted_portal_url(u)
            if not u or restricted:
                continue
            parsed = extract_job_from_firecrawl_payload(
                url=u,
                markdown=item.get("markdown") or item.get("description") or "",
                metadata={"title": item.get("title"), "description": item.get("description")},
            )
            if parsed:
                raw_items.append(parsed)
                extracted_here += 1
            else:
                candidate_urls.append(u)

        log_firecrawl_request(
            db, run_id=rid, endpoint="/v2/search", query=q, status="success",
            http_status=status_code, credits_used=credits,
            jobs_discovered=len(results), jobs_extracted=extracted_here,
        )

    for base_url in (map_urls or []):
        restricted, reason = is_restricted_portal_url(base_url)
        if restricted:
            log_firecrawl_request(
                db, run_id=rid, endpoint="/v2/map", target_url=base_url,
                status="skipped_restricted", error_message=reason,
            )
            continue

        status_code, data = await client.map_site(base_url, search="designer", limit=20)
        credits = _extract_credits(data, default_estimate=1 if status_code == 200 else 0)
        total_credits += credits
        if status_code >= 400 or data.get("success") is False:
            log_firecrawl_request(
                db, run_id=rid, endpoint="/v2/map", target_url=base_url, status="failed",
                http_status=status_code, credits_used=credits,
                error_message=str(data.get("error") or f"HTTP {status_code}"),
            )
            continue

        links = data.get("links") or data.get("data") or []
        discovered_links = []
        for l in links:
            u = l.get("url") if isinstance(l, dict) else str(l)
            if u and not is_restricted_portal_url(u)[0]:
                discovered_links.append(u)
        candidate_urls.extend(discovered_links[:10])
        log_firecrawl_request(
            db, run_id=rid, endpoint="/v2/map", target_url=base_url, status="success",
            http_status=status_code, credits_used=credits, jobs_discovered=len(discovered_links),
        )

    # Scrape discovered candidate job pages (deduplicated before scraping to conserve credits)
    seen_scrape: set[str] = {it.original_url for it in raw_items}
    for u in candidate_urls[:12]:
        if u in seen_scrape:
            continue
        seen_scrape.add(u)
        status_code, data = await client.scrape(u)
        credits = _extract_credits(data, default_estimate=5 if status_code == 200 else 0)
        total_credits += credits
        if status_code >= 400 or data.get("success") is False:
            req_status = "restricted_or_incomplete" if status_code in (401, 403, 429) else "failed"
            log_firecrawl_request(
                db, run_id=rid, endpoint="/v2/scrape", target_url=u, status=req_status,
                http_status=status_code, credits_used=credits,
                error_message=str(data.get("error") or f"HTTP {status_code} (access restricted or incomplete)"),
            )
            continue

        payload = data.get("data") or {}
        md_lower = (payload.get("markdown") or "").lower()
        if any(marker in md_lower for marker in ("verify you are human", "captcha", "sign in to view", "log in to continue")):
            log_firecrawl_request(
                db, run_id=rid, endpoint="/v2/scrape", target_url=u, status="restricted_or_incomplete",
                http_status=status_code, credits_used=credits,
                error_message="Public page gated by login/CAPTCHA; skipped without bypassing.",
            )
            continue
        parsed = extract_job_from_firecrawl_payload(
            url=u,
            markdown=payload.get("markdown") or "",
            json_data=payload.get("json") or {},
            metadata=payload.get("metadata") or {},
        )
        log_firecrawl_request(
            db, run_id=rid, endpoint="/v2/scrape", target_url=u, status="success",
            http_status=status_code, credits_used=credits,
            jobs_discovered=1, jobs_extracted=1 if parsed else 0,
        )
        if parsed:
            raw_items.append(parsed)

    return {
        "run_id": rid,
        "credits_used": total_credits,
        "items": raw_items,
    }


async def monitor_tracked_urls_with_firecrawl(
    db: Session,
    *,
    urls: Optional[list[str]] = None,
    mock_transport: Any = None,
) -> dict[str, Any]:
    """Check selected public career pages & tracked job URLs via Firecrawl v2 changeTracking."""
    _require_active_or_mock(db, mock_transport=mock_transport)
    api_key = get_active_firecrawl_key(db)
    if not api_key and mock_transport is None:
        raise ValueError("FIRECRAWL_API_KEY is not configured in server environment or Settings.")

    rid = f"FCMON-{uuid.uuid4().hex[:8].upper()}"
    client = FirecrawlClient(api_key=api_key or "fc-mock-test", transport=mock_transport)

    if urls is None:
        watch_row = db.query(SystemSetting).filter(SystemSetting.key == "firecrawl_watch_urls").first()
        urls = json.loads(watch_row.value) if watch_row and watch_row.value else DEFAULT_FIRECRAWL_WATCH_URLS

    now = datetime.now(timezone.utc)
    checked = []
    total_credits = 0
    expired_count = 0

    for u in urls:
        restricted, reason = is_restricted_portal_url(u)
        if restricted:
            log_firecrawl_request(
                db, run_id=rid, endpoint="/v2/scrape (changeTracking)", target_url=u,
                status="skipped_restricted", error_message=reason,
            )
            checked.append({"url": u, "status": "skipped_restricted", "reason": reason})
            continue

        status_code, data = await client.monitor_change_tracking(u)
        credits = _extract_credits(data, default_estimate=1 if status_code == 200 else 0)
        total_credits += credits

        if status_code >= 400 or data.get("success") is False:
            log_firecrawl_request(
                db, run_id=rid, endpoint="/v2/scrape (changeTracking)", target_url=u,
                status="failed", http_status=status_code, credits_used=credits,
                error_message=str(data.get("error") or f"HTTP {status_code}"),
            )
            checked.append({"url": u, "status": "failed", "http_status": status_code})
            continue

        payload = data.get("data") or {}
        ct = payload.get("changeTracking") or {}
        change_status = ct.get("changeStatus") or ("removed" if status_code in (404, 410) else "same")

        # Update any matching job records in DB
        matching_jobs = (
            db.query(JobPosting)
            .filter((JobPosting.original_url == u) | (JobPosting.apply_url == u))
            .all()
        )
        for job in matching_jobs:
            job.last_checked_at = now
            job.change_status = change_status
            if change_status == "removed":
                job.is_expired = True
                expired_count += 1

        db.commit()
        log_firecrawl_request(
            db, run_id=rid, endpoint="/v2/scrape (changeTracking)", target_url=u,
            status="success", http_status=status_code, credits_used=credits,
        )
        checked.append({
            "url": u,
            "status": "success",
            "change_status": change_status,
            "credits_used": credits,
            "last_checked_at": now.isoformat(),
        })

    db.add(
        MonitoringLog(
            run_id=rid,
            source="Firecrawl",
            trigger_type="change_tracking",
            status="success",
            jobs_found=len(checked),
            expired_jobs=expired_count,
            message=f"Checked {len(checked)} watched URL(s) via Firecrawl changeTracking; creditsUsed={total_credits}.",
        )
    )
    db.commit()
    return {
        "run_id": rid,
        "credits_used": total_credits,
        "expired_detected": expired_count,
        "checked": checked,
    }


def get_firecrawl_summary(db: Session) -> dict[str, Any]:
    logs = db.query(FirecrawlRequestLog).order_by(FirecrawlRequestLog.created_at.desc()).limit(100).all()
    fc_jobs = db.query(JobPosting).filter(JobPosting.source == "Firecrawl").all()
    watch_row = db.query(SystemSetting).filter(SystemSetting.key == "firecrawl_watch_urls").first()
    watch_urls = json.loads(watch_row.value) if watch_row and watch_row.value else DEFAULT_FIRECRAWL_WATCH_URLS

    return {
        "api_key_configured": bool(get_active_firecrawl_key(db)),
        "base_url": settings.firecrawl_base_url,
        "discovered_jobs_count": len(fc_jobs),
        "total_credits_used": sum(l.credits_used for l in logs),
        "successful_requests": sum(1 for l in logs if l.status == "success"),
        "failed_requests": sum(1 for l in logs if l.status == "failed"),
        "duplicates_skipped": sum(l.duplicates_skipped for l in logs),
        "watch_urls": watch_urls,
        "recent_requests": [
            {
                "id": l.id,
                "run_id": l.run_id,
                "endpoint": l.endpoint,
                "target_url": l.target_url,
                "query": l.query,
                "status": l.status,
                "http_status": l.http_status,
                "credits_used": l.credits_used,
                "jobs_discovered": l.jobs_discovered,
                "jobs_extracted": l.jobs_extracted,
                "duplicates_skipped": l.duplicates_skipped,
                "error_message": l.error_message,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs[:25]
        ],
    }
