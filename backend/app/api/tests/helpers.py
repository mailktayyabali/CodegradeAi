import uuid

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.models.enums import ProblemStatus, SubmissionStatus, Verdict
from app.models.problem import Problem
from app.models.submission import Submission
from app.models.test import Test, TestEnrollment, TestProblem
from app.schemas.test import (
    StudentCaseResultOut,
    StudentEnrollmentOut,
    StudentSubmissionOut,
    StudentTestSummaryOut,
    TestDetailOut,
    TestProblemConfig,
    TestProblemOut,
    TestSummaryOut,
)
from app.services.settings_service import get_or_create_platform_settings
from app.services.verdict_service import redact_stderr_for_student


def load_test_or_404(db: Session, test_id: uuid.UUID) -> Test:
    test = (
        db.query(Test)
        .options(selectinload(Test.problems))
        .filter(Test.id == test_id)
        .first()
    )
    if test is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test not found.")
    return test


def validate_test_languages(db: Session, languages: list[str]) -> list[str]:
    cfg = get_or_create_platform_settings(db)
    enabled = {lang.lower() for lang in cfg.enabled_languages}
    normalized = list(dict.fromkeys(lang.strip().lower() for lang in languages if lang.strip()))
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one allowed language is required.",
        )
    invalid = set(normalized) - enabled
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported or disabled languages: {', '.join(sorted(invalid))}",
        )
    return normalized


def validate_published_problems(
    db: Session, problem_configs: list[TestProblemConfig]
) -> dict[uuid.UUID, Problem]:
    ids = [p.problem_id for p in problem_configs]
    if len(ids) != len(set(ids)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Duplicate problems are not allowed in a single test.",
        )
    rows = db.query(Problem).filter(Problem.id.in_(ids)).all()
    by_id = {p.id: p for p in rows}
    missing = [str(pid) for pid in ids if pid not in by_id]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Problem(s) not found: {', '.join(missing)}",
        )
    unpublished = [p.title for p in rows if p.status != ProblemStatus.PUBLISHED]
    if unpublished:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Only PUBLISHED problems can be added to a test. "
                f"Unpublished: {', '.join(unpublished)}"
            ),
        )
    return by_id


def count_enrollments_by_test(db: Session, test_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not test_ids:
        return {}
    rows = (
        db.query(TestEnrollment.test_id, func.count(TestEnrollment.id))
        .filter(TestEnrollment.test_id.in_(test_ids))
        .group_by(TestEnrollment.test_id)
        .all()
    )
    return {tid: int(cnt) for tid, cnt in rows}


def to_test_summary(test: Test, *, enrollment_count: int) -> TestSummaryOut:
    return TestSummaryOut(
        id=test.id,
        creator_id=test.creator_id,
        title=test.title,
        opens_at=test.opens_at,
        closes_at=test.closes_at,
        duration_minutes=test.duration_minutes,
        allowed_languages=list(test.allowed_languages or []),
        max_submissions_per_problem=test.max_submissions_per_problem,
        scoring_mode=test.scoring_mode,
        aggregation_mode=test.aggregation_mode,
        access_code=test.access_code,
        has_access_password=bool(test.access_password_hash),
        problem_count=len(test.problems),
        enrollment_count=enrollment_count,
        results_released_at=test.results_released_at,
        created_at=test.created_at,
        updated_at=test.updated_at,
    )


def to_test_detail(db: Session, test: Test) -> TestDetailOut:
    problem_ids = [tp.problem_id for tp in test.problems]
    problems_by_id = (
        {p.id: p for p in db.query(Problem).filter(Problem.id.in_(problem_ids)).all()}
        if problem_ids
        else {}
    )
    enroll_count = count_enrollments_by_test(db, [test.id]).get(test.id, 0)
    problem_items: list[TestProblemOut] = []
    for tp in sorted(test.problems, key=lambda item: item.display_order):
        prob = problems_by_id.get(tp.problem_id)
        if prob is None:
            continue
        problem_items.append(
            TestProblemOut(
                problem_id=prob.id,
                title=prob.title,
                slug=prob.slug,
                difficulty=prob.difficulty,
                display_order=tp.display_order,
                marks=tp.marks_override if tp.marks_override is not None else prob.total_marks,
                marks_override=tp.marks_override,
            )
        )
    base = to_test_summary(test, enrollment_count=enroll_count)
    return TestDetailOut(
        **base.model_dump(),
        description=test.description,
        wrong_attempt_penalty=test.wrong_attempt_penalty,
        show_leaderboard=test.show_leaderboard,
        show_ai_feedback=test.show_ai_feedback,
        problems=problem_items,
    )


def to_student_test_summary(
    test: Test, enrollment: TestEnrollment, server_time
) -> StudentTestSummaryOut:
    return StudentTestSummaryOut(
        id=test.id,
        title=test.title,
        description=test.description,
        opens_at=test.opens_at,
        closes_at=test.closes_at,
        duration_minutes=test.duration_minutes,
        allowed_languages=list(test.allowed_languages or []),
        max_submissions_per_problem=test.max_submissions_per_problem,
        problem_count=len(test.problems),
        has_access_password=bool(test.access_password_hash),
        results_released_at=test.results_released_at,
        enrollment=StudentEnrollmentOut.model_validate(enrollment),
        server_time=server_time,
    )


def to_student_submission_out(sub: Submission) -> StudentSubmissionOut:
    """Strictly serialize submission without leaking hidden test inputs, outputs, or stderr."""
    case_out: list[StudentCaseResultOut] = []
    for cr in sub.case_results:
        if cr.is_public:
            case_out.append(
                StudentCaseResultOut(
                    ordinal=cr.ordinal,
                    is_public=True,
                    verdict=cr.verdict,
                    time_ms=cr.time_ms,
                    memory_kb=cr.memory_kb,
                    stderr=redact_stderr_for_student(
                        cr.stderr, is_public=True, verdict=cr.verdict
                    ),
                )
            )
        else:
            case_out.append(
                StudentCaseResultOut(
                    ordinal=cr.ordinal,
                    is_public=False,
                    verdict=cr.verdict,
                    time_ms=None,
                    memory_kb=None,
                    stderr=None,
                )
            )

    return StudentSubmissionOut(
        id=sub.id,
        test_id=sub.test_id,
        problem_id=sub.problem_id,
        language=sub.language,
        status=sub.status,
        verdict=sub.verdict,
        passed_count=sub.passed_count,
        total_count=sub.total_count,
        peak_time_ms=sub.peak_time_ms,
        peak_memory_kb=sub.peak_memory_kb,
        compile_output=(
            sub.compile_output if sub.verdict in {Verdict.CE, Verdict.IE} else ""
        ),
        case_results=case_out,
        created_at=sub.created_at,
        judged_at=sub.judged_at,
    )


def compute_problem_progress_map(
    db: Session, student_id: uuid.UUID, test_id: uuid.UUID
) -> dict[uuid.UUID, tuple[str, int]]:
    rows = (
        db.query(Submission.problem_id, Submission.status, Submission.verdict)
        .filter(Submission.student_id == student_id, Submission.test_id == test_id)
        .all()
    )
    stats: dict[uuid.UUID, tuple[int, bool]] = {}
    for pid, _st, verdict in rows:
        if pid is None:
            continue
        cnt, solved = stats.get(pid, (0, False))
        stats[pid] = (cnt + 1, solved or verdict == Verdict.AC)

    out: dict[uuid.UUID, tuple[str, int]] = {}
    for pid, (cnt, solved) in stats.items():
        progress = "SOLVED" if solved else ("ATTEMPTED" if cnt > 0 else "NOT_ATTEMPTED")
        out[pid] = (progress, cnt)
    return out


def ensure_problem_in_test(db: Session, test_id: uuid.UUID, problem_id: uuid.UUID) -> TestProblem:
    tp = (
        db.query(TestProblem)
        .filter(TestProblem.test_id == test_id, TestProblem.problem_id == problem_id)
        .first()
    )
    if tp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Problem is not part of this test.",
        )
    return tp


def has_in_flight_submission(
    db: Session, student_id: uuid.UUID, test_id: uuid.UUID, problem_id: uuid.UUID
) -> uuid.UUID | None:
    row = (
        db.query(Submission.id)
        .filter(
            Submission.student_id == student_id,
            Submission.test_id == test_id,
            Submission.problem_id == problem_id,
            Submission.status.in_([SubmissionStatus.QUEUED, SubmissionStatus.RUNNING]),
        )
        .first()
    )
    return row[0] if row is not None else None
