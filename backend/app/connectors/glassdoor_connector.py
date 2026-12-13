from app.config import settings
from app.connectors.base import ConnectorResult
from app.connectors.portal_alert_base import parse_portal_alert_html, run_feed_and_alert_connector


def parse_glassdoor_alert_html(subject: str, html_body: str):
    return parse_portal_alert_html(
        source_name="Glassdoor",
        domain_keywords=("glassdoor.com", "glassdoor.co.in"),
        subject=subject,
        html_body=html_body,
    )


async def discover_glassdoor_jobs(gmail_service_module=None, feed_urls_csv: str | None = None) -> ConnectorResult:
    return await run_feed_and_alert_connector(
        source_name="Glassdoor",
        domain_keywords=("glassdoor.com", "glassdoor.co.in"),
        gmail_query="from:(glassdoor.com OR glassdoor.co.in) newer_than:7d",
        feed_urls_csv=feed_urls_csv if feed_urls_csv is not None else settings.glassdoor_alert_feed_urls,
        gmail_service_module=gmail_service_module,
    )
