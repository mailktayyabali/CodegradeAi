import secrets
from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_token
from app.db.base import utcnow
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User, UserSession


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g., from SQLite) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def get_client_ip(request: Request) -> str:
    """Extract client IP address respecting X-Forwarded-For when present."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_current_session_and_user(
    request: Request,
    db: Session = Depends(get_db),
) -> tuple[UserSession, User]:
    """Resolve authenticated UserSession and User from HTTP-only session cookie."""
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token_digest = hash_token(raw_token)
    session = (
        db.query(UserSession)
        .filter(
            UserSession.token_hash == token_digest,
            UserSession.revoked_at.is_(None),
        )
        .first()
    )
    if session is None or ensure_utc(session.expires_at) <= utcnow():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid.",
        )

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive or unavailable.",
        )

    return session, user


def get_current_user(
    auth: tuple[UserSession, User] = Depends(get_current_session_and_user),
) -> User:
    """Return authenticated User."""
    return auth[1]


def require_csrf(
    request: Request,
    auth: tuple[UserSession, User] = Depends(get_current_session_and_user),
) -> tuple[UserSession, User]:
    """Validate X-CSRF-Token header on authenticated state-changing requests."""
    session, _ = auth
    header_token = request.headers.get("x-csrf-token")
    if not header_token or not secrets.compare_digest(header_token, session.csrf_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF token.",
        )
    return auth


def require_roles(*allowed_roles: UserRole) -> Callable[..., User]:
    """FastAPI dependency enforcing server-side role membership."""

    def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this resource.",
            )
        return user

    return _dependency
