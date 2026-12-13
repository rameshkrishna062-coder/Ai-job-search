from app.config import settings
from app.connectors.base import ConnectorResult
from app.connectors.portal_alert_base import parse_portal_alert_html, run_feed_and_alert_connector


def parse_wellfound_alert_html(subject: str, html_body: str):
    return parse_portal_alert_html(
        source_name="Wellfound",
        domain_keywords=("wellfound.com", "angel.co"),
        subject=subject,
        html_body=html_body,
    )


async def discover_wellfound_jobs(gmail_service_module=None, feed_urls_csv: str | None = None) -> ConnectorResult:
    return await run_feed_and_alert_connector(
        source_name="Wellfound",
        domain_keywords=("wellfound.com", "angel.co"),
        gmail_query="from:(wellfound.com OR angel.co) newer_than:7d",
        feed_urls_csv=feed_urls_csv if feed_urls_csv is not None else settings.wellfound_alert_feed_urls,
        gmail_service_module=gmail_service_module,
    )
