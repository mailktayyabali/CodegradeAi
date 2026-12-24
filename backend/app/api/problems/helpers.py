import uuid

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.models.problem import Problem, TestCase
from app.schemas.problem import (
    ProblemSummaryOut,
    ReferenceSolutionOut,
    StaffProblemDetailOut,
    StaffTestCaseOut,
    StarterCodeOut,
)
from app.services.problem_service import count_test_cases


def load_problem_or_404(db: Session, problem_id: uuid.UUID) -> Problem:
    """Load a full Problem aggregate with starter codes, test cases, and reference solution."""
    problem = (
        db.query(Problem)
        .options(
            selectinload(Problem.starter_codes),
            selectinload(Problem.test_cases),
            selectinload(Problem.reference_solution),
        )
        .filter(Problem.id == problem_id)
        .first()
    )
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")
    return problem


def fetch_case_counts_by_problem(
    db: Session, problem_ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[int, int]]:
    """Fetch (public_count, hidden_count) via SQL GROUP BY without loading test-case blobs."""
    if not problem_ids:
        return {}
    rows = (
        db.query(TestCase.problem_id, TestCase.is_public, func.count(TestCase.id))
        .filter(TestCase.problem_id.in_(problem_ids))
        .group_by(TestCase.problem_id, TestCase.is_public)
        .all()
    )
    counts: dict[uuid.UUID, list[int]] = {pid: [0, 0] for pid in problem_ids}
    for pid, is_public, cnt in rows:
        bucket = counts.setdefault(pid, [0, 0])
        if is_public:
            bucket[0] += int(cnt)
        else:
            bucket[1] += int(cnt)
    return {pid: (pair[0], pair[1]) for pid, pair in counts.items()}


def to_staff_detail(problem: Problem) -> StaffProblemDetailOut:
    public_count, hidden_count = count_test_cases(problem)
    return StaffProblemDetailOut(
        id=problem.id,
        author_id=problem.author_id,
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
        float_tolerance=problem.float_tolerance,
        count_public_in_score=problem.count_public_in_score,
        stop_on_first_fail=problem.stop_on_first_fail,
        ai_weight_percent=problem.ai_weight_percent,
        judge_marking_notes=problem.judge_marking_notes,
        status=problem.status,
        reference_verified_at=problem.reference_verified_at,
        public_case_count=public_count,
        hidden_case_count=hidden_count,
        starter_codes=[StarterCodeOut.model_validate(s) for s in problem.starter_codes],
        test_cases=[StaffTestCaseOut.model_validate(t) for t in problem.test_cases],
        reference_solution=(
            ReferenceSolutionOut.model_validate(problem.reference_solution)
            if problem.reference_solution is not None
            else None
        ),
        created_at=problem.created_at,
        updated_at=problem.updated_at,
    )


def to_summary(
    problem: Problem,
    *,
    public_count: int = 0,
    hidden_count: int = 0,
) -> ProblemSummaryOut:
    return ProblemSummaryOut(
        id=problem.id,
        title=problem.title,
        slug=problem.slug,
        difficulty=problem.difficulty,
        tags=list(problem.tags or []),
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        total_marks=problem.total_marks,
        comparison_mode=problem.comparison_mode,
        status=problem.status,
        public_case_count=public_count,
        hidden_case_count=hidden_count,
        is_reference_verified=problem.reference_verified_at is not None,
        created_at=problem.created_at,
        updated_at=problem.updated_at,
    )
