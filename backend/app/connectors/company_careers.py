import json
from typing import Any

import httpx

from app.connectors.base import (
    ConnectorResult,
    RawJobItem,
    extract_experience,
    extract_legitimate_recruiter_info,
    extract_salary,
    html_to_text,
)
from app.services.location_filter import is_target_design_role


# Official public ATS job board feeds (Greenhouse, Lever, Ashby) for tech/product companies
# Users can add or modify boards in Settings -> Company Career Boards.
DEFAULT_COMPANY_BOARDS = [
    {"company": "Razorpay", "ats": "greenhouse", "board_token": "razorpaysoftwareprivatelimited"},
    {"company": "Groww", "ats": "lever", "board_token": "groww"},
    {"company": "CRED", "ats": "lever", "board_token": "cred"},
    {"company": "Postman", "ats": "greenhouse", "board_token": "postman"},
    {"company": "BrowserStack", "ats": "greenhouse", "board_token": "browserstack"},
    {"company": "Freshworks", "ats": "greenhouse", "board_token": "freshworks"},
    {"company": "Chargebee", "ats": "lever", "board_token": "chargebee"},
    {"company": "PhonePe", "ats": "greenhouse", "board_token": "phonepe"},
    {"company": "Zeta", "ats": "lever", "board_token": "zeta"},
    {"company": "Meesho", "ats": "lever", "board_token": "meesho"},
    {"company": "Jupiter", "ats": "lever", "board_token": "jupiter"},
    {"company": "Kissflow", "ats": "greenhouse", "board_token": "kissflow"},
    {"company": "SuperOps", "ats": "ashby", "board_token": "superops"},
]


async def _fetch_greenhouse_board(client: httpx.AsyncClient, company: str, token: str) -> list[RawJobItem]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
    resp = await client.get(url)
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    data = resp.json()
    items: list[RawJobItem] = []
    for job in data.get("jobs", []):
        title = (job.get("title") or "").strip()
        if not is_target_design_role(title):
            continue
        loc = ((job.get("location") or {}).get("name") or "").strip()
        desc = html_to_text(job.get("content") or "")
        email, li_url = extract_legitimate_recruiter_info(desc)
        items.append(
            RawJobItem(
                source="Company Careers",
                title=title,
                company=company,
                location=loc,
                original_url=job.get("absolute_url") or url,
                description=desc,
                external_id=str(job.get("id") or ""),
                experience_required=extract_experience(desc),
                salary_text=extract_salary(desc),
                recruiter_email=email,
                recruiter_linkedin=li_url,
                raw_payload={"ats": "greenhouse", "board": token, "id": job.get("id")},
            )
        )
    return items


async def _fetch_lever_board(client: httpx.AsyncClient, company: str, token: str) -> list[RawJobItem]:
    url = f"https://api.lever.co/v0/postings/{token}?mode=json"
    resp = await client.get(url)
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    postings: list[dict[str, Any]] = resp.json()
    items: list[RawJobItem] = []
    for job in postings:
        title = (job.get("text") or "").strip()
        if not is_target_design_role(title):
            continue
        cats = job.get("categories") or {}
        loc = (cats.get("location") or "").strip()
        all_locs = cats.get("allLocations") or []
        if not loc and all_locs:
            loc = ", ".join(str(x) for x in all_locs)
        desc_parts = [job.get("descriptionPlain") or html_to_text(job.get("description") or "")]
        for lst in job.get("lists") or []:
            desc_parts.append(f"{lst.get('text', '')}: {html_to_text(lst.get('content', ''))}")
        desc = " ".join(p for p in desc_parts if p).strip()
        email, li_url = extract_legitimate_recruiter_info(desc)
        items.append(
            RawJobItem(
                source="Company Careers",
                title=title,
                company=company,
                location=loc,
                original_url=job.get("hostedUrl") or url,
                description=desc,
                external_id=str(job.get("id") or ""),
                experience_required=extract_experience(desc),
                salary_text=extract_salary(desc),
                employment_type=cats.get("commitment") or "Full-time",
                recruiter_email=email,
                recruiter_linkedin=li_url,
                raw_payload={"ats": "lever", "board": token, "id": job.get("id")},
            )
        )
    return items


async def _fetch_ashby_board(client: httpx.AsyncClient, company: str, token: str) -> list[RawJobItem]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{token}"
    resp = await client.get(url)
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    data = resp.json()
    items: list[RawJobItem] = []
    for job in data.get("jobs", []):
        title = (job.get("title") or "").strip()
        if not is_target_design_role(title):
            continue
        loc = (job.get("location") or "").strip()
        if job.get("isRemote"):
            loc = f"{loc} (Remote)".strip()
        desc = html_to_text(job.get("descriptionHtml") or job.get("descriptionPlain") or "")
        email, li_url = extract_legitimate_recruiter_info(desc)
        items.append(
            RawJobItem(
                source="Company Careers",
                title=title,
                company=company,
                location=loc,
                original_url=job.get("jobUrl") or job.get("applyUrl") or url,
                description=desc,
                external_id=str(job.get("id") or ""),
                experience_required=extract_experience(desc),
                salary_text=extract_salary(desc),
                employment_type=job.get("employmentType") or "Full-time",
                recruiter_email=email,
                recruiter_linkedin=li_url,
                raw_payload={"ats": "ashby", "board": token, "id": job.get("id")},
            )
        )
    return items


async def discover_company_career_jobs(boards_json: str | None = None) -> ConnectorResult:
    boards = DEFAULT_COMPANY_BOARDS
    if boards_json:
        try:
            parsed = json.loads(boards_json)
            if isinstance(parsed, list) and parsed:
                boards = parsed
        except json.JSONDecodeError:
            pass

    all_jobs: list[RawJobItem] = []
    checked_boards = 0
    errors: list[str] = []

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(12.0, connect=6.0),
        headers={"User-Agent": "RameshJobAssistant/1.0 (+https://rameshvtrk.framer.ai)"},
        follow_redirects=True,
    ) as client:
        for b in boards:
            company = b.get("company", "Unknown")
            ats = (b.get("ats") or "").lower()
            token = b.get("board_token", "")
            if not token:
                continue
            try:
                checked_boards += 1
                if ats == "greenhouse":
                    all_jobs.extend(await _fetch_greenhouse_board(client, company, token))
                elif ats == "lever":
                    all_jobs.extend(await _fetch_lever_board(client, company, token))
                elif ats == "ashby":
                    all_jobs.extend(await _fetch_ashby_board(client, company, token))
            except Exception as exc:
                errors.append(f"{company} ({ats}): {exc}")

    status = "success" if checked_boards > 0 and len(errors) < checked_boards else "warning"
    if checked_boards > 0 and len(errors) == checked_boards:
        status = "failed"

    msg = f"Checked {checked_boards} official company career ATS boards; found {len(all_jobs)} design openings before location filtering."
    if errors:
        msg += f" Partial errors ({len(errors)}): {'; '.join(errors[:3])}"

    return ConnectorResult(
        source="Company Careers",
        status=status,
        jobs=all_jobs,
        message=msg,
        raw_count=len(all_jobs),
    )
