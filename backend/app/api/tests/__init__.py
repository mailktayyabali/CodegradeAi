import uuid

from fastapi import APIRouter

from app.api.tests.staff_routes import router as staff_router
from app.api.tests.student_routes import router as student_router
from app.db.session import get_redis_client as get_redis_client

router = APIRouter()
router.include_router(staff_router)
router.include_router(student_router)


def _uuid_str(val: uuid.UUID) -> str:
    return str(val)
