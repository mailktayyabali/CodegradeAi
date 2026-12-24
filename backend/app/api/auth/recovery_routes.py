from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

import app.api.auth as auth_pkg
from app.api.auth.helpers import create_auth_token
from app.api.deps import ensure_utc, get_client_ip
from app.core.rate_limit import rate_limiter
from app.core.security import hash_password, hash_token, validate_password_strength
from app.db.base import utcnow
from app.db.session import get_db
from app.models.enums import AuthTokenType, EmailTemplateType
from app.models.user import AuthToken, User, UserSession
from app.schemas.auth import (
    AcceptInviteRequest,
    ForgotPasswordRequest,
    MessageResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    TokenOnlyRequest,
)
from app.services.audit_service import record_audit
from app.services.email_service import enqueue_email

router = APIRouter()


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
    redis_client = auth_pkg.get_redis_client()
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
        raw_token = create_auth_token(db, user, AuthTokenType.EMAIL_VERIFY, ttl_hours=24)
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
    redis_client = auth_pkg.get_redis_client()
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
        raw_token = create_auth_token(db, user, AuthTokenType.PASSWORD_RESET, ttl_hours=1)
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
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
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
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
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
