import json
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.email_log import EmailLog
from app.models.enums import EmailTemplateType, SubmissionStatus, UserRole, Verdict
from app.models.test import TestEnrollment
from app.services.judge_worker import process_submission_from_db
from app.services.test_service import auto_submit_expired_enrollments
from tests.conftest import create_user_in_db, login_and_get_csrf


def _publish_problem_with_sentinels(
    client: TestClient, headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> str:
    created = client.post(
        "/api/problems",
        headers=headers,
        json={
            "title": "Double Input",
            "statement_md": "Double the given number.",
            "time_limit_ms": 2000,
            "memory_limit_mb": 256,
        },
    )
    assert created.status_code == 201, created.text
    pid = created.json()["id"]

    cases = [
        {"input": "2\n", "expected_output": "4\n", "is_public": True},
        {"input": "5\n", "expected_output": "10\n", "is_public": True},
    ]
    for i in range(8):
        cases.append(
            {
                "input": f"SENTINEL_IN_9944_{i}\n",
                "expected_output": f"SENTINEL_OUT_8811_{i}\n",
                "is_public": False,
            }
        )
    imp = client.post(
        f"/api/problems/{pid}/test-cases/bulk",
        headers=headers,
        files={"file": ("cases.json", json.dumps(cases).encode("utf-8"), "application/json")},
    )
    assert imp.status_code == 201

    assert (
        client.put(
            f"/api/problems/{pid}/reference-solution",
            headers=headers,
            json={"language": "python", "source_code": "print(input())"},
        ).status_code
        == 200
    )

    def _pass_runner(*, cases, **_kwargs):
        out_map = {"2\n": "4\n", "5\n": "10\n"}
        for i in range(8):
            out_map[f"SENTINEL_IN_9944_{i}\n"] = f"SENTINEL_OUT_8811_{i}\n"
        return {
            "compile_status": "OK",
            "compile_output": "",
            "results": [
                {
                    "case_id": c["case_id"],
                    "status": "OK",
                    "stdout": out_map[c["stdin"]],
                    "stderr": "",
                    "time_ms": 10,
                    "memory_kb": 1024,
                }
                for c in cases
            ],
        }

    monkeypatch.setattr("app.services.problem_service.call_runner", _pass_runner)
    pub = client.post(f"/api/problems/{pid}/verify-and-publish", headers=headers)
    assert pub.status_code == 200, pub.text
    return pid


def test_phase4_full_timed_test_flow_idor_zero_leak_and_auto_submit(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.tests.get_redis_client", lambda: None)

    create_user_in_db(
        db_session, email="judge@example.com", full_name="Judge One", role=UserRole.TEACHER
    )
    s1 = create_user_in_db(
        db_session, email="alice@example.com", full_name="Alice", role=UserRole.STUDENT
    )
    create_user_in_db(
        db_session, email="bob@example.com", full_name="Bob", role=UserRole.STUDENT
    )

    t_csrf = login_and_get_csrf(client, email="judge@example.com")
    t_headers = {"X-CSRF-Token": t_csrf}
    pid = _publish_problem_with_sentinels(client, t_headers, monkeypatch)

    # Draft problem must be rejected
    draft_resp = client.post(
        "/api/problems",
        headers=t_headers,
        json={"title": "Unpublished Draft", "statement_md": "Draft only"},
    )
    now = utcnow()
    bad_test = client.post(
        "/api/tests",
        headers=t_headers,
        json={
            "title": "Should Fail",
            "opens_at": (now - timedelta(minutes=10)).isoformat(),
            "closes_at": (now + timedelta(hours=2)).isoformat(),
            "duration_minutes": 45,
            "allowed_languages": ["python"],
            "problems": [{"problem_id": draft_resp.json()["id"]}],
        },
    )
    assert bad_test.status_code == 422

    # Create valid timed test with access password
    created_test = client.post(
        "/api/tests",
        headers=t_headers,
        json={
            "title": "Midterm Practical",
            "description": "Solve all problems honestly.",
            "opens_at": (now - timedelta(minutes=10)).isoformat(),
            "closes_at": (now + timedelta(hours=2)).isoformat(),
            "duration_minutes": 45,
            "allowed_languages": ["python"],
            "max_submissions_per_problem": 2,
            "access_password": "ExamPass123",
            "problems": [{"problem_id": pid, "display_order": 0}],
        },
    )
    assert created_test.status_code == 201, created_test.text
    test_id = created_test.json()["id"]
    access_code = created_test.json()["access_code"]
    assert "access_password_hash" not in created_test.text

    # Assign Alice -> queues TEST_ASSIGNED email
    assign_resp = client.post(
        f"/api/tests/{test_id}/assign",
        headers=t_headers,
        json={"student_emails": ["alice@example.com", "ghost@example.com"]},
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["assigned_count"] == 1
    assert assign_resp.json()["not_found_emails"] == ["ghost@example.com"]
    assert (
        db_session.query(EmailLog)
        .filter(
            EmailLog.recipient_email == "alice@example.com",
            EmailLog.template_type == EmailTemplateType.TEST_ASSIGNED,
        )
        .count()
        == 1
    )

    # Bob tries joining with wrong password -> 403; right password -> 200
    b_csrf = login_and_get_csrf(client, email="bob@example.com")
    b_headers = {"X-CSRF-Token": b_csrf}
    assert (
        client.post(
            "/api/student/tests/join",
            headers=b_headers,
            json={"access_code": access_code, "access_password": "wrong"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/student/tests/join",
            headers=b_headers,
            json={"access_code": access_code, "access_password": "ExamPass123"},
        ).status_code
        == 200
    )

    # Alice starts attempt -> server-authoritative deadline set
    a_csrf = login_and_get_csrf(client, email="alice@example.com")
    a_headers = {"X-CSRF-Token": a_csrf}
    started = client.post(f"/api/student/tests/{test_id}/start", headers=a_headers)
    assert started.status_code == 200
    assert started.json()["expires_at"] is not None

    # Autosave draft & verify teacher live draft view
    saved_draft = client.put(
        f"/api/student/tests/{test_id}/problems/{pid}/draft",
        headers=a_headers,
        json={"language": "python", "source_code": "x = int(input())\nprint(x * 2)\n"},
    )
    assert saved_draft.status_code == 200

    # Run executes ONLY public cases + custom stdin (never hidden!)
    seen_stdin: list[str] = []

    def _run_spy(*, cases, **_kwargs):
        seen_stdin.extend(c["stdin"] for c in cases)
        return {
            "compile_status": "OK",
            "compile_output": "",
            "results": [
                {
                    "case_id": c["case_id"],
                    "status": "OK",
                    "stdout": "4\n" if c["stdin"] == "2\n" else "10\n",
                    "stderr": "",
                    "time_ms": 8,
                    "memory_kb": 512,
                }
                for c in cases
            ],
        }

    monkeypatch.setattr("app.api.tests.student_routes.call_runner", _run_spy)
    run_resp = client.post(
        f"/api/student/tests/{test_id}/problems/{pid}/run",
        headers=a_headers,
        json={"language": "python", "source_code": "print(4)", "custom_input": "9\n"},
    )
    assert run_resp.status_code == 200, run_resp.text
    assert seen_stdin == ["2\n", "5\n", "9\n"]
    assert "SENTINEL_IN_9944" not in str(seen_stdin)

    # Log integrity event (valid ok, oversized rejected)
    assert (
        client.post(
            f"/api/student/tests/{test_id}/integrity-events",
            headers=a_headers,
            json={"problem_id": pid, "event_type": "PASTE", "metadata_json": {"length": 42}},
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/student/tests/{test_id}/integrity-events",
            headers=a_headers,
            json={"event_type": "TAB_HIDDEN", "metadata_json": {"blob": "x" * 3000}},
        ).status_code
        == 422
    )

    # Submit enforces single in-flight mutex (409 on duplicate)
    sub1 = client.post(
        f"/api/student/tests/{test_id}/problems/{pid}/submit",
        headers=a_headers,
        json={"language": "python", "source_code": "int(input())"},
    )
    assert sub1.status_code == 202, sub1.text
    sub_id = sub1.json()["id"]

    dup = client.post(
        f"/api/student/tests/{test_id}/problems/{pid}/submit",
        headers=a_headers,
        json={"language": "python", "source_code": "print(1)"},
    )
    assert dup.status_code == 409

    # Judge fails on hidden case with sentinel echoed inside stderr -> student MUST NOT see sentinel!
    def _leak_runner(*, cases, **_kwargs):
        results = []
        for idx, c in enumerate(cases):
            if idx < 2:
                results.append(
                    {
                        "case_id": c["case_id"],
                        "status": "OK",
                        "stdout": "4\n" if idx == 0 else "10\n",
                        "stderr": "",
                        "time_ms": 5,
                        "memory_kb": 512,
                    }
                )
            else:
                results.append(
                    {
                        "case_id": c["case_id"],
                        "status": "RE",
                        "stdout": "SENTINEL_ACTUAL_777",
                        "stderr": f"ValueError: invalid literal: '{c['stdin']}'",
                        "time_ms": 7,
                        "memory_kb": 600,
                    }
                )
        return {"compile_status": "OK", "compile_output": "", "results": results}

    done = process_submission_from_db(db_session, uuid.UUID(sub_id), runner_fn=_leak_runner)
    assert done is not None
    assert done.status == SubmissionStatus.FINISHED
    assert done.verdict == Verdict.RE

    stud_sub = client.get(f"/api/student/submissions/{sub_id}")
    assert stud_sub.status_code == 200
    raw = stud_sub.text
    assert "SENTINEL_IN_9944" not in raw
    assert "SENTINEL_OUT_8811" not in raw
    assert "SENTINEL_ACTUAL_777" not in raw
    hidden_row = [r for r in stud_sub.json()["case_results"] if not r["is_public"]][0]
    assert hidden_row["verdict"] == "RE"
    assert hidden_row["stderr"] is None

    # Horizontal IDOR guard: Bob cannot read Alice's submission!
    login_and_get_csrf(client, email="bob@example.com")
    assert client.get(f"/api/student/submissions/{sub_id}").status_code == 404

    # Teacher sees live drafts & integrity events
    login_and_get_csrf(client, email="judge@example.com")
    assert len(client.get(f"/api/tests/{test_id}/drafts").json()) == 1
    assert len(client.get(f"/api/tests/{test_id}/integrity-events").json()) == 1

    # Expire Alice's enrollment -> auto-submit worker submits latest draft
    enroll = (
        db_session.query(TestEnrollment)
        .filter(TestEnrollment.test_id == uuid.UUID(test_id), TestEnrollment.student_id == s1.id)
        .first()
    )
    assert enroll is not None
    enroll.expires_at = utcnow() - timedelta(minutes=1)
    db_session.commit()

    count = auto_submit_expired_enrollments(db_session)
    assert count == 1
    db_session.refresh(enroll)
    assert enroll.auto_submitted is True
    assert enroll.submitted_at is not None


def test_phase4_fixup_staff_routes_run_semaphore_and_finish_lock(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.api.tests.student_routes as student_routes_mod

    monkeypatch.setattr("app.api.tests.get_redis_client", lambda: None)

    create_user_in_db(
        db_session, email="t_fix@example.com", full_name="Teacher Fix", role=UserRole.TEACHER
    )
    create_user_in_db(
        db_session, email="s_fix@example.com", full_name="Student Fix", role=UserRole.STUDENT
    )
    create_user_in_db(
        db_session, email="a_fix@example.com", full_name="Admin Fix", role=UserRole.ADMIN
    )

    t_csrf = login_and_get_csrf(client, email="t_fix@example.com")
    t_headers = {"X-CSRF-Token": t_csrf}
    pid = _publish_problem_with_sentinels(client, t_headers, monkeypatch)

    now = utcnow()
    created = client.post(
        "/api/tests",
        headers=t_headers,
        json={
            "title": "Fixup Quiz",
            "opens_at": (now - timedelta(minutes=5)).isoformat(),
            "closes_at": (now + timedelta(hours=2)).isoformat(),
            "duration_minutes": 30,
            "allowed_languages": ["python"],
            "problems": [{"problem_id": pid}],
        },
    )
    assert created.status_code == 201
    test_id = created.json()["id"]

    # Staff update & search
    upd = client.patch(
        f"/api/tests/{test_id}",
        headers=t_headers,
        json={"title": "Fixup Quiz Updated", "duration_minutes": 45},
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Fixup Quiz Updated"
    assert upd.json()["duration_minutes"] == 45

    listed = client.get("/api/tests?search=Updated")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    # Assign & verify admin read-only access
    client.post(
        f"/api/tests/{test_id}/assign",
        headers=t_headers,
        json={"student_emails": ["s_fix@example.com"]},
    )
    a_csrf = login_and_get_csrf(client, email="a_fix@example.com", admin_portal=True)
    assert client.get(f"/api/tests/{test_id}/submissions").status_code == 200
    assert (
        client.patch(
            f"/api/tests/{test_id}",
            headers={"X-CSRF-Token": a_csrf},
            json={"title": "Admin Blocked"},
        ).status_code
        == 403
    )

    # Student starts attempt; verify /run fails fast with 429 when semaphore is exhausted
    s_csrf = login_and_get_csrf(client, email="s_fix@example.com")
    s_headers = {"X-CSRF-Token": s_csrf}
    assert client.post(f"/api/student/tests/{test_id}/start", headers=s_headers).status_code == 200

    class _BusySem:
        def acquire(self, blocking: bool = False) -> bool:
            assert blocking is False
            return False

        def release(self) -> None:
            pass

    monkeypatch.setattr(student_routes_mod, "_RUN_SEMAPHORE", _BusySem())
    busy_run = client.post(
        f"/api/student/tests/{test_id}/problems/{pid}/run",
        headers=s_headers,
        json={"language": "python", "source_code": "print(1)"},
    )
    assert busy_run.status_code == 429

    # Finish locks attempt -> subsequent draft writes rejected
    fin = client.post(f"/api/student/tests/{test_id}/finish", headers=s_headers)
    assert fin.status_code == 200
    assert fin.json()["submitted_at"] is not None

    late_draft = client.put(
        f"/api/student/tests/{test_id}/problems/{pid}/draft",
        headers=s_headers,
        json={"language": "python", "source_code": "print(2)"},
    )
    assert late_draft.status_code == 400

