import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_csrf, require_roles
from app.api.problems.helpers import load_problem_or_404, to_staff_detail
from app.db.base import utcnow
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.problem import ReferenceSolution
from app.models.user import User, UserSession
from app.schemas.problem import (
    ReferenceSolutionOut,
    ReferenceSolutionUpsert,
    StaffProblemDetailOut,
    VerificationReportOut,
)
from app.services.audit_service import record_audit
from app.services.problem_service import (
    ProblemRuleError,
    invalidate_reference_verification,
    publish_problem,
    validate_enabled_language,
    verify_reference_solution,
)

router = APIRouter()


@router.put(
    "/api/problems/{problem_id}/reference-solution",
    response_model=ReferenceSolutionOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def upsert_reference_solution(
    problem_id: uuid.UUID,
    payload: ReferenceSolutionUpsert,
    _auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ReferenceSolutionOut:
    """Save or replace a problem's reference solution (resets verification status)."""
    problem = load_problem_or_404(db, problem_id)
    try:
        lang = validate_enabled_language(db, payload.language)
    except ProblemRuleError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    ref = problem.reference_solution
    if ref is None:
        ref = ReferenceSolution(
            problem_id=problem.id,
            language=lang,
            source_code=payload.source_code,
        )
        db.add(ref)
        problem.reference_solution = ref
    else:
        ref.language = lang
        ref.source_code = payload.source_code

    invalidate_reference_verification(problem)
    problem.updated_at = utcnow()
    db.commit()
    db.refresh(ref)
    return ReferenceSolutionOut.model_validate(ref)


@router.post(
    "/api/problems/{problem_id}/verify-reference",
    response_model=VerificationReportOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def run_reference_verification(
    problem_id: uuid.UUID,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> VerificationReportOut:
    """Execute reference solution against every public and hidden test case."""
    _, actor = auth
    problem = load_problem_or_404(db, problem_id)
    try:
        report = verify_reference_solution(db, problem)
    except ProblemRuleError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    record_audit(
        db,
        action="REFERENCE_SOLUTION_VERIFIED",
        actor=actor,
        target_type="problem",
        target_id=str(problem.id),
        metadata={
            "passed": report["passed"],
            "overall_verdict": report["overall_verdict"],
            "passed_count": report["passed_count"],
            "total_count": report["total_count"],
        },
        ip_address=get_client_ip(request),
    )
    db.commit()
    return VerificationReportOut.model_validate(report)


@router.post(
    "/api/problems/{problem_id}/publish",
    response_model=StaffProblemDetailOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def publish_problem_endpoint(
    problem_id: uuid.UUID,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StaffProblemDetailOut:
    """Transition a verified problem to PUBLISHED (>=2 public, >=8 hidden, 100% AC ref)."""
    _, actor = auth
    problem = load_problem_or_404(db, problem_id)
    try:
        publish_problem(db, problem)
    except ProblemRuleError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    record_audit(
        db,
        action="PROBLEM_PUBLISHED",
        actor=actor,
        target_type="problem",
        target_id=str(problem.id),
        metadata={"title": problem.title},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return to_staff_detail(load_problem_or_404(db, problem.id))


@router.post(
    "/api/problems/{problem_id}/verify-and-publish",
    response_model=StaffProblemDetailOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def verify_and_publish_problem(
    problem_id: uuid.UUID,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StaffProblemDetailOut:
    """Verify the reference solution across all test cases and publish immediately if valid."""
    _, actor = auth
    problem = load_problem_or_404(db, problem_id)
    try:
        report = verify_reference_solution(db, problem)
    except ProblemRuleError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    if not report["passed"]:
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "code": "REFERENCE_VERIFICATION_FAILED",
                "message": (
                    f"Reference solution failed verification ({report['overall_verdict']}: "
                    f"{report['passed_count']}/{report['total_count']} passed)."
                ),
                "report": report,
            },
        )

    try:
        publish_problem(db, problem)
    except ProblemRuleError as exc:
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    record_audit(
        db,
        action="PROBLEM_PUBLISHED",
        actor=actor,
        target_type="problem",
        target_id=str(problem.id),
        metadata={"title": problem.title, "verified_cases": report["total_count"]},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return to_staff_detail(load_problem_or_404(db, problem.id))
