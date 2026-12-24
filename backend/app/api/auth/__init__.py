from fastapi import APIRouter

from app.db.session import get_redis_client

__all__ = ["get_redis_client", "router"]

from app.api.auth import recovery_routes, session_routes  # noqa: E402

router = APIRouter(prefix="/api/auth", tags=["auth"])
router.include_router(session_routes.router)
router.include_router(recovery_routes.router)
