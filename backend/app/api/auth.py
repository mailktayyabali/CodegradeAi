from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import (
    ensure_utc,
    get_client_ip,
    get_current_session_and_user,
    require_csrf,
)
from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import (
    generate_token,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_password,
)
from app.db.base import utcnow
from app.db.session import get_db, get_redis_client
from app.models.enums import AuthTokenType, EmailTemplateType, UserRole
from app.models.user import AuthToken, User, UserSession
from app.schemas.auth import (
    AcceptInviteRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SessionResponse,
    TokenOnlyRequest,
    UserOut,
)
from app.services.audit_service import record_audit
from app.services.email_service import enqueue_email

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _issue_session(
    db: Session,
    response: Response,
    user: User,
    request: Request,
) -> SessionResponse:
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


def _create_auth_token(
    db: Session,
    user: User,
    token_type: AuthTokenType,
    ttl_hours: int,
) -> str:
    raw = generate_token()
    token_row = AuthToken(
        user_id=user.id,
        token_type=token_type,
        token_hash=hash_token(raw),
        expires_at=utcnow() + timedelta(hours=ttl_hours),
    )
    db.add(token_row)
    db.flush()
    return raw


def _authenticate_portal(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session,
    *,
    admin_portal: bool,
) -> SessionResponse:
    settings = get_settings()
    ip_addr = get_client_ip(request)
    redis_client = get_redis_client()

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
    return _issue_session(db, response, user, request)


@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def register_student(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Register a new Student account and enqueue email verification."""
    ip_addr = get_client_ip(request)
    redis_client = get_redis_client()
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
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == email).first()
    if existing is not None:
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

    raw_token = _create_auth_token(db, user, AuthTokenType.EMAIL_VERIFY, ttl_hours=24)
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
    return _authenticate_portal(payload, request, response, db, admin_portal=False)


@router.post("/admin/login", response_model=SessionResponse)
def login_admin(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> SessionResponse:
    """Separate login endpoint exclusively for Administrator accounts."""
    return _authenticate_portal(payload, request, response, db, admin_portal=True)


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


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(
    payload: TokenOnlyRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Verify a user's email address using a one-time token."""
    token_row = (
        db.query(AuthToken)
        .filter(
            AuthToken.token_hash == hash_token(payload.token),
            AuthToken.token_type == AuthTokenType.EMAIL_VERIFY,
            AuthToken.used_at.is_(None),
        )
        .first()
    )
    now = utcnow()
    if token_row is None or ensure_utc(token_row.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification link is invalid or has expired.",
        )

    user = db.get(User, token_row.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    token_row.used_at = now
    if user.email_verified_at is None:
        user.email_verified_at = now
    record_audit(
        db,
        action="EMAIL_VERIFIED",
        actor=user,
        target_type="user",
        target_id=str(user.id),
        ip_address=get_client_ip(request),
    )
    db.commit()
    return MessageResponse(message="Email verified successfully. You may now sign in.")


@router.post("/resend-verification", response_model=MessageResponse)
def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Resend email verification link without leaking whether the email exists."""
    ip_addr = get_client_ip(request)
    redis_client = get_redis_client()
    allowed, _ = rate_limiter.check_and_increment(
        f"rl:resend_verify:{ip_addr}",
        limit=5,
        window_seconds=300,
        redis_client=redis_client,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verification requests. Please wait a few minutes.",
        )

    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if user is not None and user.is_active and user.email_verified_at is None:
        raw_token = _create_auth_token(db, user, AuthTokenType.EMAIL_VERIFY, ttl_hours=24)
        enqueue_email(
            db,
            recipient_email=user.email,
            template_type=EmailTemplateType.EMAIL_VERIFICATION,
            context={"full_name": user.full_name, "token": raw_token},
            redis_client=redis_client,
        )
        db.commit()

    return MessageResponse(
        message="If an unverified account exists for that email, a verification link has been sent."
    )


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Request a password reset email without leaking account existence."""
    ip_addr = get_client_ip(request)
    redis_client = get_redis_client()
    allowed, _ = rate_limiter.check_and_increment(
        f"rl:forgot_pw:{ip_addr}",
        limit=5,
        window_seconds=300,
        redis_client=redis_client,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many password reset requests. Please try again later.",
        )

    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if user is not None and user.is_active:
        raw_token = _create_auth_token(db, user, AuthTokenType.PASSWORD_RESET, ttl_hours=1)
        enqueue_email(
            db,
            recipient_email=user.email,
            template_type=EmailTemplateType.PASSWORD_RESET,
            context={"full_name": user.full_name, "token": raw_token},
            redis_client=redis_client,
        )
        record_audit(
            db,
            action="PASSWORD_RESET_REQUESTED",
            actor=user,
            target_type="user",
            target_id=str(user.id),
            ip_address=ip_addr,
        )
        db.commit()

    return MessageResponse(
        message="If an account matches that email, a password reset link has been sent."
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Consume a password reset token, update password, and revoke active sessions."""
    try:
        validate_password_strength(payload.new_password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    token_row = (
        db.query(AuthToken)
        .filter(
            AuthToken.token_hash == hash_token(payload.token),
            AuthToken.token_type == AuthTokenType.PASSWORD_RESET,
            AuthToken.used_at.is_(None),
        )
        .first()
    )
    now = utcnow()
    if token_row is None or ensure_utc(token_row.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset link is invalid or has expired.",
        )

    user = db.get(User, token_row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account unavailable.")

    user.password_hash = hash_password(payload.new_password)
    user.failed_login_count = 0
    user.locked_until = None
    if user.email_verified_at is None:
        user.email_verified_at = now
    token_row.used_at = now

    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.revoked_at.is_(None),
    ).update({"revoked_at": now})

    record_audit(
        db,
        action="PASSWORD_RESET_COMPLETED",
        actor=user,
        target_type="user",
        target_id=str(user.id),
        ip_address=get_client_ip(request),
    )
    db.commit()
    return MessageResponse(message="Password updated successfully. Please sign in.")


@router.post("/accept-invite", response_model=MessageResponse)
def accept_invite(
    payload: AcceptInviteRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Activate an invited account and set its initial password."""
    try:
        validate_password_strength(payload.password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    token_row = (
        db.query(AuthToken)
        .filter(
            AuthToken.token_hash == hash_token(payload.token),
            AuthToken.token_type == AuthTokenType.ACCOUNT_INVITE,
            AuthToken.used_at.is_(None),
        )
        .first()
    )
    now = utcnow()
    if token_row is None or ensure_utc(token_row.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation link is invalid or has expired.",
        )

    user = db.get(User, token_row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account unavailable.")

    if payload.full_name:
        user.full_name = payload.full_name.strip()
    user.password_hash = hash_password(payload.password)
    user.email_verified_at = now
    token_row.used_at = now

    record_audit(
        db,
        action="INVITE_ACCEPTED",
        actor=user,
        target_type="user",
        target_id=str(user.id),
        ip_address=get_client_ip(request),
    )
    db.commit()
    return MessageResponse(message="Invitation accepted. You may now sign in.")
