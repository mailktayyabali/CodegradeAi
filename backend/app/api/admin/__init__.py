from fastapi import APIRouter, Depends

from app.api.deps import require_roles
from app.db.session import get_redis_client
from app.models.enums import UserRole

ALLOWED_LANGUAGE_KEYS = {"python", "c", "cpp", "java", "javascript"}

__all__ = ["ALLOWED_LANGUAGE_KEYS", "get_redis_client", "router"]

from app.api.admin import csv_import, system, users  # noqa: E402

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
router.include_router(users.router)
router.include_router(csv_import.router)
router.include_router(system.router)
