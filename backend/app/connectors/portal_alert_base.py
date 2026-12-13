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


async def run_feed_and_alert_connector(
    *,
    source_name: str,
    domain_keywords: tuple[str, ...],
    gmail_query: str,
    feed_urls_csv: str,
    gmail_service_module=None,
    apply_method: str = "portal_apply",
) -> ConnectorResult:
    """Compliant connector for portals without unauthenticated public search APIs.

    Uses authorised RSS/XML alert feeds + Gmail Job Alert emails + manual/alert HTML import.
    Never uses prohibited scraping or login automation.
    """
    jobs: list[RawJobItem] = []
    sources_used: list[str] = []
    errors: list[str] = []

    feed_urls = [u.strip() for u in (feed_urls_csv or "").split(",") if u.strip()]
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
                        email, li_url = extract_legitimate_recruiter_info(desc)
                        jobs.append(
                            RawJobItem(
                                source=source_name,
                                title=title,
                                company=item.findtext("author") or f"{source_name} Employer",
                                location=desc[:200],
                                original_url=link,
                                apply_method=apply_method,
                                apply_url=link,
                                description=desc,
                                experience_required=extract_experience(desc),
                                salary_text=extract_salary(desc),
                                recruiter_email=email,
                                recruiter_linkedin=li_url,
                                raw_payload={"via": f"{source_name.lower()}_rss", "feed": url},
                            )
                        )
                except Exception as exc:
                    errors.append(f"{url}: {exc}")

    if gmail_service_module is not None and gmail_service_module.is_gmail_connected():
        emails = gmail_service_module.fetch_job_alert_emails(query=gmail_query, max_results=15)
        sources_used.append(f"Gmail {source_name} Alerts ({len(emails)} emails)")
        for m in emails:
            jobs.extend(
                parse_portal_alert_html(
                    source_name=source_name,
                    domain_keywords=domain_keywords,
                    subject=m.get("subject", ""),
                    html_body=m.get("html_body", ""),
                    apply_method=apply_method,
                )
            )

    if not sources_used and not errors:
        return ConnectorResult(
            source=source_name,
            status="not_configured",
            jobs=[],
            message=(
                f"{source_name} uses authorised Job Alert email ingestion & supported feeds (no prohibited scraping). "
                f"Connect Gmail OAuth, configure {source_name.upper()} feed URLs, or import alerts on the {source_name} Jobs page."
            ),
            raw_count=0,
        )

    status = "success" if not errors else ("warning" if sources_used else "failed")
    msg = f"Checked {source_name} sources ({', '.join(sources_used) or 'none'}); found {len(jobs)} design roles."
    if errors:
        msg += f" Errors: {'; '.join(errors)}"
    return ConnectorResult(source=source_name, status=status, jobs=jobs, message=msg, raw_count=len(jobs))


def parse_portal_alert_html(
    *,
    source_name: str,
    domain_keywords: tuple[str, ...],
    subject: str,
    html_body: str,
    apply_method: str = "portal_apply",
) -> list[RawJobItem]:
    jobs: list[RawJobItem] = []
    soup = BeautifulSoup(html_body or "", "html.parser")
    seen: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        href_l = href.lower()
        if not any(dom in href_l for dom in domain_keywords):
            continue
        if not any(tok in href_l for tok in ("job", "role", "opportunity", "opening", "design", "apply")):
            continue
        clean = href.split("?")[0]
        if clean in seen:
            continue
        seen.add(clean)
        title = a.get_text(" ", strip=True)
        if not title or not is_target_design_role(title):
            continue
        context = a.parent.parent.get_text(" | ", strip=True) if a.parent and a.parent.parent else title
        parts = [p.strip() for p in context.split("|") if p.strip()]
        company = parts[1] if len(parts) > 1 else f"{source_name} Employer"
        location = parts[2] if len(parts) > 2 else "Bangalore"
        email, li_url = extract_legitimate_recruiter_info(context)
        jobs.append(
            RawJobItem(
                source=source_name,
                title=title,
                company=company,
                location=location,
                original_url=clean,
                apply_method=apply_method,
                apply_url=clean,
                description=f"Imported from authorised {source_name} Job Alert ({subject}).\n{context}",
                experience_required=extract_experience(context),
                salary_text=extract_salary(context),
                recruiter_email=email,
                recruiter_linkedin=li_url,
                raw_payload={"via": f"{source_name.lower()}_alert_email"},
            )
        )
    return jobs
