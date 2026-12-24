from fastapi import APIRouter

from app.api.problems import bank, cases, verification

router = APIRouter(tags=["problems"])
router.include_router(bank.router)
router.include_router(cases.router)
router.include_router(verification.router)
