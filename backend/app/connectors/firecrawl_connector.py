from sqlalchemy.orm import Session

from app.connectors.base import ConnectorResult
from app.services.firecrawl_service import get_active_firecrawl_key, run_firecrawl_search_and_extract


async def discover_firecrawl_jobs(
    db: Session,
    *,
    queries: list[str] | None = None,
    map_urls: list[str] | None = None,
    run_id: str | None = None,
    mock_transport=None,
) -> ConnectorResult:
    """Discover public company career & ATS design jobs via Firecrawl v2."""
    if not get_active_firecrawl_key(db) and mock_transport is None:
        return ConnectorResult(
            source="Firecrawl",
            status="not_configured",
            jobs=[],
            message=(
                "FIRECRAWL_API_KEY is not configured. Add your server-side Firecrawl API key in Settings "
                "or backend/.env to enable Firecrawl /v2/search, /v2/map, /v2/scrape, and change monitoring."
            ),
            raw_count=0,
        )

    res = await run_firecrawl_search_and_extract(
        db,
        queries=queries,
        map_urls=map_urls,
        run_id=run_id,
        mock_transport=mock_transport,
    )
    items = res["items"]
    return ConnectorResult(
        source="Firecrawl",
        status="success",
        jobs=items,
        message=f"Firecrawl v2 extracted {len(items)} design role(s) using {res['credits_used']} API credit(s).",
        raw_count=len(items),
    )
