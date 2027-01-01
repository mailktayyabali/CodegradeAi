import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_csrf, require_roles
from app.api.problems.helpers import load_problem_or_404
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.problem import TestCase
from app.models.user import User, UserSession
from app.schemas.ai import (
    AITestCaseApproveRequest,
    AITestCaseApproveResponse,
    AITestCaseGenerateRequest,
    AITestCaseGenerateResponse,
)
from app.services.ai_testcase_assistant import (
    TESTCASE_PROMPT_VERSION,
    generate_verified_test_case_candidates,
)
from app.services.audit_service import record_audit
from app.services.llm_client import LLMProviderError, call_llm
from app.services.problem_service import invalidate_reference_verification
from app.services.runner_client import call_runner
from app.services.settings_service import get_or_create_platform_settings

router = APIRouter()


@router.post(
    "/api/problems/{problem_id}/ai-testcases/generate",
    response_model=AITestCaseGenerateResponse,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def generate_ai_test_cases(
    problem_id: uuid.UUID,
    payload: AITestCaseGenerateRequest,
    _auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> AITestCaseGenerateResponse:
    """Propose edge-case inputs via LLM and compute expected outputs using the reference solution."""
    cfg = get_or_create_platform_settings(db)
    if not cfg.ai_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI features are currently disabled by the platform administrator.",
        )

    problem = load_problem_or_404(db, problem_id)
    try:
        model_name, candidates, discarded = generate_verified_test_case_candidates(
            problem,
            count=payload.count,
            focus=payload.focus,
            llm_fn=call_llm,
            runner_fn=call_runner,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except LLMProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI provider error: {exc}",
        ) from exc

    return AITestCaseGenerateResponse(
        model_name=model_name,
        prompt_version=TESTCASE_PROMPT_VERSION,
        candidates=candidates,
        discarded_count=len(discarded),
        discarded_reasons=discarded,
    )


@router.post(
    "/api/problems/{problem_id}/ai-testcases/approve",
    response_model=AITestCaseApproveResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def approve_ai_test_cases(
    problem_id: uuid.UUID,
    payload: AITestCaseApproveRequest,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> AITestCaseApproveResponse:
    """Persist teacher-approved AI test case candidates (invalidates publish verification)."""
    _, user = auth
    problem = load_problem_or_404(db, problem_id)
    current_max = (
        db.query(func.max(TestCase.ordinal))
        .filter(TestCase.problem_id == problem.id)
        .scalar()
    )
    next_ord = int(current_max or 0) + 1

    for item in payload.cases:
        db.add(
            TestCase(
                problem_id=problem.id,
                ordinal=next_ord,
                is_public=item.is_public,
                weight=item.weight,
                input_text=item.input_text,
                expected_output_text=item.expected_output_text,
                explanation=item.explanation,
            )
        )
        next_ord += 1

    invalidate_reference_verification(problem)
    record_audit(
        db,
        action="AI_TESTCASES_APPROVED",
        actor=user,
        target_type="problem",
        target_id=str(problem.id),
        ip_address=get_client_ip(request),
        metadata={"created_count": len(payload.cases)},
    )
    db.commit()
    db.refresh(problem)
    return AITestCaseApproveResponse(
        created_count=len(payload.cases),
        problem_status=problem.status.value,
    )
