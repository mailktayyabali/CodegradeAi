from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

import app.api.auth as auth_pkg
from app.api.auth.helpers import authenticate_portal, create_auth_token
from app.api.deps import get_client_ip, get_current_session_and_user, require_csrf
from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import hash_password, validate_password_strength
from app.db.base import utcnow
from app.db.session import get_db
from app.models.enums import AuthTokenType, EmailTemplateType, UserRole
from app.models.user import User, UserSession
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    SessionResponse,
    UserOut,
)
from app.services.audit_service import record_audit
from app.services.email_service import enqueue_email

router = APIRouter()


@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def register_student(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Register a new Student account and enqueue email verification."""
    ip_addr = get_client_ip(request)
    redis_client = auth_pkg.get_redis_client()
    allowed, _ = rate_limiter.check_and_increment(
        f"rl:register:{ip_addr}",
        limit=10,
        window_seconds=300,
        redis_client=redis_client,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration requests. Please try again later.",
        )

    try:
        validate_password_strength(payload.password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole.STUDENT,
        is_active=True,
        email_verified_at=None,
    )
    db.add(user)
    db.flush()

    raw_token = create_auth_token(db, user, AuthTokenType.EMAIL_VERIFY, ttl_hours=24)
    enqueue_email(
        db,
        recipient_email=user.email,
        template_type=EmailTemplateType.EMAIL_VERIFICATION,
        context={"full_name": user.full_name, "token": raw_token},
        redis_client=redis_client,
    )
    record_audit(
        db,
        action="STUDENT_REGISTERED",
        actor=user,
        target_type="user",
        target_id=str(user.id),
        ip_address=ip_addr,
    )
    db.commit()
    return MessageResponse(message="Account created. Please check your email to verify your address.")


@router.post("/login", response_model=SessionResponse)
def login_standard(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> SessionResponse:
    """Authenticate Teacher or Student accounts."""
    return authenticate_portal(payload, request, response, db, admin_portal=False)


@router.post("/admin/login", response_model=SessionResponse)
def login_admin(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> SessionResponse:
    """Separate login endpoint exclusively for Administrator accounts."""
    return authenticate_portal(payload, request, response, db, admin_portal=True)


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Revoke the active session and clear cookie."""
    session, user = auth
    settings = get_settings()
    session.revoked_at = utcnow()
    record_audit(
        db,
        action="AUTH_LOGOUT",
        actor=user,
        target_type="session",
        target_id=str(session.id),
        ip_address=get_client_ip(request),
    )
    db.commit()
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    return MessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=SessionResponse)
def get_me(
    auth: tuple[UserSession, User] = Depends(get_current_session_and_user),
) -> SessionResponse:
    """Return current authenticated user profile and CSRF token."""
    session, user = auth
    return SessionResponse(user=UserOut.model_validate(user), csrf_token=session.csrf_token)
