import pytest
from sqlalchemy.orm import Session

from app.cli.seed import seed_essentials
from app.core.config import get_settings
from app.models.enums import UserRole
from app.models.settings import PlatformSettings
from app.models.user import User
from app.schemas.auth import LoginRequest


def test_seed_essentials_idempotent(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@codegrade.dev")
    monkeypatch.setenv("ADMIN_PASSWORD", "StrongAdminPass123!")
    get_settings.cache_clear()

    created_first = seed_essentials(db_session)
    assert created_first is True

    created_second = seed_essentials(db_session)
    assert created_second is False

    admins = db_session.query(User).filter(User.role == UserRole.ADMIN).all()
    assert len(admins) == 1
    assert admins[0].email == "admin@codegrade.dev"
    assert db_session.get(PlatformSettings, 1) is not None

    # Seeded admin email must be accepted by LoginRequest validation
    login_payload = LoginRequest(email=admins[0].email, password="StrongAdminPass123!")
    assert login_payload.email == "admin@codegrade.dev"


def test_seed_rejects_reserved_local_domain(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@codegrade.local")
    monkeypatch.setenv("ADMIN_PASSWORD", "StrongAdminPass123!")
    get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="not a valid email address"):
        seed_essentials(db_session)

    get_settings.cache_clear()


def test_seed_refuses_production_without_admin_password(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@codegrade.dev")
    monkeypatch.setenv("ADMIN_PASSWORD", "")
    get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="production mode"):
        seed_essentials(db_session)

    get_settings.cache_clear()
