import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

import app.api.admin as admin_pkg
from app.api.deps import get_client_ip, require_csrf
from app.core.security import (
    generate_token,
    hash_password,
    hash_token,
    validate_password_strength,
)
from app.db.base import utcnow
from app.db.session import get_db
from app.models.enums import AuthTokenType, EmailTemplateType, UserRole
from app.models.user import AuthToken, User, UserSession
from app.schemas.admin import AdminUserCreate, AdminUserUpdate, PaginatedResponse
from app.schemas.auth import MessageResponse, UserOut
from app.services.audit_service import record_audit
from app.services.email_service import enqueue_email

router = APIRouter()


def _active_admin_count(db: Session) -> int:
    return (
        db.query(func.count(User.id))
        .filter(User.role == UserRole.ADMIN, User.is_active.is_(True))
        .scalar()
        or 0
    )


@router.get("/users", response_model=PaginatedResponse[UserOut])
def list_users(
    role: UserRole | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserOut]:
    """List users with optional filtering and pagination."""
    query = db.query(User)
    if role is not None:
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active.is_(is_active))
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))

    total = query.count()
    items = (
        query.order_by(User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse[UserOut](
        items=[UserOut.model_validate(u) for u in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminUserCreate,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> UserOut:
    """Create a Teacher, Student, or Admin account (with direct password or invite email)."""
    _, actor = auth
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    if payload.password:
        try:
            validate_password_strength(payload.password)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc

    now = utcnow()
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        role=payload.role,
        password_hash=hash_password(payload.password) if payload.password else None,
        is_active=payload.is_active,
        email_verified_at=now if payload.password else None,
    )
    db.add(user)
    db.flush()

    redis_client = admin_pkg.get_redis_client()
    if payload.send_invite:
        raw_invite = None
        if not payload.password:
            raw_invite = generate_token()
            db.add(
                AuthToken(
                    user_id=user.id,
                    token_type=AuthTokenType.ACCOUNT_INVITE,
                    token_hash=hash_token(raw_invite),
                    expires_at=now + timedelta(hours=72),
                )
            )
        enqueue_email(
            db,
            recipient_email=user.email,
            template_type=EmailTemplateType.WELCOME_INVITE,
            context={
                "full_name": user.full_name,
                "role": user.role.value,
                "token": raw_invite or "",
            },
            redis_client=redis_client,
        )

    record_audit(
        db,
        action="USER_CREATED",
        actor=actor,
        target_type="user",
        target_id=str(user.id),
        metadata={"email": user.email, "role": user.role.value, "invited": payload.send_invite},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID,
    payload: AdminUserUpdate,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update a user's profile, role, or activation state."""
    _, actor = auth
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if target.id == actor.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )

    if (
        target.role == UserRole.ADMIN
        and target.is_active
        and (
            (payload.is_active is False)
            or (payload.role is not None and payload.role != UserRole.ADMIN)
        )
        and _active_admin_count(db) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate or demote the last active administrator.",
        )

    changes: dict[str, object] = {}
    if payload.full_name is not None:
        target.full_name = payload.full_name.strip()
        changes["full_name"] = target.full_name
    if payload.email is not None:
        new_email = payload.email.lower().strip()
        if new_email != target.email:
            clash = db.query(User).filter(User.email == new_email, User.id != target.id).first()
            if clash is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Another account already uses this email.",
                )
            target.email = new_email
            changes["email"] = new_email
    if payload.role is not None:
        target.role = payload.role
        changes["role"] = payload.role.value
    if payload.is_active is not None:
        target.is_active = payload.is_active
        changes["is_active"] = payload.is_active
        if not payload.is_active:
            db.query(UserSession).filter(
                UserSession.user_id == target.id,
                UserSession.revoked_at.is_(None),
            ).update({"revoked_at": utcnow()})

    record_audit(
        db,
        action="USER_UPDATED",
        actor=actor,
        target_type="user",
        target_id=str(target.id),
        metadata=changes,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(target)
    return UserOut.model_validate(target)


@router.delete("/users/{user_id}", response_model=MessageResponse)
def delete_user(
    user_id: uuid.UUID,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a user account (guarding self-delete and last active admin)."""
    _, actor = auth
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if target.id == actor.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own administrator account.",
        )
    if target.role == UserRole.ADMIN and target.is_active and _active_admin_count(db) <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete the last active administrator.",
        )

    deleted_email = target.email
    deleted_role = target.role.value
    db.delete(target)
    record_audit(
        db,
        action="USER_DELETED",
        actor=actor,
        target_type="user",
        target_id=str(user_id),
        metadata={"email": deleted_email, "role": deleted_role},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return MessageResponse(message=f"Deleted user {deleted_email}.")
