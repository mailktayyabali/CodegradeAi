from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.enums import EmailStatus, EmailTemplateType, UserRole
from app.services.email_service import (
    enqueue_email,
    process_email_job,
    render_email_template,
)
from app.worker.main import sweep_pending_emails
from tests.conftest import create_user_in_db, login_and_get_csrf


class FakeSuccessTransport:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def send(self, **kwargs) -> None:
        self.sent.append(kwargs)


class FakeFailingTransport:
    def send(self, **_kwargs) -> None:
        raise ConnectionRefusedError("SMTP connection refused")


def test_all_six_email_templates_render_cleanly() -> None:
    for tpl in EmailTemplateType:
        subject, text, html = render_email_template(
            tpl,
            {
                "full_name": "Test Student",
                "token": "sampletoken123",
                "role": "STUDENT",
                "test_title": "Midterm Exam",
                "problem_title": "Two Sum",
            },
        )
        assert subject
        assert "Test Student" in text
        assert "Test Student" in html


def test_email_delivery_and_failure_retry(
    client: TestClient, db_session: Session
) -> None:
    log_row = enqueue_email(
        db_session,
        recipient_email="student@example.com",
        template_type=EmailTemplateType.EMAIL_VERIFICATION,
        context={"full_name": "Student", "token": "abc123tokenxyz"},
    )
    db_session.commit()
    assert log_row.status == EmailStatus.QUEUED

    # Failing transport logs error and schedules retry without raising
    failed = process_email_job(db_session, log_row.id, transport=FakeFailingTransport())
    assert failed.status == EmailStatus.FAILED
    assert failed.attempt_count == 1
    assert "SMTP connection refused" in (failed.last_error or "")
    assert failed.next_retry_at is not None

    # Admin manually retries via API
    create_user_in_db(
        db_session, email="mailadmin@example.com", full_name="Admin", role=UserRole.ADMIN
    )
    csrf = login_and_get_csrf(client, email="mailadmin@example.com", admin_portal=True)

    logs_resp = client.get("/api/admin/email-logs?status=FAILED")
    assert logs_resp.status_code == 200
    assert logs_resp.json()["total"] == 1

    retry_resp = client.post(
        f"/api/admin/email-logs/{log_row.id}/retry",
        headers={"X-CSRF-Token": csrf},
    )
    assert retry_resp.status_code == 200

    # Succeeding transport delivers and marks SENT
    fake_ok = FakeSuccessTransport()
    sent = process_email_job(db_session, log_row.id, transport=fake_ok)
    assert sent.status == EmailStatus.SENT
    assert sent.sent_at is not None
    assert len(fake_ok.sent) == 1
    assert fake_ok.sent[0]["recipient"] == "student@example.com"


def test_worker_sweep_processes_queued_emails(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    log_row = enqueue_email(
        db_session,
        recipient_email="sweep@example.com",
        template_type=EmailTemplateType.TEST_ASSIGNED,
        context={"full_name": "Sweep Student", "test_title": "Quiz 1"},
    )
    db_session.commit()

    @contextmanager
    def _fake_session_local():
        yield db_session

    delivered: list[str] = []

    def _fake_process(db: Session, email_id) -> object:
        delivered.append(str(email_id))
        return process_email_job(db, email_id, transport=FakeSuccessTransport())

    monkeypatch.setattr("app.worker.main.SessionLocal", _fake_session_local)
    monkeypatch.setattr("app.worker.main.process_email_job", _fake_process)

    count = sweep_pending_emails()
    assert count == 1
    assert delivered == [str(log_row.id)]

