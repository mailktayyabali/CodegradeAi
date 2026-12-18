from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from tests.conftest import create_user_in_db, login_and_get_csrf


def test_admin_settings_audit_logs_and_system_status(
    client: TestClient, db_session: Session
) -> None:
    create_user_in_db(
        db_session, email="sysadmin@example.com", full_name="Sys Admin", role=UserRole.ADMIN
    )
    csrf = login_and_get_csrf(client, email="sysadmin@example.com", admin_portal=True)
    headers = {"X-CSRF-Token": csrf}

    # Fetch defaults
    get_resp = client.get("/api/admin/settings")
    assert get_resp.status_code == 200
    assert "python" in get_resp.json()["enabled_languages"]

    # Reject unsupported language
    bad_lang = client.patch(
        "/api/admin/settings",
        headers=headers,
        json={"enabled_languages": ["cobol"]},
    )
    assert bad_lang.status_code == 422

    # Reject empty language list
    empty_lang = client.patch(
        "/api/admin/settings",
        headers=headers,
        json={"enabled_languages": []},
    )
    assert empty_lang.status_code == 422

    # Valid update
    patch_resp = client.patch(
        "/api/admin/settings",
        headers=headers,
        json={
            "enabled_languages": ["python", "cpp"],
            "max_time_limit_ms": 3000,
            "ai_enabled": False,
        },
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["enabled_languages"] == ["python", "cpp"]
    assert patch_resp.json()["ai_enabled"] is False

    # Audit log captured login + settings update
    audit_resp = client.get("/api/admin/audit-logs?action=PLATFORM_SETTINGS_UPDATED")
    assert audit_resp.status_code == 200
    assert audit_resp.json()["total"] == 1

    # System status returns user breakdown & email/queue summaries
    sys_resp = client.get("/api/admin/system/status")
    assert sys_resp.status_code == 200
    sys_data = sys_resp.json()
    assert sys_data["users_by_role"]["ADMIN"] == 1
    assert sys_data["judging_queue"] == {"queued": 0, "running": 0, "failed": 0}
