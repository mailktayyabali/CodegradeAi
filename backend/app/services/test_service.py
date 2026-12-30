import secrets
import uuid
from datetime import datetime, timedelta

import redis
from sqlalchemy.orm import Session

from app.api.deps import ensure_utc
from app.db.base import utcnow
from app.models.enums import EmailTemplateType, ProblemStatus, SubmissionStatus
from app.models.problem import Problem
from app.models.submission import Submission
from app.models.test import CodeDraft, Test, TestEnrollment, TestProblem
from app.models.user import User
from app.services.email_service import enqueue_email
from app.services.judge_worker import enqueue_submission

_ACCESS_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_access_code(db: Session, length: int = 8) -> str:
    """Generate a unique unambiguous uppercase access code."""
    for _ in range(25):
        code = "".join(secrets.choice(_ACCESS_CODE_ALPHABET) for _ in range(length))
        if db.query(Test.id).filter(Test.access_code == code).first() is None:
            return code
    return secrets.token_hex(6).upper()


def compute_effective_deadline(test: Test, started_at: datetime) -> datetime:
    """Compute server-authoritative exam deadline capped by test.closes_at."""
    start_utc = ensure_utc(started_at)
    closes_utc = ensure_utc(test.closes_at)
    personal_end = start_utc + timedelta(minutes=test.duration_minutes)
    return min(personal_end, closes_utc)


def is_enrollment_active(
    test: Test,
    enrollment: TestEnrollment,
    now: datetime | None = None,
) -> bool:
    """Return True only when the student has started and is within the server clock window."""
    ref = now or utcnow()
    if enrollment.submitted_at is not None or enrollment.started_at is None:
        return False
    if ref < ensure_utc(test.opens_at):
        return False
    deadline = (
        ensure_utc(enrollment.expires_at)
        if enrollment.expires_at is not None
        else compute_effective_deadline(test, enrollment.started_at)
    )
    return ref < deadline


def ensure_student_can_access_problem(
    db: Session,
    student_id: uuid.UUID,
    problem_id: uuid.UUID,
    now: datetime | None = None,
) -> bool:
    """Allow student read access only via an enrollment in an already-opened test."""
    ref = now or utcnow()
    row = (
        db.query(Test.id)
        .join(TestProblem, TestProblem.test_id == Test.id)
        .join(TestEnrollment, TestEnrollment.test_id == Test.id)
        .filter(
            TestProblem.problem_id == problem_id,
            TestEnrollment.student_id == student_id,
            Test.opens_at <= ref,
        )
        .first()
    )
    return row is not None


def auto_submit_expired_enrollments(
    db: Session,
    redis_client: redis.Redis | None = None,
    *,
    limit: int = 50,
) -> int:
    """Auto-submit latest unsubmitted code drafts for enrollments past server expiry."""
    now = utcnow()
    expired_rows = (
        db.query(TestEnrollment)
        .filter(
            TestEnrollment.submitted_at.is_(None),
            TestEnrollment.started_at.is_not(None),
            TestEnrollment.expires_at.is_not(None),
            TestEnrollment.expires_at <= now,
        )
        .order_by(TestEnrollment.expires_at.asc())
        .limit(limit)
        .all()
    )
    auto_count = 0
    for enrollment in expired_rows:
        test = db.get(Test, enrollment.test_id)
        student = db.get(User, enrollment.student_id)
        if test is None:
            enrollment.submitted_at = now
            enrollment.auto_submitted = True
            db.commit()
            auto_count += 1
            continue

        test_problems = (
            db.query(TestProblem)
            .filter(TestProblem.test_id == test.id)
            .order_by(TestProblem.display_order.asc())
            .all()
        )
        for tp in test_problems:
            problem = db.get(Problem, tp.problem_id)
            if problem is None or problem.status != ProblemStatus.PUBLISHED:
                continue

            # Skip if an active submission is already queued/running for this problem.
            in_flight = (
                db.query(Submission.id)
                .filter(
                    Submission.student_id == enrollment.student_id,
                    Submission.test_id == test.id,
                    Submission.problem_id == problem.id,
                    Submission.status.in_([SubmissionStatus.QUEUED, SubmissionStatus.RUNNING]),
                )
                .first()
            )
            if in_flight is not None:
                continue

            draft = (
                db.query(CodeDraft)
                .filter(
                    CodeDraft.student_id == enrollment.student_id,
                    CodeDraft.test_id == test.id,
                    CodeDraft.problem_id == problem.id,
                )
                .order_by(CodeDraft.updated_at.desc())
                .first()
            )
            if draft is None or not draft.source_code.strip():
                continue

            sub = Submission(
                student_id=enrollment.student_id,
                test_id=test.id,
                problem_id=problem.id,
                language=draft.language,
                source_code=draft.source_code,
                comparison_mode=problem.comparison_mode,
                float_tolerance=problem.float_tolerance,
                stop_on_first_fail=problem.stop_on_first_fail,
                time_limit_ms=problem.time_limit_ms,
                memory_limit_mb=problem.memory_limit_mb,
            )
            enqueue_submission(db, sub, redis_client=redis_client)

            if student is not None:
                enqueue_email(
                    db,
                    recipient_email=student.email,
                    template_type=EmailTemplateType.SUBMISSION_RECEIVED,
                    context={"full_name": student.full_name, "problem_title": problem.title},
                    redis_client=redis_client,
                )

        enrollment.submitted_at = now
        enrollment.auto_submitted = True
        db.commit()
        auto_count += 1

    return auto_count
