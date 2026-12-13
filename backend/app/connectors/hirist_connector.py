from app.config import settings
from app.connectors.base import ConnectorResult
from app.connectors.portal_alert_base import parse_portal_alert_html, run_feed_and_alert_connector


def parse_hirist_alert_html(subject: str, html_body: str):
    return parse_portal_alert_html(
        source_name="Hirist",
        domain_keywords=("hirist.tech", "hirist.com"),
        subject=subject,
        html_body=html_body,
    )


async def discover_hirist_jobs(gmail_service_module=None, feed_urls_csv: str | None = None) -> ConnectorResult:
    return await run_feed_and_alert_connector(
        source_name="Hirist",
        domain_keywords=("hirist.tech", "hirist.com"),
        gmail_query="from:(hirist.tech OR hirist.com) newer_than:7d",
        feed_urls_csv=feed_urls_csv if feed_urls_csv is not None else settings.hirist_alert_feed_urls,
        gmail_service_module=gmail_service_module,
    )
