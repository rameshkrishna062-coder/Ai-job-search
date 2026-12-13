"""Cloud Run Background Worker entrypoint for independent 24/7 recurring job discovery.

Designed to run either:
- As a standalone Google Cloud Run Job (`python -m app.worker`), OR
- Invoked asynchronously in-process via FastAPI BackgroundTasks from POST /api/monitoring/cloud-tick.

Strictly honors STANDBY MODE: if the database `system_mode` is standby/paused/stopped or
`explicitly_approved` is false, exits cleanly without executing external requests.
"""

import asyncio
import json

from app.database import Base, SessionLocal, engine, ensure_schema_columns
from app.services.discovery_runner import StandbyBlockedError, get_setting, run_discovery_cycle, set_setting
from app.services.portal_connections import ensure_portal_connections
from app.services.profile_service import ensure_default_profiles


async def run_cloud_worker_once(trigger_type: str = "cloud_worker", sources: list[str] | None = None) -> dict:
    Base.metadata.create_all(bind=engine)
    ensure_schema_columns(engine)
    db = SessionLocal()
    try:
        ensure_default_profiles(db)
        ensure_portal_connections(db)
        return await run_discovery_cycle(db, trigger_type=trigger_type, sources=sources)
    except StandbyBlockedError as exc:
        set_setting(db, "worker_state", "standby")
        set_setting(db, "last_worker_message", str(exc))
        return {"status": "standby_blocked", "detail": str(exc)}
    finally:
        db.close()


def main() -> None:
    result = asyncio.run(run_cloud_worker_once(trigger_type="cloud_worker"))
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
