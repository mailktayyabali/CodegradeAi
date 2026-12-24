from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from app.models.user import User
from tests.conftest import create_user_in_db, login_and_get_csrf


def test_non_admin_blocked_from_admin_endpoints(client: TestClient, db_session: Session) -> None:
    create_user_in_db(
        db_session, email="stud@example.com", full_name="Student", role=UserRole.STUDENT
    )
    login_and_get_csrf(client, email="stud@example.com")

    assert client.get("/api/admin/users").status_code == 403
    assert client.get("/api/admin/settings").status_code == 403
    assert client.get("/api/admin/audit-logs").status_code == 403
    assert client.get("/api/admin/email-logs").status_code == 403


def test_admin_user_crud_and_safety_guards(client: TestClient, db_session: Session) -> None:
    admin = create_user_in_db(
        db_session, email="boss@example.com", full_name="Boss Admin", role=UserRole.ADMIN
    )
    csrf = login_and_get_csrf(client, email="boss@example.com", admin_portal=True)
    headers = {"X-CSRF-Token": csrf}

    # Create teacher with invite
    create_resp = client.post(
        "/api/admin/users",
        headers=headers,
        json={
            "email": "judge1@example.com",
            "full_name": "Judge One",
            "role": "TEACHER",
            "send_invite": True,
        },
    )
    assert create_resp.status_code == 201
    teacher_id = create_resp.json()["id"]

    # List & search
    listed = client.get("/api/admin/users?role=TEACHER&search=judge1")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    # Deactivate teacher
    upd = client.patch(
        f"/api/admin/users/{teacher_id}",
        headers=headers,
        json={"is_active": False, "full_name": "Judge One Updated"},
    )
    assert upd.status_code == 200
    assert upd.json()["is_active"] is False
    assert upd.json()["full_name"] == "Judge One Updated"

    # Guard: cannot deactivate or delete self
    self_deact = client.patch(
        f"/api/admin/users/{admin.id}",
        headers=headers,
        json={"is_active": False},
    )
    assert self_deact.status_code == 400

    self_del = client.delete(f"/api/admin/users/{admin.id}", headers=headers)
    assert self_del.status_code == 400

    # Guard: cannot demote last active admin
    demote_last = client.patch(
        f"/api/admin/users/{admin.id}",
        headers=headers,
        json={"role": "TEACHER"},
    )
    assert demote_last.status_code == 400

    # Delete teacher
    del_resp = client.delete(f"/api/admin/users/{teacher_id}", headers=headers)
    assert del_resp.status_code == 200


def test_admin_bulk_csv_student_import(client: TestClient, db_session: Session) -> None:
    create_user_in_db(
        db_session, email="boss@example.com", full_name="Boss Admin", role=UserRole.ADMIN
    )
    create_user_in_db(
        db_session, email="existing@example.com", full_name="Existing", role=UserRole.STUDENT
    )
    csrf = login_and_get_csrf(client, email="boss@example.com", admin_portal=True)
    headers = {"X-CSRF-Token": csrf}

    # Missing required header rejected
    bad_csv = b"name,mail\nAlice,a@example.com\n"
    bad_resp = client.post(
        "/api/admin/users/import-csv",
        headers=headers,
        files={"file": ("bad.csv", bad_csv, "text/csv")},
    )
    assert bad_resp.status_code == 400

    csv_content = (
        b"email,full_name,password\n"
        b"s101@example.com,Student 101,StrongPass123\n"
        b"s102@example.com,Student 102,\n"
        b"existing@example.com,Duplicate Student,\n"
        b"not-an-email,Bad Email,\n"
        b"s103@example.com,Weak Pw Student,abc\n"
    )

    ok_resp = client.post(
        "/api/admin/users/import-csv",
        headers=headers,
        files={"file": ("students.csv", csv_content, "text/csv")},
    )
    assert ok_resp.status_code == 200
    data = ok_resp.json()
    assert data["created_count"] == 2
    assert data["skipped_count"] == 1
    assert data["error_count"] == 2

    s101 = db_session.query(User).filter(User.email == "s101@example.com").first()
    assert s101 is not None
    assert s101.role == UserRole.STUDENT
    assert s101.email_verified_at is not None

    s102 = db_session.query(User).filter(User.email == "s102@example.com").first()
    assert s102 is not None
    assert s102.email_verified_at is None


def test_admin_list_users_serializes_legacy_reserved_tld_email(
    client: TestClient, db_session: Session
) -> None:
    create_user_in_db(
        db_session, email="admin@example.com", full_name="Current Admin", role=UserRole.ADMIN
    )
    create_user_in_db(
        db_session,
        email="legacy@codegrade.local",
        full_name="Legacy Admin",
        role=UserRole.ADMIN,
    )
    login_and_get_csrf(client, email="admin@example.com", admin_portal=True)

    resp = client.get("/api/admin/users?page=1&page_size=20")
    assert resp.status_code == 200
    emails = [item["email"] for item in resp.json()["items"]]
    assert "legacy@codegrade.local" in emails
