import re
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.enums import ProblemStatus, Verdict
from app.models.problem import Problem, ReferenceSolution, TestCase
from app.services.runner_client import call_runner
from app.services.settings_service import get_or_create_platform_settings
from app.services.verdict_service import CaseSpec, evaluate_execution_response

MIN_PUBLIC_CASES_TO_PUBLISH = 2
MIN_HIDDEN_CASES_TO_PUBLISH = 8
MAX_PREVIEW_CHARS = 500


class ProblemRuleError(ValueError):
    """Domain validation error (limits, publish gate, language allowlist)."""


def generate_unique_slug(db: Session, title: str, *, exclude_id: uuid.UUID | None = None) -> str:
    """Create a URL-safe unique slug from a problem title."""
    base = re.sub(r"[^a-z0-9]+", "-", title.lower().strip()).strip("-") or "problem"
    base = base[:180]
    candidate = base
    suffix = 1
    while True:
        query = db.query(Problem.id).filter(Problem.slug == candidate)
        if exclude_id is not None:
            query = query.filter(Problem.id != exclude_id)
        if query.first() is None:
            return candidate
        suffix += 1
        candidate = f"{base}-{suffix}"


def validate_problem_limits(db: Session, *, time_limit_ms: int, memory_limit_mb: int) -> None:
    """Ensure problem execution limits stay within Admin platform caps."""
    cfg = get_or_create_platform_settings(db)
    if time_limit_ms > cfg.max_time_limit_ms:
        raise ProblemRuleError(
            f"Time limit ({time_limit_ms} ms) exceeds platform maximum ({cfg.max_time_limit_ms} ms)."
        )
    if memory_limit_mb > cfg.max_memory_limit_mb:
        raise ProblemRuleError(
            f"Memory limit ({memory_limit_mb} MB) exceeds platform maximum ({cfg.max_memory_limit_mb} MB)."
        )


def validate_enabled_language(db: Session, language: str) -> str:
    """Ensure language key is currently enabled in PlatformSettings."""
    lang = language.strip().lower()
    cfg = get_or_create_platform_settings(db)
    if lang not in cfg.enabled_languages:
        raise ProblemRuleError(
            f"Language '{lang}' is not enabled. Enabled languages: {', '.join(cfg.enabled_languages)}"
        )
    return lang


def invalidate_reference_verification(problem: Problem) -> None:
    """Clear verification stamp and unpublish whenever test cases, limits, or reference code change."""
    problem.reference_verified_at = None
    if problem.status == ProblemStatus.PUBLISHED:
        problem.status = ProblemStatus.DRAFT
    if problem.reference_solution is not None:
        problem.reference_solution.verified_at = None
        problem.reference_solution.last_verified_verdict = None


def get_public_test_cases(db: Session, problem_id: uuid.UUID) -> list[TestCase]:
    """Student-safe repository query: returns ONLY public example test cases."""
    return (
        db.query(TestCase)
        .filter(TestCase.problem_id == problem_id, TestCase.is_public.is_(True))
        .order_by(TestCase.ordinal.asc(), TestCase.created_at.asc())
        .all()
    )


def get_problem_case_specs(db: Session, problem_id: uuid.UUID) -> list[CaseSpec]:
    """Load ordered CaseSpec list for server-side judging & reference verification."""
    rows = (
        db.query(TestCase)
        .filter(TestCase.problem_id == problem_id)
        .order_by(TestCase.ordinal.asc(), TestCase.created_at.asc())
        .all()
    )
    return [
        CaseSpec(
            case_id=str(tc.id),
            stdin=tc.input_text,
            expected_output=tc.expected_output_text,
            is_public=tc.is_public,
            weight=tc.weight,
        )
        for tc in rows
    ]


def count_test_cases(problem: Problem) -> tuple[int, int]:
    """Return (public_count, hidden_count) for a Problem."""
    public_count = sum(1 for tc in problem.test_cases if tc.is_public)
    hidden_count = len(problem.test_cases) - public_count
    return public_count, hidden_count


def verify_reference_solution(
    db: Session,
    problem: Problem,
    *,
    runner_fn: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run the problem's reference solution against EVERY test case inside the sandbox."""
    active_runner = runner_fn or call_runner
    ref: ReferenceSolution | None = problem.reference_solution
    if ref is None or not ref.source_code.strip():
        raise ProblemRuleError("Upload a reference solution before running verification.")

    validate_enabled_language(db, ref.language)
    validate_problem_limits(
        db,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
    )

    test_cases = (
        db.query(TestCase)
        .filter(TestCase.problem_id == problem.id)
        .order_by(TestCase.ordinal.asc(), TestCase.created_at.asc())
        .all()
    )
    if not test_cases:
        raise ProblemRuleError("Add test cases before verifying the reference solution.")

    specs = [
        CaseSpec(
            case_id=str(tc.id),
            stdin=tc.input_text,
            expected_output=tc.expected_output_text,
            is_public=tc.is_public,
            weight=tc.weight,
        )
        for tc in test_cases
    ]
    by_id = {str(tc.id): tc for tc in test_cases}

    # Always run ALL cases (stop_on_first_fail=False) so teachers see every failing test case.
    raw_response = active_runner(
        language=ref.language,
        source_code=ref.source_code,
        cases=[{"case_id": s.case_id, "stdin": s.stdin} for s in specs],
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        stop_on_first_fail=False,
    )
    judgment = evaluate_execution_response(
        raw_response,
        specs,
        comparison_mode=problem.comparison_mode,
        float_tolerance=problem.float_tolerance,
        stop_on_first_fail=False,
    )

    passed = judgment.overall_verdict == Verdict.AC and judgment.passed_count == len(specs)
    now = utcnow()

    case_entries = []
    for res in judgment.case_results:
        tc = by_id.get(res.case_id)
        case_entries.append(
            {
                "case_id": res.case_id,
                "ordinal": tc.ordinal if tc else 0,
                "is_public": res.is_public,
                "verdict": res.verdict.value,
                "time_ms": res.time_ms,
                "memory_kb": res.memory_kb,
                "actual_preview": res.actual_output[:MAX_PREVIEW_CHARS],
                "expected_preview": (tc.expected_output_text if tc else "")[:MAX_PREVIEW_CHARS],
                "stderr": res.stderr[:MAX_PREVIEW_CHARS],
            }
        )

    report = {
        "passed": passed,
        "overall_verdict": judgment.overall_verdict.value,
        "passed_count": judgment.passed_count,
        "total_count": judgment.total_count,
        "peak_time_ms": judgment.peak_time_ms,
        "peak_memory_kb": judgment.peak_memory_kb,
        "compile_output": judgment.compile_output[:4000],
        "verified_at": now.isoformat() if passed else None,
        "cases": case_entries,
    }

    ref.last_verified_verdict = judgment.overall_verdict
    ref.verification_report_json = report
    ref.verified_at = now if passed else None
    problem.reference_verified_at = now if passed else None

    db.flush()
    return report


def publish_problem(db: Session, problem: Problem) -> Problem:
    """Enforce Section 3.2 publishing gate: >=2 public, >=8 hidden, verified 100% AC reference."""
    validate_problem_limits(
        db,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
    )

    public_count, hidden_count = count_test_cases(problem)
    if public_count < MIN_PUBLIC_CASES_TO_PUBLISH:
        raise ProblemRuleError(
            f"At least {MIN_PUBLIC_CASES_TO_PUBLISH} public test cases are required before publishing (found {public_count})."
        )
    if hidden_count < MIN_HIDDEN_CASES_TO_PUBLISH:
        raise ProblemRuleError(
            f"At least {MIN_HIDDEN_CASES_TO_PUBLISH} hidden test cases are required before publishing (found {hidden_count})."
        )

    ref = problem.reference_solution
    if (
        ref is None
        or problem.reference_verified_at is None
        or ref.last_verified_verdict != Verdict.AC
    ):
        raise ProblemRuleError(
            "Reference solution must be verified and pass 100% of test cases within limits before publishing."
        )

    problem.status = ProblemStatus.PUBLISHED
    db.flush()
    return problem
