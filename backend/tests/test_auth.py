from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import generate_token, hash_token
from app.db.base import utcnow
from app.models.email_log import EmailLog
from app.models.enums import AuthTokenType, EmailTemplateType, UserRole
from app.models.user import AuthToken, User
from tests.conftest import create_user_in_db, login_and_get_csrf


def test_student_register_verify_and_login_flow(
    client: TestClient, db_session: Session
) -> None:
    # Weak password rejected
    bad = client.post(
        "/api/auth/register",
        json={"email": "s1@example.com", "full_name": "Student One", "password": "weak"},
    )
    assert bad.status_code == 422

    # Valid registration
    reg = client.post(
        "/api/auth/register",
        json={"email": "s1@example.com", "full_name": "Student One", "password": "Password123"},
    )
    assert reg.status_code == 201

    # Duplicate rejected
    dup = client.post(
        "/api/auth/register",
        json={"email": "s1@example.com", "full_name": "Student One", "password": "Password123"},
    )
    assert dup.status_code == 409

    # Login blocked before verification
    unverified_login = client.post(
        "/api/auth/login",
        json={"email": "s1@example.com", "password": "Password123"},
    )
    assert unverified_login.status_code == 403
    assert unverified_login.json()["detail"]["code"] == "EMAIL_NOT_VERIFIED"

    # Extract verification token from queued email body
    email_row = (
        db_session.query(EmailLog)
        .filter(
            EmailLog.recipient_email == "s1@example.com",
            EmailLog.template_type == EmailTemplateType.EMAIL_VERIFICATION,
        )
        .first()
    )
    assert email_row is not None
    token = email_row.body_text.split("token=")[-1].splitlines()[0].strip()

    ver = client.post("/api/auth/verify-email", json={"token": token})
    assert ver.status_code == 200

    # Reusing same token fails
    ver_again = client.post("/api/auth/verify-email", json={"token": token})
    assert ver_again.status_code == 400

    # Standard login succeeds
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "s1@example.com", "password": "Password123"},
    )
    assert login_resp.status_code == 200
    csrf = login_resp.json()["csrf_token"]
    assert login_resp.json()["user"]["role"] == "STUDENT"

    # /me returns session user
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "s1@example.com"

    # Logout requires CSRF token
    no_csrf = client.post("/api/auth/logout")
    assert no_csrf.status_code == 403

    ok_logout = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert ok_logout.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_separate_admin_and_standard_portals(client: TestClient, db_session: Session) -> None:
    create_user_in_db(db_session, email="admin@example.com", full_name="Admin", role=UserRole.ADMIN)
    create_user_in_db(
        db_session, email="teacher@example.com", full_name="Teacher", role=UserRole.TEACHER
    )
    create_user_in_db(
        db_session, email="student@example.com", full_name="Student", role=UserRole.STUDENT
    )

    # Admin blocked from standard login
    r1 = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "Password123!"})
    assert r1.status_code == 403

    # Teacher & Student blocked from admin login
    r2 = client.post(
        "/api/auth/admin/login", json={"email": "teacher@example.com", "password": "Password123!"}
    )
    assert r2.status_code == 403

    r3 = client.post(
        "/api/auth/admin/login", json={"email": "student@example.com", "password": "Password123!"}
    )
    assert r3.status_code == 403

    # Admin login succeeds on /api/auth/admin/login
    csrf = login_and_get_csrf(client, email="admin@example.com", admin_portal=True)
    assert csrf


def test_login_lockout_after_repeated_failures(client: TestClient, db_session: Session) -> None:
    create_user_in_db(
        db_session, email="lock@example.com", full_name="Lock User", role=UserRole.STUDENT
    )

    for _ in range(5):
        resp = client.post("/api/auth/login", json={"email": "lock@example.com", "password": "wrong"})
        assert resp.status_code == 401

    locked = client.post(
        "/api/auth/login", json={"email": "lock@example.com", "password": "Password123!"}
    )
    assert locked.status_code == 423


def test_forgot_and_reset_password_revokes_sessions(
    client: TestClient, db_session: Session
) -> None:
    create_user_in_db(
        db_session, email="resetme@example.com", full_name="Reset User", role=UserRole.TEACHER
    )
    login_and_get_csrf(client, email="resetme@example.com", admin_portal=False)
    assert client.get("/api/auth/me").status_code == 200

    fp = client.post("/api/auth/forgot-password", json={"email": "resetme@example.com"})
    assert fp.status_code == 200

    mail = (
        db_session.query(EmailLog)
        .filter(
            EmailLog.recipient_email == "resetme@example.com",
            EmailLog.template_type == EmailTemplateType.PASSWORD_RESET,
        )
        .first()
    )
    assert mail is not None
    token = mail.body_text.split("token=")[-1].splitlines()[0].strip()

    rst = client.post(
        "/api/auth/reset-password",
        json={"token": token, "new_password": "NewPassword456!"},
    )
    assert rst.status_code == 200

    # Existing session must be revoked
    assert client.get("/api/auth/me").status_code == 401

    # New password works
    new_login = client.post(
        "/api/auth/login",
        json={"email": "resetme@example.com", "password": "NewPassword456!"},
    )
    assert new_login.status_code == 200


def test_accept_invite_and_expired_token_handling(
    client: TestClient, db_session: Session
) -> None:
    user = User(
        email="invited@example.com",
        full_name="Old Name",
        role=UserRole.TEACHER,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    expired_raw = generate_token()
    db_session.add(
        AuthToken(
            user_id=user.id,
            token_type=AuthTokenType.ACCOUNT_INVITE,
            token_hash=hash_token(expired_raw),
            expires_at=utcnow() - timedelta(hours=1),
        )
    )
    valid_raw = generate_token()
    db_session.add(
        AuthToken(
            user_id=user.id,
            token_type=AuthTokenType.ACCOUNT_INVITE,
            token_hash=hash_token(valid_raw),
            expires_at=utcnow() + timedelta(hours=24),
        )
    )
    db_session.commit()

    bad = client.post(
        "/api/auth/accept-invite",
        json={"token": expired_raw, "password": "ValidPassword123"},
    )
    assert bad.status_code == 400

    ok = client.post(
        "/api/auth/accept-invite",
        json={"token": valid_raw, "full_name": "Prof. Ada", "password": "ValidPassword123"},
    )
    assert ok.status_code == 200

    login_ok = client.post(
        "/api/auth/login",
        json={"email": "invited@example.com", "password": "ValidPassword123"},
    )
    assert login_ok.status_code == 200
    assert login_ok.json()["user"]["full_name"] == "Prof. Ada"
