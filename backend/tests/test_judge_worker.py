from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.enums import SubmissionStatus, UserRole, Verdict
from app.models.submission import Submission, SubmissionCaseResult
from app.services.judge_worker import (
    enqueue_submission,
    process_judge_job,
    reap_stuck_jobs,
)
from app.services.verdict_service import CaseSpec
from tests.conftest import create_user_in_db, login_and_get_csrf


def _make_submission(db: Session, student_id, *, max_retries: int = 3) -> Submission:
    sub = Submission(
        student_id=student_id,
        language="python",
        source_code="print(int(input()) * 2)",
        max_retries=max_retries,
    )
    enqueue_submission(db, sub)
    db.commit()
    db.refresh(sub)
    return sub


def test_judge_worker_persists_ac_and_prevents_double_claim(db_session: Session) -> None:
    student = create_user_in_db(
        db_session, email="coder@example.com", full_name="Coder", role=UserRole.STUDENT
    )
    sub = _make_submission(db_session, student.id)
    cases = [
        CaseSpec(case_id="c1", stdin="2\n", expected_output="4\n", is_public=True),
        CaseSpec(case_id="c2", stdin="5\n", expected_output="10\n", is_public=False),
    ]

    def _fake_runner(**_kwargs):
        return {
            "compile_status": "OK",
            "results": [
                {"case_id": "c1", "status": "OK", "stdout": "4\n", "time_ms": 11, "memory_kb": 512},
                {"case_id": "c2", "status": "OK", "stdout": "10\n", "time_ms": 19, "memory_kb": 768},
            ],
        }

    done = process_judge_job(db_session, sub.id, cases, runner_fn=_fake_runner)
    assert done is not None
    assert done.status == SubmissionStatus.FINISHED
    assert done.verdict == Verdict.AC
    assert done.passed_count == 2
    assert done.total_count == 2

    saved_cases = (
        db_session.query(SubmissionCaseResult)
        .filter(SubmissionCaseResult.submission_id == sub.id)
        .all()
    )
    assert len(saved_cases) == 2

    # Second claim on already-FINISHED submission must return None
    assert process_judge_job(db_session, sub.id, cases, runner_fn=_fake_runner) is None


def test_judge_worker_ie_auto_retry_and_exhaustion(db_session: Session) -> None:
    student = create_user_in_db(
        db_session, email="retry@example.com", full_name="Retry", role=UserRole.STUDENT
    )
    sub = _make_submission(db_session, student.id, max_retries=2)
    cases = [CaseSpec(case_id="c1", stdin="", expected_output="ok")]

    def _ie_runner(**_kwargs):
        return {"compile_status": "IE", "compile_output": "runner offline", "results": []}

    first = process_judge_job(db_session, sub.id, cases, runner_fn=_ie_runner)
    assert first is not None
    assert first.status == SubmissionStatus.QUEUED
    assert first.verdict is None
    assert first.retry_count == 1
    assert first.next_retry_at is not None

    second = process_judge_job(db_session, sub.id, cases, runner_fn=_ie_runner)
    assert second is not None
    assert second.status == SubmissionStatus.FINISHED
    assert second.verdict == Verdict.IE
    assert second.retry_count == 2


def test_reap_stuck_jobs_and_admin_queue_monitor(
    client: TestClient, db_session: Session
) -> None:
    admin = create_user_in_db(
        db_session, email="ops@example.com", full_name="Ops Admin", role=UserRole.ADMIN
    )
    student = create_user_in_db(
        db_session, email="s@example.com", full_name="Student", role=UserRole.STUDENT
    )

    queued_sub = _make_submission(db_session, student.id)
    stuck_sub = _make_submission(db_session, student.id, max_retries=2)
    stuck_sub.status = SubmissionStatus.RUNNING
    stuck_sub.started_at = utcnow() - timedelta(minutes=10)
    failed_sub = _make_submission(db_session, student.id)
    failed_sub.status = SubmissionStatus.FINISHED
    failed_sub.verdict = Verdict.IE
    db_session.commit()

    recovered = reap_stuck_jobs(db_session, timeout_seconds=120)
    assert recovered == 1
    db_session.refresh(stuck_sub)
    assert stuck_sub.status == SubmissionStatus.QUEUED
    assert stuck_sub.retry_count == 1

    # Add one fresh RUNNING submission to verify all 3 monitor counters
    running_sub = _make_submission(db_session, admin.id)
    running_sub.status = SubmissionStatus.RUNNING
    running_sub.started_at = utcnow()
    db_session.commit()

    csrf = login_and_get_csrf(client, email="ops@example.com", admin_portal=True)
    resp = client.get("/api/admin/system/status", headers={"X-CSRF-Token": csrf})
    assert resp.status_code == 200
    assert resp.json()["judging_queue"] == {"queued": 2, "running": 1, "failed": 1}
    assert queued_sub.status == SubmissionStatus.QUEUED
