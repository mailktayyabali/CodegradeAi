from typing import Any

import httpx
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db, get_redis_client

router = APIRouter(tags=["health"])


def collect_health_report(db: Session) -> tuple[bool, dict[str, Any]]:
    """Probe PostgreSQL, Redis, and the Isolated Runner service."""
    settings = get_settings()
    components: dict[str, dict[str, Any]] = {}
    all_healthy = True

    try:
        db.execute(text("SELECT 1"))
        components["database"] = {"status": "ok"}
    except Exception as exc:
        all_healthy = False
        components["database"] = {"status": "error", "detail": str(exc)}

    redis_client = get_redis_client()
    if redis_client is None:
        all_healthy = False
        components["redis"] = {"status": "error", "detail": "Redis client unavailable"}
    else:
        try:
            redis_client.ping()
            components["redis"] = {"status": "ok"}
        except Exception as exc:
            all_healthy = False
            components["redis"] = {"status": "error", "detail": str(exc)}

    try:
        resp = httpx.get(f"{settings.runner_url.rstrip('/')}/health", timeout=2.0)
        if resp.status_code == 200:
            components["runner"] = {"status": "ok", "details": resp.json()}
        else:
            all_healthy = False
            components["runner"] = {"status": "error", "status_code": resp.status_code}
    except Exception as exc:
        all_healthy = False
        components["runner"] = {"status": "error", "detail": str(exc)}

    report = {
        "status": "ok" if all_healthy else "degraded",
        "components": components,
    }
    return all_healthy, report


@router.get("/health/live")
def liveness() -> dict[str, str]:
    """Lightweight liveness probe for container healthchecks."""
    return {"status": "ok"}


@router.get("/health")
@router.get("/api/health")
def readiness_health(response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Full readiness check reporting database, queue, and runner health."""
    healthy, report = collect_health_report(db)
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return report
