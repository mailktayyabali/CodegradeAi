import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import app.db.session as db_session_mod
from app.models.enums import UserRole
from app.worker.main import _submit_email_task
from tests.conftest import create_user_in_db, login_and_get_csrf


def test_get_redis_client_reuses_singleton_pool(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    class _FakeRedis:
        def __init__(self, url: str) -> None:
            self.url = url

    def _fake_from_url(url: str, **_kwargs):
        calls.append(url)
        return _FakeRedis(url)

    monkeypatch.setattr(db_session_mod, "_redis_client", None)
    monkeypatch.setattr(db_session_mod, "_redis_client_url", None)
    monkeypatch.setattr(db_session_mod.redis.Redis, "from_url", staticmethod(_fake_from_url))
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/9")
    db_session_mod.get_settings.cache_clear()

    first = db_session_mod.get_redis_client()
    second = db_session_mod.get_redis_client()
    assert first is second
    assert len(calls) == 1

    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/10")
    db_session_mod.get_settings.cache_clear()
    third = db_session_mod.get_redis_client()
    assert third is not first
    assert len(calls) == 2

    monkeypatch.setattr(db_session_mod, "_redis_client", None)
    monkeypatch.setattr(db_session_mod, "_redis_client_url", None)
    db_session_mod.get_settings.cache_clear()


def test_admin_system_status_uses_scan_iter_not_keys(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    create_user_in_db(
        db_session, email="scanadmin@example.com", full_name="Scan Admin", role=UserRole.ADMIN
    )
    csrf = login_and_get_csrf(client, email="scanadmin@example.com", admin_portal=True)

    class _FakeScanRedis:
        def ping(self) -> bool:
            return True

        def keys(self, *_args, **_kwargs):
            raise AssertionError("Blocking Redis KEYS must not be used")

        def scan_iter(self, match: str = "", count: int = 100):
            assert match == "worker:heartbeat:*"
            assert count > 0
            yield "worker:heartbeat:worker-1"

    monkeypatch.setattr("app.api.admin.get_redis_client", lambda: _FakeScanRedis())
    resp = client.get("/api/admin/system/status", headers={"X-CSRF-Token": csrf})
    assert resp.status_code == 200
    assert resp.json()["active_workers"] == ["worker-1"]


def test_submit_email_task_dispatches_and_ignores_malformed_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[uuid.UUID] = []
    done = threading.Event()

    def _fake_run(email_id: uuid.UUID, sem: threading.BoundedSemaphore) -> None:
        seen.append(email_id)
        sem.release()
        done.set()

    monkeypatch.setattr("app.worker.main._run_email_task", _fake_run)
    sem = threading.BoundedSemaphore(1)
    with ThreadPoolExecutor(max_workers=1) as pool:
        _submit_email_task(pool, sem, "not-a-uuid")
        assert seen == []

        target_id = uuid.uuid4()
        _submit_email_task(pool, sem, str(target_id))
        assert done.wait(timeout=5)
    assert seen == [target_id]


def test_schedule_redis_lpush_waits_for_commit_and_drops_on_rollback(
    db_session: Session,
) -> None:
    pushed: list[tuple[str, str]] = []

    class _FakeQueueRedis:
        def lpush(self, key: str, value: str) -> None:
            pushed.append((key, value))

    fake = _FakeQueueRedis()
    # Active transaction rollback drops queued pushes (matches enqueue_* after db.flush()).
    db_session.begin()
    db_session_mod.schedule_redis_lpush(db_session, fake, "q:test", "job-rollback")
    assert pushed == []
    db_session.rollback()
    assert pushed == []

    # Active transaction commit flushes queued pushes after DB commit.
    db_session.begin()
    db_session_mod.schedule_redis_lpush(db_session, fake, "q:test", "job-commit")
    assert pushed == []
    db_session.commit()
    assert pushed == [("q:test", "job-commit")]
