import logging
import uuid
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import redis
from sqlalchemy import and_, or_, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utcnow
from app.db.session import schedule_redis_lpush
from app.models.enums import SubmissionStatus, Verdict
from app.models.problem import TestCase
from app.models.submission import Submission, SubmissionCaseResult
from app.services.ai_judge_service import enqueue_ai_judge
from app.services.runner_client import call_runner
from app.services.verdict_service import CaseSpec, evaluate_execution_response

logger = logging.getLogger(__name__)

JUDGE_QUEUE_KEY = "codegrade:judge_queue"


def enqueue_submission(
    db: Session,
    submission: Submission,
    redis_client: redis.Redis | None = None,
) -> Submission:
    """Persist a queued submission and best-effort notify the Redis judge queue."""
    submission.status = SubmissionStatus.QUEUED
    submission.next_retry_at = None
    db.add(submission)
    db.flush()

    schedule_redis_lpush(db, redis_client, JUDGE_QUEUE_KEY, str(submission.id))

    return submission


def _claim_submission(db: Session, submission_id: uuid.UUID) -> Submission | None:
    """Atomically transition a QUEUED submission to RUNNING to prevent double-judging."""
    now = utcnow()
    result = db.execute(
        update(Submission)
        .where(
            Submission.id == submission_id,
            Submission.status == SubmissionStatus.QUEUED,
        )
        .values(status=SubmissionStatus.RUNNING, started_at=now)
    )
    if result.rowcount != 1:
        db.rollback()
        return None
    db.commit()
    claimed = db.get(Submission, submission_id)
    if claimed is not None:
        db.refresh(claimed)
    return claimed


def process_judge_job(
    db: Session,
    submission_id: uuid.UUID,
    cases: list[CaseSpec],
    *,
    runner_fn: Callable[..., dict[str, Any]] = call_runner,
    redis_client: redis.Redis | None = None,
    enqueue_ai: bool = True,
) -> Submission | None:
    """Claim, execute in isolated runner, evaluate outside sandbox, and persist verdict.

    Returns None if the submission was already claimed/finished by another worker.
    """
    submission = _claim_submission(db, submission_id)
    if submission is None:
        return None

    runner_cases = [{"case_id": c.case_id, "stdin": c.stdin} for c in cases]
    raw_response = runner_fn(
        language=submission.language,
        source_code=submission.source_code,
        cases=runner_cases,
        time_limit_ms=submission.time_limit_ms,
        memory_limit_mb=submission.memory_limit_mb,
        stop_on_first_fail=submission.stop_on_first_fail,
    )

    judgment = evaluate_execution_response(
        raw_response,
        cases,
        comparison_mode=submission.comparison_mode,
        float_tolerance=submission.float_tolerance,
        stop_on_first_fail=submission.stop_on_first_fail,
    )

    now = utcnow()
    if judgment.overall_verdict == Verdict.IE:
        submission.retry_count += 1
        submission.last_error = (judgment.compile_output or "Internal runner error.")[:1000]
        if submission.retry_count < submission.max_retries:
            backoff_seconds = 5 * (2 ** (submission.retry_count - 1))
            submission.status = SubmissionStatus.QUEUED
            submission.verdict = None
            submission.started_at = None
            submission.next_retry_at = now + timedelta(seconds=backoff_seconds)
            db.commit()
            db.refresh(submission)
            return submission

        submission.status = SubmissionStatus.FINISHED
        submission.verdict = Verdict.IE
        submission.compile_output = judgment.compile_output
        submission.judged_at = now
        submission.next_retry_at = None
        db.commit()
        db.refresh(submission)
        return submission

    # Clear prior case rows on rejudge/retry before storing fresh outcomes.
    db.query(SubmissionCaseResult).filter(
        SubmissionCaseResult.submission_id == submission.id
    ).delete()

    for idx, case_res in enumerate(judgment.case_results):
        parsed_case_id: uuid.UUID | None = None
        try:
            parsed_case_id = uuid.UUID(case_res.case_id)
        except ValueError:
            parsed_case_id = None

        db.add(
            SubmissionCaseResult(
                submission_id=submission.id,
                test_case_id=parsed_case_id,
                ordinal=idx,
                is_public=case_res.is_public,
                verdict=case_res.verdict,
                time_ms=case_res.time_ms,
                memory_kb=case_res.memory_kb,
                actual_output=case_res.actual_output,
                stderr=case_res.stderr,
            )
        )

    submission.status = SubmissionStatus.FINISHED
    submission.verdict = judgment.overall_verdict
    submission.passed_count = judgment.passed_count
    submission.total_count = judgment.total_count
    submission.peak_time_ms = judgment.peak_time_ms
    submission.peak_memory_kb = judgment.peak_memory_kb
    submission.compile_output = judgment.compile_output
    submission.last_error = None
    submission.next_retry_at = None
    submission.judged_at = now
    db.flush()
    if enqueue_ai:
        try:
            enqueue_ai_judge(db, submission, redis_client=redis_client)
        except Exception as exc:
            logger.warning("Failed enqueueing AI evaluation for %s: %s", submission.id, exc)
    db.commit()
    db.refresh(submission)
    return submission


def reap_stuck_jobs(
    db: Session,
    *,
    timeout_seconds: int | None = None,
) -> int:
    """Recover submissions stuck in RUNNING past deadline (e.g., after worker crash)."""
    settings = get_settings()
    stuck_after = timeout_seconds if timeout_seconds is not None else settings.judge_stuck_timeout_seconds
    now = utcnow()
    cutoff = now - timedelta(seconds=stuck_after)

    stuck_rows = (
        db.query(Submission)
        .filter(
            Submission.status == SubmissionStatus.RUNNING,
            Submission.started_at.is_not(None),
            Submission.started_at <= cutoff,
        )
        .all()
    )
    recovered = 0
    for row in stuck_rows:
        row.retry_count += 1
        row.last_error = "Recovered stuck RUNNING job after worker timeout."
        if row.retry_count < row.max_retries:
            row.status = SubmissionStatus.QUEUED
            row.verdict = None
            row.started_at = None
            row.next_retry_at = now
        else:
            row.status = SubmissionStatus.FINISHED
            row.verdict = Verdict.IE
            row.judged_at = now
            row.next_retry_at = None
        recovered += 1

    if recovered:
        db.commit()
    return recovered


def load_cases_for_submission(db: Session, submission: Submission) -> list[CaseSpec] | None:
    """Load public and hidden test cases for a submission's problem from PostgreSQL."""
    if submission.problem_id is None:
        return None
    rows = (
        db.query(TestCase)
        .filter(TestCase.problem_id == submission.problem_id)
        .order_by(TestCase.is_public.desc(), TestCase.ordinal.asc())
        .all()
    )
    if not rows:
        return None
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


def process_submission_from_db(
    db: Session,
    submission_id: uuid.UUID,
    *,
    cases_loader: Callable[[Session, Submission], list[CaseSpec] | None] = load_cases_for_submission,
    runner_fn: Callable[..., dict[str, Any]] = call_runner,
    redis_client: redis.Redis | None = None,
    enqueue_ai: bool = True,
) -> Submission | None:
    """Load test cases for a queued submission and judge it atomically."""
    sub = db.get(Submission, submission_id)
    if sub is None or sub.status != SubmissionStatus.QUEUED:
        return None

    cases = cases_loader(db, sub)
    if not cases:
        claimed = _claim_submission(db, submission_id)
        if claimed is None:
            return None
        claimed.status = SubmissionStatus.FINISHED
        claimed.verdict = Verdict.IE
        claimed.last_error = "Submission has no problem or test cases configured."
        claimed.judged_at = utcnow()
        claimed.next_retry_at = None
        db.commit()
        db.refresh(claimed)
        return claimed

    return process_judge_job(
        db,
        submission_id,
        cases,
        runner_fn=runner_fn,
        redis_client=redis_client,
        enqueue_ai=enqueue_ai,
    )


def sweep_pending_submissions(
    db: Session,
    cases_loader: Callable[[Session, Submission], list[CaseSpec] | None] = load_cases_for_submission,
    *,
    limit: int = 20,
    runner_fn: Callable[..., dict[str, Any]] = call_runner,
) -> int:
    """Process due QUEUED submissions from DB using a caller-supplied cases loader."""
    now = utcnow()
    rows = (
        db.query(Submission)
        .filter(
            and_(
                Submission.status == SubmissionStatus.QUEUED,
                or_(
                    Submission.next_retry_at.is_(None),
                    Submission.next_retry_at <= now,
                ),
            )
        )
        .order_by(Submission.created_at.asc())
        .limit(limit)
        .all()
    )
    processed = 0
    for sub in rows:
        result = process_submission_from_db(
            db,
            sub.id,
            cases_loader=cases_loader,
            runner_fn=runner_fn,
        )
        if result is not None:
            processed += 1
    return processed
