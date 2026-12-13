import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
import httpx

from app.config import settings
from app.connectors.base import (
    ConnectorResult,
    RawJobItem,
    extract_experience,
    extract_legitimate_recruiter_info,
    extract_salary,
    html_to_text,
)
from app.services.location_filter import is_target_design_role


def parse_indeed_alert_html(subject: str, html_body: str) -> list[RawJobItem]:
    jobs: list[RawJobItem] = []
    soup = BeautifulSoup(html_body or "", "html.parser")
    seen: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "indeed." in href and ("viewjob" in href or "rc/clk" in href or "jk=" in href):
            clean = href.split("&tk=")[0]
            if clean in seen:
                continue
            seen.add(clean)
            title = a.get_text(" ", strip=True)
            if not title or not is_target_design_role(title):
                continue
            context = a.parent.parent.get_text(" | ", strip=True) if a.parent and a.parent.parent else title
            parts = [p.strip() for p in context.split("|") if p.strip()]
            company = parts[1] if len(parts) > 1 else "Indeed Employer"
            location = parts[2] if len(parts) > 2 else "Bangalore"
            email, li_url = extract_legitimate_recruiter_info(context)
            jobs.append(
                RawJobItem(
                    source="Indeed",
                    title=title,
                    company=company,
                    location=location,
                    original_url=clean,
                    description=f"Imported from Indeed Job Alert ({subject}).\n{context}",
                    experience_required=extract_experience(context),
                    salary_text=extract_salary(context),
                    recruiter_email=email,
                    recruiter_linkedin=li_url,
                    raw_payload={"via": "indeed_alert_email"},
                )
            )
    return jobs


async def discover_indeed_jobs(gmail_service_module=None, feed_urls_csv: str | None = None) -> ConnectorResult:
    jobs: list[RawJobItem] = []
    sources_used: list[str] = []
    errors: list[str] = []

    raw_feeds = feed_urls_csv if feed_urls_csv is not None else settings.indeed_rss_feeds
    feed_urls = [u.strip() for u in raw_feeds.split(",") if u.strip()]

    if feed_urls:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            for url in feed_urls:
                try:
                    resp = await client.get(url)
                    resp.raise_for_status()
                    sources_used.append(url)
                    root = ET.fromstring(resp.text)
                    for item in root.findall(".//item"):
                        title = (item.findtext("title") or "").strip()
                        link = (item.findtext("link") or "").strip()
                        desc = html_to_text(item.findtext("description") or "")
                        if not is_target_design_role(title):
                            continue
                        # Indeed RSS title often formatted "Role - Company - City"
                        parts = [p.strip() for p in title.split(" - ")]
                        role_title = parts[0] if parts else title
                        company = parts[1] if len(parts) > 1 else "Indeed RSS Employer"
                        location = parts[2] if len(parts) > 2 else desc[:150]
                        email, li_url = extract_legitimate_recruiter_info(desc)
                        jobs.append(
                            RawJobItem(
                                source="Indeed",
                                title=role_title,
                                company=company,
                                location=location,
                                original_url=link,
                                description=desc,
                                experience_required=extract_experience(desc),
                                salary_text=extract_salary(desc),
                                recruiter_email=email,
                                recruiter_linkedin=li_url,
                                raw_payload={"via": "indeed_rss", "feed": url},
                            )
                        )
                except Exception as exc:
                    errors.append(f"{url}: {exc}")

    if gmail_service_module is not None and gmail_service_module.is_gmail_connected():
        emails = gmail_service_module.fetch_job_alert_emails(
            query="from:indeed.com newer_than:7d",
            max_results=15,
        )
        sources_used.append(f"Gmail Indeed Alerts ({len(emails)} emails)")
        for m in emails:
            jobs.extend(parse_indeed_alert_html(m.get("subject", ""), m.get("html_body", "")))

    if not sources_used and not errors:
        return ConnectorResult(
            source="Indeed",
            status="not_configured",
            jobs=[],
            message=(
                "Indeed requires an authorised Publisher API key, RSS feed URL (INDEED_RSS_FEEDS), "
                "or Gmail Job Alert email ingestion. Connect Gmail OAuth or import listings on the Indeed Jobs page."
            ),
            raw_count=0,
        )

    status = "success" if not errors else ("warning" if sources_used else "failed")
    msg = f"Checked Indeed sources ({', '.join(sources_used) or 'none'}); found {len(jobs)} design roles."
    if errors:
        msg += f" Errors: {'; '.join(errors)}"
    return ConnectorResult(source="Indeed", status=status, jobs=jobs, message=msg, raw_count=len(jobs))
