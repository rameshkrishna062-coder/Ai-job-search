import re
from bs4 import BeautifulSoup

from app.connectors.base import (
    ConnectorResult,
    RawJobItem,
    extract_experience,
    extract_legitimate_recruiter_info,
    extract_salary,
)
from app.services.location_filter import is_target_design_role


def parse_linkedin_alert_email_html(subject: str, html_body: str, text_body: str = "") -> list[RawJobItem]:
    """Parse authorised LinkedIn Job Alert emails delivered to the user's Gmail inbox.

    Never uses unauthorised scraping or automated profile/message bots.
    """
    jobs: list[RawJobItem] = []
    soup = BeautifulSoup(html_body or "", "html.parser")

    # LinkedIn alert emails include job links containing /comm/jobs/view/ or /jobs/view/
    seen_urls: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "linkedin.com" in href and "/jobs/view/" in href:
            clean_url = href.split("?")[0]
            if clean_url in seen_urls:
                continue
            seen_urls.add(clean_url)
            title = a.get_text(" ", strip=True)
            if not title or len(title) < 3:
                continue
            if not is_target_design_role(title):
                continue

            # Walk nearby text in parent container to get company & location
            parent_text = a.parent.parent.get_text(" | ", strip=True) if a.parent and a.parent.parent else title
            parts = [p.strip() for p in parent_text.split("|") if p.strip()]
            company = parts[1] if len(parts) > 1 else "LinkedIn Alert Company"
            location = parts[2] if len(parts) > 2 else "Bangalore"
            combined = f"{subject} {parent_text} {text_body[:1000]}"
            email, li_url = extract_legitimate_recruiter_info(combined)
            m_id = re.search(r"/jobs/view/(\d+)", clean_url)
            jobs.append(
                RawJobItem(
                    source="LinkedIn",
                    title=title,
                    company=company,
                    location=location,
                    original_url=clean_url,
                    description=f"Imported from authorised LinkedIn Job Alert email ({subject}).\n{parent_text}",
                    external_id=m_id.group(1) if m_id else None,
                    experience_required=extract_experience(combined),
                    salary_text=extract_salary(combined),
                    recruiter_email=email,
                    recruiter_linkedin=li_url,
                    raw_payload={"via": "linkedin_alert_email", "subject": subject},
                )
            )
    return jobs


async def discover_linkedin_jobs(gmail_service_module=None) -> ConnectorResult:
    """Ingest LinkedIn opportunities strictly via authorised Gmail Job Alerts.

    If Gmail OAuth is not connected yet, returns 'not_configured' with setup steps.
    """
    if gmail_service_module is None or not gmail_service_module.is_gmail_connected():
        return ConnectorResult(
            source="LinkedIn",
            status="not_configured",
            jobs=[],
            message=(
                "LinkedIn uses authorised Job Alert email ingestion (no unauthorised scraping). "
                "Connect Gmail OAuth in Settings or use 'Import Alert / Job URL' on the LinkedIn Jobs page."
            ),
            raw_count=0,
        )

    messages = gmail_service_module.fetch_job_alert_emails(
        query='from:(jobalerts-noreply@linkedin.com OR jobs-noreply@linkedin.com) newer_than:7d',
        max_results=15,
    )
    all_jobs: list[RawJobItem] = []
    for msg in messages:
        all_jobs.extend(
            parse_linkedin_alert_email_html(
                subject=msg.get("subject", ""),
                html_body=msg.get("html_body", ""),
                text_body=msg.get("text_body", ""),
            )
        )
    return ConnectorResult(
        source="LinkedIn",
        status="success",
        jobs=all_jobs,
        message=f"Scanned {len(messages)} LinkedIn job alert emails via Gmail API; extracted {len(all_jobs)} design roles.",
        raw_count=len(all_jobs),
    )
