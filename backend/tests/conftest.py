from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.rate_limit import rate_limiter
from app.core.security import hash_password
from app.db.base import Base, utcnow
from app.db.session import get_db
from app.main import app
from app.models.enums import UserRole
from app.models.user import User


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_codegrade.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    rate_limiter.reset_memory()
    monkeypatch.setattr("app.api.auth.get_redis_client", lambda: None)
    monkeypatch.setattr("app.api.admin.get_redis_client", lambda: None)
    monkeypatch.setattr("app.api.health.get_redis_client", lambda: None)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def create_user_in_db(
    db: Session,
    *,
    email: str,
    full_name: str,
    role: UserRole,
    password: str = "Password123!",
    verified: bool = True,
    is_active: bool = True,
) -> User:
    user = User(
        email=email.lower(),
        full_name=full_name,
        role=role,
        password_hash=hash_password(password),
        is_active=is_active,
        email_verified_at=utcnow() if verified else None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def login_and_get_csrf(
    client: TestClient,
    *,
    email: str,
    password: str = "Password123!",
    admin_portal: bool = False,
) -> str:
    endpoint = "/api/auth/admin/login" if admin_portal else "/api/auth/login"
    resp = client.post(endpoint, json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["csrf_token"]
