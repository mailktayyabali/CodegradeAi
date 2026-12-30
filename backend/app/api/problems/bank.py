import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_client_ip, get_current_user, require_csrf, require_roles
from app.api.problems.helpers import (
    fetch_case_counts_by_problem,
    load_problem_or_404,
    to_staff_detail,
    to_summary,
)
from app.db.base import utcnow
from app.db.session import get_db
from app.models.enums import ProblemDifficulty, ProblemStatus, UserRole
from app.models.problem import Problem
from app.models.user import User, UserSession
from app.schemas.admin import PaginatedResponse
from app.schemas.problem import (
    ProblemCreate,
    ProblemSummaryOut,
    ProblemUpdate,
    PublicTestCaseOut,
    StaffProblemDetailOut,
    StarterCodeOut,
    StudentProblemDetailOut,
)
from app.services.audit_service import record_audit
from app.services.problem_service import (
    ProblemRuleError,
    generate_unique_slug,
    get_public_test_cases,
    invalidate_reference_verification,
    validate_problem_limits,
)
from app.services.settings_service import get_or_create_platform_settings
from app.services.test_service import ensure_student_can_access_problem

router = APIRouter()


@router.get(
    "/api/problems/meta/limits",
    dependencies=[Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))],
)
def get_authoring_limits(db: Session = Depends(get_db)) -> dict[str, object]:
    """Return platform language allowlist and max execution caps for problem authoring."""
    cfg = get_or_create_platform_settings(db)
    return {
        "enabled_languages": list(cfg.enabled_languages),
        "max_time_limit_ms": cfg.max_time_limit_ms,
        "max_memory_limit_mb": cfg.max_memory_limit_mb,
    }


@router.get(
    "/api/problems",
    response_model=PaginatedResponse[ProblemSummaryOut],
    dependencies=[Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))],
)
def list_problems(
    problem_status: ProblemStatus | None = Query(default=None, alias="status"),
    difficulty: ProblemDifficulty | None = None,
    tag: str | None = None,
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProblemSummaryOut]:
    """List question bank problems using SQL pagination and GROUP BY case counts."""
    query = db.query(Problem)
    if problem_status is not None:
        query = query.filter(Problem.status == problem_status)
    if difficulty is not None:
        query = query.filter(Problem.difficulty == difficulty)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(or_(Problem.title.ilike(pattern), Problem.slug.ilike(pattern)))

    ordered = query.order_by(Problem.updated_at.desc())
    if tag:
        wanted = tag.strip().lower()
        # Filter JSON tags portably across SQLite and PostgreSQL using lightweight rows only.
        tag_rows = (
            ordered.with_entities(Problem.id, Problem.tags).all()
        )
        matched_ids = [pid for pid, tags in tag_rows if wanted in (tags or [])]
        total = len(matched_ids)
        start = (page - 1) * page_size
        page_ids = matched_ids[start : start + page_size]
        if page_ids:
            fetched = db.query(Problem).filter(Problem.id.in_(page_ids)).all()
            by_id = {p.id: p for p in fetched}
            page_items = [by_id[pid] for pid in page_ids if pid in by_id]
        else:
            page_items = []
    else:
        total = query.count()
        page_items = ordered.offset((page - 1) * page_size).limit(page_size).all()

    counts_map = fetch_case_counts_by_problem(db, [p.id for p in page_items])
    return PaginatedResponse[ProblemSummaryOut](
        items=[
            to_summary(
                p,
                public_count=counts_map.get(p.id, (0, 0))[0],
                hidden_count=counts_map.get(p.id, (0, 0))[1],
            )
            for p in page_items
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/api/problems/{problem_id}",
    response_model=StaffProblemDetailOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))],
)
def get_problem_staff(
    problem_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> StaffProblemDetailOut:
    """Return full problem specification including hidden test cases for Teachers/Admins."""
    return to_staff_detail(load_problem_or_404(db, problem_id))


@router.post(
    "/api/problems",
    response_model=StaffProblemDetailOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def create_problem(
    payload: ProblemCreate,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StaffProblemDetailOut:
    """Create a new DRAFT problem in the reusable question bank."""
    _, actor = auth
    try:
        validate_problem_limits(
            db, time_limit_ms=payload.time_limit_ms, memory_limit_mb=payload.memory_limit_mb
        )
    except ProblemRuleError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    problem = Problem(
        author_id=actor.id,
        title=payload.title.strip(),
        slug=generate_unique_slug(db, payload.title),
        statement_md=payload.statement_md,
        input_format_md=payload.input_format_md,
        output_format_md=payload.output_format_md,
        constraints_md=payload.constraints_md,
        difficulty=payload.difficulty,
        tags=payload.tags,
        time_limit_ms=payload.time_limit_ms,
        memory_limit_mb=payload.memory_limit_mb,
        total_marks=payload.total_marks,
        comparison_mode=payload.comparison_mode,
        float_tolerance=payload.float_tolerance,
        count_public_in_score=payload.count_public_in_score,
        stop_on_first_fail=payload.stop_on_first_fail,
        ai_weight_percent=payload.ai_weight_percent,
        judge_marking_notes=payload.judge_marking_notes,
        status=ProblemStatus.DRAFT,
    )
    db.add(problem)
    db.flush()
    record_audit(
        db,
        action="PROBLEM_CREATED",
        actor=actor,
        target_type="problem",
        target_id=str(problem.id),
        metadata={"title": problem.title},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return to_staff_detail(load_problem_or_404(db, problem.id))


@router.patch(
    "/api/problems/{problem_id}",
    response_model=StaffProblemDetailOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def update_problem(
    problem_id: uuid.UUID,
    payload: ProblemUpdate,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StaffProblemDetailOut:
    """Update problem metadata; reverts PUBLISHED to DRAFT if execution rules change."""
    _, actor = auth
    problem = load_problem_or_404(db, problem_id)
    updates = payload.model_dump(exclude_unset=True)

    next_time = updates.get("time_limit_ms", problem.time_limit_ms)
    next_mem = updates.get("memory_limit_mb", problem.memory_limit_mb)
    try:
        validate_problem_limits(db, time_limit_ms=next_time, memory_limit_mb=next_mem)
    except ProblemRuleError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    execution_fields = {"time_limit_ms", "memory_limit_mb", "comparison_mode", "float_tolerance"}
    invalidated = any(
        field in updates and getattr(problem, field) != updates[field]
        for field in execution_fields
    )

    for field, value in updates.items():
        if field == "title":
            clean_title = value.strip()
            if clean_title != problem.title:
                problem.title = clean_title
                problem.slug = generate_unique_slug(db, clean_title, exclude_id=problem.id)
        else:
            setattr(problem, field, value)

    if invalidated:
        invalidate_reference_verification(problem)

    problem.updated_at = utcnow()
    record_audit(
        db,
        action="PROBLEM_UPDATED",
        actor=actor,
        target_type="problem",
        target_id=str(problem.id),
        metadata={"fields": sorted(updates.keys()), "verification_invalidated": invalidated},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return to_staff_detail(load_problem_or_404(db, problem.id))


@router.post(
    "/api/problems/{problem_id}/archive",
    response_model=StaffProblemDetailOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def archive_problem(
    problem_id: uuid.UUID,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StaffProblemDetailOut:
    """Archive a problem so it can no longer be attached to new tests."""
    _, actor = auth
    problem = load_problem_or_404(db, problem_id)
    problem.status = ProblemStatus.ARCHIVED
    problem.updated_at = utcnow()
    record_audit(
        db,
        action="PROBLEM_ARCHIVED",
        actor=actor,
        target_type="problem",
        target_id=str(problem.id),
        metadata={"title": problem.title},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return to_staff_detail(load_problem_or_404(db, problem.id))


@router.get(
    "/api/student/problems/{problem_id}",
    response_model=StudentProblemDetailOut,
    dependencies=[Depends(require_roles(UserRole.STUDENT))],
)
def get_problem_student(
    problem_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProblemDetailOut:
    """Strictly isolated student endpoint: PUBLISHED problems in enrolled opened tests only."""
    problem = (
        db.query(Problem)
        .options(selectinload(Problem.starter_codes))
        .filter(Problem.id == problem_id, Problem.status == ProblemStatus.PUBLISHED)
        .first()
    )
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")
    if not ensure_student_can_access_problem(db, user.id, problem.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You must be enrolled in an opened test containing this problem.",
        )

    public_cases = get_public_test_cases(db, problem.id)
    return StudentProblemDetailOut(
        id=problem.id,
        title=problem.title,
        slug=problem.slug,
        statement_md=problem.statement_md,
        input_format_md=problem.input_format_md,
        output_format_md=problem.output_format_md,
        constraints_md=problem.constraints_md,
        difficulty=problem.difficulty,
        tags=list(problem.tags or []),
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        total_marks=problem.total_marks,
        comparison_mode=problem.comparison_mode,
        starter_codes=[StarterCodeOut.model_validate(s) for s in problem.starter_codes],
        public_test_cases=[PublicTestCaseOut.model_validate(tc) for tc in public_cases],
    )
