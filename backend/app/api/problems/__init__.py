from fastapi import APIRouter

from app.api.problems import ai_assistant, bank, cases, verification

router = APIRouter(tags=["problems"])
router.include_router(bank.router)
router.include_router(cases.router)
router.include_router(verification.router)
router.include_router(ai_assistant.router)
