import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from tests.conftest import create_user_in_db, login_and_get_csrf


def _seed_two_public_eight_hidden(
    client: TestClient, problem_id: str, headers: dict[str, str]
) -> None:
    payload = [
        {"input": "1 2\n", "expected_output": "3\n", "is_public": True, "weight": 1.0},
        {"input": "3 4\n", "expected_output": "7\n", "is_public": True, "weight": 1.0},
    ]
    for idx in range(8):
        payload.append(
            {
                "input": f"HIDDEN_SENTINEL_IN_7731_{idx} {idx + 10}\n",
                "expected_output": f"HIDDEN_SENTINEL_OUT_9914_{idx}\n",
                "is_public": False,
                "weight": 2.0,
            }
        )
    resp = client.post(
        f"/api/problems/{problem_id}/test-cases/bulk",
        headers=headers,
        files={"file": ("cases.json", json.dumps(payload).encode("utf-8"), "application/json")},
    )
    assert resp.status_code == 201, resp.text
    assert resp.json() == {"imported_count": 10, "public_count": 2, "hidden_count": 8}


def test_problem_lifecycle_reference_gate_and_hidden_isolation(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    create_user_in_db(
        db_session, email="teacher1@example.com", full_name="Prof Ada", role=UserRole.TEACHER
    )
    create_user_in_db(
        db_session, email="student1@example.com", full_name="Student Bob", role=UserRole.STUDENT
    )
    create_user_in_db(
        db_session, email="admin1@example.com", full_name="Sys Admin", role=UserRole.ADMIN
    )

    # 1. Teacher creates draft problem
    t_csrf = login_and_get_csrf(client, email="teacher1@example.com")
    t_headers = {"X-CSRF-Token": t_csrf}

    # Exceeding Admin max time limit rejected
    too_slow = client.post(
        "/api/problems",
        headers=t_headers,
        json={
            "title": "Sum Two Numbers",
            "statement_md": "Read two integers and output their sum.",
            "time_limit_ms": 25000,
        },
    )
    assert too_slow.status_code == 422

    created = client.post(
        "/api/problems",
        headers=t_headers,
        json={
            "title": "Sum Two Numbers",
            "statement_md": "## Sum\nRead two numbers and output the result.",
            "input_format_md": "Two values",
            "output_format_md": "One value",
            "constraints_md": "Small values",
            "difficulty": "EASY",
            "tags": ["Math", "Basics", "math"],
            "time_limit_ms": 2000,
            "memory_limit_mb": 256,
            "judge_marking_notes": "SECRET_MARKING_NOTE_DO_NOT_LEAK",
        },
    )
    assert created.status_code == 201, created.text
    problem_id = created.json()["id"]
    assert created.json()["status"] == "DRAFT"
    assert created.json()["tags"] == ["math", "basics"]

    # Upsert starter code
    sc = client.put(
        f"/api/problems/{problem_id}/starter-codes",
        headers=t_headers,
        json={"language": "python", "code": "print(input())\n"},
    )
    assert sc.status_code == 200

    # Publish blocked with <2 public / <8 hidden
    early_pub = client.post(f"/api/problems/{problem_id}/publish", headers=t_headers)
    assert early_pub.status_code == 422

    # Upload 2 public + 8 hidden test cases with secret sentinel markers
    _seed_two_public_eight_hidden(client, problem_id, t_headers)

    # Publish still blocked without verified reference solution
    no_ref_pub = client.post(f"/api/problems/{problem_id}/publish", headers=t_headers)
    assert no_ref_pub.status_code == 422

    # Upload reference solution
    ref_resp = client.put(
        f"/api/problems/{problem_id}/reference-solution",
        headers=t_headers,
        json={"language": "python", "source_code": "# SECRET_REFERENCE_CODE_9981\nprint('ok')"},
    )
    assert ref_resp.status_code == 200

    # Mock runner returning WA on one hidden case -> verify-and-publish MUST block publish!
    def _failing_runner(*, cases, **_kwargs):
        results = []
        for idx, c in enumerate(cases):
            out = "WRONG_OUTPUT\n" if idx == 5 else (
                "3\n" if idx == 0 else "7\n" if idx == 1 else f"HIDDEN_SENTINEL_OUT_9914_{idx - 2}\n"
            )
            results.append(
                {"case_id": c["case_id"], "status": "OK", "stdout": out, "stderr": "", "time_ms": 12, "memory_kb": 1024}
            )
        return {"compile_status": "OK", "compile_output": "", "results": results}

    monkeypatch.setattr("app.services.problem_service.call_runner", _failing_runner)
    fail_pub = client.post(f"/api/problems/{problem_id}/verify-and-publish", headers=t_headers)
    assert fail_pub.status_code == 422
    assert fail_pub.json()["detail"]["code"] == "REFERENCE_VERIFICATION_FAILED"
    assert fail_pub.json()["detail"]["report"]["passed_count"] == 9

    # Mock runner returning exact expected outputs -> verify-and-publish succeeds!
    def _passing_runner(*, cases, **_kwargs):
        results = []
        for idx, c in enumerate(cases):
            out = (
                "3\n" if idx == 0 else "7\n" if idx == 1 else f"HIDDEN_SENTINEL_OUT_9914_{idx - 2}\n"
            )
            results.append(
                {"case_id": c["case_id"], "status": "OK", "stdout": out, "stderr": "", "time_ms": 15, "memory_kb": 2048}
            )
        return {"compile_status": "OK", "compile_output": "", "results": results}

    monkeypatch.setattr("app.services.problem_service.call_runner", _passing_runner)
    ok_pub = client.post(f"/api/problems/{problem_id}/verify-and-publish", headers=t_headers)
    assert ok_pub.status_code == 200, ok_pub.text
    assert ok_pub.json()["status"] == "PUBLISHED"
    assert ok_pub.json()["reference_verified_at"] is not None

    # 2. Verify Admin has Read-All access but CANNOT mutate teacher problem
    a_csrf = login_and_get_csrf(client, email="admin1@example.com", admin_portal=True)
    assert client.get(f"/api/problems/{problem_id}").status_code == 200
    assert (
        client.post(
            "/api/problems",
            headers={"X-CSRF-Token": a_csrf},
            json={"title": "Admin Attempt", "statement_md": "Should be forbidden for admin"},
        ).status_code
        == 403
    )

    # 3. Student RBAC, Enrollment Gate & Hidden Test Case Zero-Leak Assertion
    login_and_get_csrf(client, email="student1@example.com")
    assert client.get("/api/problems").status_code == 403
    assert client.get(f"/api/problems/{problem_id}").status_code == 403
    # Unenrolled student cannot peek at a published problem before/without an opened test
    assert client.get(f"/api/student/problems/{problem_id}").status_code == 403

    # Enroll student in an opened test containing this problem
    t_csrf = login_and_get_csrf(client, email="teacher1@example.com")
    t_headers = {"X-CSRF-Token": t_csrf}
    from datetime import timedelta

    from app.db.base import utcnow

    now = utcnow()
    test_resp = client.post(
        "/api/tests",
        headers=t_headers,
        json={
            "title": "Gate Test",
            "opens_at": (now - timedelta(minutes=5)).isoformat(),
            "closes_at": (now + timedelta(hours=1)).isoformat(),
            "duration_minutes": 30,
            "allowed_languages": ["python"],
            "problems": [{"problem_id": problem_id, "display_order": 0}],
        },
    )
    assert test_resp.status_code == 201, test_resp.text
    test_id = test_resp.json()["id"]
    assign_resp = client.post(
        f"/api/tests/{test_id}/assign",
        headers=t_headers,
        json={"student_emails": ["student1@example.com"]},
    )
    assert assign_resp.status_code == 200

    login_and_get_csrf(client, email="student1@example.com")
    stud_resp = client.get(f"/api/student/problems/{problem_id}")
    assert stud_resp.status_code == 200
    stud_data = stud_resp.json()
    assert len(stud_data["public_test_cases"]) == 2
    raw_text = stud_resp.text
    assert "HIDDEN_SENTINEL_IN_7731" not in raw_text
    assert "HIDDEN_SENTINEL_OUT_9914" not in raw_text
    assert "SECRET_MARKING_NOTE_DO_NOT_LEAK" not in raw_text
    assert "SECRET_REFERENCE_CODE_9981" not in raw_text

    # 4. Modifying a test case invalidates verification; archiving hides from student
    t_csrf = login_and_get_csrf(client, email="teacher1@example.com")
    t_headers = {"X-CSRF-Token": t_csrf}
    first_case_id = ok_pub.json()["test_cases"][0]["id"]
    upd_case = client.patch(
        f"/api/problems/{problem_id}/test-cases/{first_case_id}",
        headers=t_headers,
        json={"weight": 3.0},
    )
    assert upd_case.status_code == 200
    after_edit = client.get(f"/api/problems/{problem_id}").json()
    assert after_edit["reference_verified_at"] is None
    assert after_edit["status"] == "DRAFT"

    arch = client.post(f"/api/problems/{problem_id}/archive", headers=t_headers)
    assert arch.status_code == 200
    assert arch.json()["status"] == "ARCHIVED"

    login_and_get_csrf(client, email="student1@example.com")
    assert client.get(f"/api/student/problems/{problem_id}").status_code == 404


def test_problem_list_pagination_tag_filter_and_crud_routes(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    create_user_in_db(
        db_session, email="tcrud@example.com", full_name="Prof CRUD", role=UserRole.TEACHER
    )
    t_csrf = login_and_get_csrf(client, email="tcrud@example.com")
    t_headers = {"X-CSRF-Token": t_csrf}

    # Authoring limits endpoint
    lim = client.get("/api/problems/meta/limits")
    assert lim.status_code == 200
    assert "python" in lim.json()["enabled_languages"]

    # Create 2 problems with distinct tags
    p1 = client.post(
        "/api/problems",
        headers=t_headers,
        json={
            "title": "Graph BFS",
            "statement_md": "Traverse a graph using breadth-first search.",
            "difficulty": "MEDIUM",
            "tags": ["graphs", "bfs"],
        },
    ).json()
    p2 = client.post(
        "/api/problems",
        headers=t_headers,
        json={
            "title": "Array Sum",
            "statement_md": "Compute sum of integers in an array.",
            "difficulty": "EASY",
            "tags": ["arrays"],
        },
    ).json()

    _seed_two_public_eight_hidden(client, p1["id"], t_headers)

    # List pagination without tag filter uses SQL counts
    page1 = client.get("/api/problems?page=1&page_size=1")
    assert page1.status_code == 200
    assert page1.json()["total"] == 2
    assert len(page1.json()["items"]) == 1

    # Tag filter returns only matching problem with accurate counts
    tagged = client.get("/api/problems?tag=graphs")
    assert tagged.status_code == 200
    assert tagged.json()["total"] == 1
    item = tagged.json()["items"][0]
    assert item["id"] == p1["id"]
    assert item["public_case_count"] == 2
    assert item["hidden_case_count"] == 8

    # Update title & execution limit
    upd = client.patch(
        f"/api/problems/{p2['id']}",
        headers=t_headers,
        json={"title": "Array Sum Revised", "time_limit_ms": 1500},
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Array Sum Revised"
    assert upd.json()["slug"].startswith("array-sum-revised")

    # Starter code upsert & delete
    client.put(
        f"/api/problems/{p1['id']}/starter-codes",
        headers=t_headers,
        json={"language": "python", "code": "# starter"},
    )
    del_sc = client.delete(f"/api/problems/{p1['id']}/starter-codes/python", headers=t_headers)
    assert del_sc.status_code == 200

    # Add & delete single test case
    added_tc = client.post(
        f"/api/problems/{p1['id']}/test-cases",
        headers=t_headers,
        json={"is_public": True, "weight": 2.0, "input_text": "0\n", "expected_output_text": "0\n"},
    )
    assert added_tc.status_code == 201
    tc_id = added_tc.json()["id"]
    assert (
        client.delete(f"/api/problems/{p1['id']}/test-cases/{tc_id}", headers=t_headers).status_code
        == 200
    )

    # Verify reference + explicit publish + edit time limit reverts PUBLISHED -> DRAFT
    client.put(
        f"/api/problems/{p1['id']}/reference-solution",
        headers=t_headers,
        json={"language": "python", "source_code": "print('ok')"},
    )

    def _pass_all(*, cases, **_kwargs):
        return {
            "compile_status": "OK",
            "compile_output": "",
            "results": [
                {
                    "case_id": c["case_id"],
                    "status": "OK",
                    "stdout": "3\n" if i == 0 else "7\n" if i == 1 else f"HIDDEN_SENTINEL_OUT_9914_{i - 2}\n",
                    "stderr": "",
                    "time_ms": 10,
                    "memory_kb": 1024,
                }
                for i, c in enumerate(cases)
            ],
        }

    monkeypatch.setattr("app.services.problem_service.call_runner", _pass_all)
    vr = client.post(f"/api/problems/{p1['id']}/verify-reference", headers=t_headers)
    assert vr.status_code == 200
    assert vr.json()["passed"] is True

    pub = client.post(f"/api/problems/{p1['id']}/publish", headers=t_headers)
    assert pub.status_code == 200
    assert pub.json()["status"] == "PUBLISHED"

    re_edit = client.patch(
        f"/api/problems/{p1['id']}",
        headers=t_headers,
        json={"time_limit_ms": 1000},
    )
    assert re_edit.status_code == 200
    assert re_edit.json()["status"] == "DRAFT"
    assert re_edit.json()["reference_verified_at"] is None

    # Oversized bulk upload rejected cleanly (bounded read > 5 MB)
    oversized = b"[" + (b"a" * (5 * 1024 * 1024 + 64)) + b"]"
    too_large = client.post(
        f"/api/problems/{p1['id']}/test-cases/bulk",
        headers=t_headers,
        files={"file": ("big.json", oversized, "application/json")},
    )
    assert too_large.status_code == 400

