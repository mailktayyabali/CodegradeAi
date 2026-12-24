from datetime import timedelta

from fastapi import HTTPException, Request, Response, status
from sqlalchemy.orm import Session

import app.api.auth as auth_pkg
from app.api.deps import ensure_utc, get_client_ip
from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import generate_token, hash_token, verify_password
from app.db.base import utcnow
from app.models.enums import AuthTokenType, UserRole
from app.models.user import AuthToken, User, UserSession
from app.schemas.auth import LoginRequest, SessionResponse, UserOut
from app.services.audit_service import record_audit


def issue_session(
    db: Session,
    response: Response,
    user: User,
    request: Request,
) -> SessionResponse:
    """Create a persistent server-side session and set HTTP-only cg_session cookie."""
    settings = get_settings()
    raw_session = generate_token()
    csrf_token = generate_token()
    expires_at = utcnow() + timedelta(hours=settings.session_ttl_hours)

    session = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_session),
        csrf_token=csrf_token,
        ip_address=get_client_ip(request),
        user_agent=(request.headers.get("user-agent") or "")[:512],
        expires_at=expires_at,
    )
    db.add(session)
    db.commit()
    db.refresh(user)

    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )
    return SessionResponse(user=UserOut.model_validate(user), csrf_token=csrf_token)


def create_auth_token(
    db: Session,
    user: User,
    token_type: AuthTokenType,
    ttl_hours: int,
) -> str:
    """Create a single-use SHA-256 hashed auth token and return the raw token string."""
    raw = generate_token()
    db.add(
        AuthToken(
            user_id=user.id,
            token_type=token_type,
            token_hash=hash_token(raw),
            expires_at=utcnow() + timedelta(hours=ttl_hours),
        )
    )
    db.flush()
    return raw


def authenticate_portal(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session,
    *,
    admin_portal: bool,
) -> SessionResponse:
    """Authenticate a user for either the Admin or standard portal with lockout protections."""
    settings = get_settings()
    ip_addr = get_client_ip(request)
    redis_client = auth_pkg.get_redis_client()

    allowed, _ = rate_limiter.check_and_increment(
        f"rl:login:{ip_addr}",
        limit=25,
        window_seconds=60,
        redis_client=redis_client,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts from this IP. Please try again shortly.",
        )

    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    now = utcnow()
    if user.locked_until is not None and ensure_utc(user.locked_until) > now:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account temporarily locked due to repeated failed logins.",
        )

    if not user.password_hash or not verify_password(payload.password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.max_login_attempts:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            record_audit(
                db,
                action="AUTH_LOCKOUT",
                actor=user,
                target_type="user",
                target_id=str(user.id),
                metadata={"failed_attempts": user.failed_login_count},
                ip_address=ip_addr,
            )
        else:
            record_audit(
                db,
                action="AUTH_LOGIN_FAILED",
                actor=user,
                target_type="user",
                target_id=str(user.id),
                metadata={"portal": "admin" if admin_portal else "standard"},
                ip_address=ip_addr,
            )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated by an administrator.",
        )

    if admin_portal and user.role != UserRole.ADMIN:
        record_audit(
            db,
            action="ADMIN_LOGIN_DENIED",
            actor=user,
            target_type="user",
            target_id=str(user.id),
            ip_address=ip_addr,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator credentials are required on this portal.",
        )

    if not admin_portal and user.role == UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrators must sign in through the dedicated Admin login page.",
        )

    if user.email_verified_at is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "EMAIL_NOT_VERIFIED",
                "message": "Please verify your email address before signing in.",
            },
        )

    user.failed_login_count = 0
    user.locked_until = None
    record_audit(
        db,
        action="ADMIN_LOGIN_SUCCESS" if admin_portal else "AUTH_LOGIN_SUCCESS",
        actor=user,
        target_type="user",
        target_id=str(user.id),
        ip_address=ip_addr,
    )
    return issue_session(db, response, user, request)
