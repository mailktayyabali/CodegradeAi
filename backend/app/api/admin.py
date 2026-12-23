import csv
import io
import uuid
from datetime import timedelta

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_csrf, require_roles
from app.api.health import collect_health_report
from app.core.security import (
    generate_token,
    hash_password,
    hash_token,
    validate_password_strength,
)
from app.db.base import utcnow
from app.db.session import get_db, get_redis_client
from app.models.audit import AuditLog
from app.models.email_log import EmailLog
from app.models.enums import (
    AuthTokenType,
    EmailStatus,
    EmailTemplateType,
    SubmissionStatus,
    UserRole,
    Verdict,
)
from app.models.submission import Submission
from app.models.user import AuthToken, User, UserSession
from app.schemas.admin import (
    AdminUserCreate,
    AdminUserUpdate,
    AuditLogOut,
    CsvImportResponse,
    CsvImportRowResult,
    EmailLogOut,
    PaginatedResponse,
    PlatformSettingsOut,
    PlatformSettingsUpdate,
    SystemStatusResponse,
)
from app.schemas.auth import MessageResponse, UserOut
from app.services.audit_service import record_audit
from app.services.email_service import EMAIL_QUEUE_KEY, enqueue_email
from app.services.settings_service import get_or_create_platform_settings

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)

ALLOWED_LANGUAGE_KEYS = {"python", "c", "cpp", "java", "javascript"}
_email_adapter = TypeAdapter(EmailStr)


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
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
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

    redis_client = get_redis_client()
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
        and ((payload.is_active is False) or (payload.role is not None and payload.role != UserRole.ADMIN))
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


@router.post("/users/import-csv", response_model=CsvImportResponse)
async def import_students_csv(
    request: Request,
    file: UploadFile = File(...),
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> CsvImportResponse:
    """Bulk import Student accounts from a CSV file (columns: email, full_name[, password])."""
    _, actor = auth
    raw_bytes = await file.read()
    if len(raw_bytes) > 2 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="CSV file exceeds 2 MB limit.",
        )

    try:
        text_content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded.",
        ) from exc

    reader = csv.DictReader(io.StringIO(text_content))
    if not reader.fieldnames:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file is empty or missing a header row.",
        )

    normalized_headers = {h.strip().lower(): h for h in reader.fieldnames if h}
    if "email" not in normalized_headers or "full_name" not in normalized_headers:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV header must include 'email' and 'full_name' columns.",
        )

    email_col = normalized_headers["email"]
    name_col = normalized_headers["full_name"]
    pw_col = normalized_headers.get("password")

    existing_emails = {row[0] for row in db.query(User.email).all()}
    redis_client = get_redis_client()
    now = utcnow()

    rows_out: list[CsvImportRowResult] = []
    created_count = 0
    skipped_count = 0
    error_count = 0

    for idx, raw_row in enumerate(reader, start=2):
        raw_email = (raw_row.get(email_col) or "").strip().lower()
        raw_name = (raw_row.get(name_col) or "").strip()
        raw_pw = (raw_row.get(pw_col) or "").strip() if pw_col else ""

        if not raw_email or not raw_name:
            error_count += 1
            rows_out.append(
                CsvImportRowResult(
                    row_number=idx,
                    email=raw_email or "(missing)",
                    status="ERROR",
                    detail="Both email and full_name are required.",
                )
            )
            continue

        try:
            validated_email = str(_email_adapter.validate_python(raw_email)).lower()
        except ValidationError:
            error_count += 1
            rows_out.append(
                CsvImportRowResult(
                    row_number=idx,
                    email=raw_email,
                    status="ERROR",
                    detail="Invalid email format.",
                )
            )
            continue

        if validated_email in existing_emails:
            skipped_count += 1
            rows_out.append(
                CsvImportRowResult(
                    row_number=idx,
                    email=validated_email,
                    status="SKIPPED",
                    detail="Account already exists.",
                )
            )
            continue

        if raw_pw:
            try:
                validate_password_strength(raw_pw)
            except ValueError as exc:
                error_count += 1
                rows_out.append(
                    CsvImportRowResult(
                        row_number=idx,
                        email=validated_email,
                        status="ERROR",
                        detail=str(exc),
                    )
                )
                continue

        student = User(
            email=validated_email,
            full_name=raw_name[:150],
            role=UserRole.STUDENT,
            password_hash=hash_password(raw_pw) if raw_pw else None,
            is_active=True,
            email_verified_at=now if raw_pw else None,
        )
        db.add(student)
        db.flush()
        existing_emails.add(validated_email)

        invite_token = ""
        if not raw_pw:
            invite_token = generate_token()
            db.add(
                AuthToken(
                    user_id=student.id,
                    token_type=AuthTokenType.ACCOUNT_INVITE,
                    token_hash=hash_token(invite_token),
                    expires_at=now + timedelta(hours=72),
                )
            )

        enqueue_email(
            db,
            recipient_email=student.email,
            template_type=EmailTemplateType.WELCOME_INVITE,
            context={
                "full_name": student.full_name,
                "role": student.role.value,
                "token": invite_token,
            },
            redis_client=redis_client,
        )
        created_count += 1
        rows_out.append(
            CsvImportRowResult(
                row_number=idx,
                email=validated_email,
                status="CREATED",
                detail="Invited via email." if not raw_pw else "Created with initial password.",
            )
        )

    record_audit(
        db,
        action="USERS_CSV_IMPORTED",
        actor=actor,
        target_type="user_batch",
        metadata={
            "created": created_count,
            "skipped": skipped_count,
            "errors": error_count,
        },
        ip_address=get_client_ip(request),
    )
    db.commit()
    return CsvImportResponse(
        created_count=created_count,
        skipped_count=skipped_count,
        error_count=error_count,
        rows=rows_out,
    )


@router.get("/settings", response_model=PlatformSettingsOut)
def get_platform_settings(db: Session = Depends(get_db)) -> PlatformSettingsOut:
    """Return global platform settings."""
    cfg = get_or_create_platform_settings(db)
    return PlatformSettingsOut.model_validate(cfg)


@router.patch("/settings", response_model=PlatformSettingsOut)
def update_platform_settings(
    payload: PlatformSettingsUpdate,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> PlatformSettingsOut:
    """Update enabled languages, execution caps, AI kill-switch, and SMTP settings."""
    _, actor = auth
    cfg = get_or_create_platform_settings(db)
    updates = payload.model_dump(exclude_unset=True)

    if "enabled_languages" in updates:
        langs = [lang.strip().lower() for lang in updates["enabled_languages"] if lang.strip()]
        invalid = set(langs) - ALLOWED_LANGUAGE_KEYS
        if invalid:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unsupported languages: {', '.join(sorted(invalid))}",
            )
        if not langs:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="At least one programming language must be enabled.",
            )
        updates["enabled_languages"] = list(dict.fromkeys(langs))

    for field, value in updates.items():
        setattr(cfg, field, str(value) if field == "smtp_from_email" else value)

    cfg.updated_by_id = actor.id
    cfg.updated_at = utcnow()

    record_audit(
        db,
        action="PLATFORM_SETTINGS_UPDATED",
        actor=actor,
        target_type="platform_settings",
        target_id="1",
        metadata=updates,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(cfg)
    return PlatformSettingsOut.model_validate(cfg)


@router.get("/system/status", response_model=SystemStatusResponse)
def get_system_status(db: Session = Depends(get_db)) -> SystemStatusResponse:
    """Monitor DB/Redis/Runner health, active workers, user totals, and queues."""
    _, health_report = collect_health_report(db)

    active_workers: list[str] = []
    redis_client = get_redis_client()
    if redis_client is not None:
        try:
            keys = redis_client.keys("worker:heartbeat:*")
            active_workers = sorted(k.replace("worker:heartbeat:", "") for k in keys)
        except Exception:
            active_workers = []

    users_by_role = {role.value: 0 for role in UserRole}
    for role_val, count in db.query(User.role, func.count(User.id)).group_by(User.role).all():
        users_by_role[role_val.value] = int(count)

    email_counts = {s.value: 0 for s in EmailStatus}
    for st_val, count in (
        db.query(EmailLog.status, func.count(EmailLog.id)).group_by(EmailLog.status).all()
    ):
        email_counts[st_val.value] = int(count)

    queued_jobs = (
        db.query(func.count(Submission.id))
        .filter(Submission.status == SubmissionStatus.QUEUED)
        .scalar()
        or 0
    )
    running_jobs = (
        db.query(func.count(Submission.id))
        .filter(Submission.status == SubmissionStatus.RUNNING)
        .scalar()
        or 0
    )
    failed_jobs = (
        db.query(func.count(Submission.id))
        .filter(Submission.verdict == Verdict.IE)
        .scalar()
        or 0
    )

    return SystemStatusResponse(
        health=health_report,
        active_workers=active_workers,
        users_by_role=users_by_role,
        email_counts=email_counts,
        judging_queue={
            "queued": int(queued_jobs),
            "running": int(running_jobs),
            "failed": int(failed_jobs),
        },
    )


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogOut])
def list_audit_logs(
    action: str | None = None,
    actor_email: str | None = None,
    target_type: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogOut]:
    """View paginated platform audit logs."""
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action.strip()}%"))
    if actor_email:
        query = query.filter(AuditLog.actor_email.ilike(f"%{actor_email.strip()}%"))
    if target_type:
        query = query.filter(AuditLog.target_type == target_type.strip())

    total = query.count()
    items = (
        query.order_by(AuditLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse[AuditLogOut](
        items=[AuditLogOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/email-logs", response_model=PaginatedResponse[EmailLogOut])
def list_email_logs(
    email_status: EmailStatus | None = Query(default=None, alias="status"),
    template_type: EmailTemplateType | None = None,
    recipient_email: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[EmailLogOut]:
    """View background email delivery logs."""
    query = db.query(EmailLog)
    if email_status is not None:
        query = query.filter(EmailLog.status == email_status)
    if template_type is not None:
        query = query.filter(EmailLog.template_type == template_type)
    if recipient_email:
        query = query.filter(EmailLog.recipient_email.ilike(f"%{recipient_email.strip()}%"))

    total = query.count()
    items = (
        query.order_by(EmailLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse[EmailLogOut](
        items=[EmailLogOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/email-logs/{email_id}/retry", response_model=MessageResponse)
def retry_email(
    email_id: uuid.UUID,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Re-queue a failed email log entry for immediate worker retry."""
    _, actor = auth
    row = db.get(EmailLog, email_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email log not found.")
    if row.status == EmailStatus.SENT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email has already been delivered.",
        )

    row.status = EmailStatus.QUEUED
    row.next_retry_at = None
    row.last_error = None
    if row.attempt_count >= row.max_attempts:
        row.max_attempts = row.attempt_count + 1

    redis_client = get_redis_client()
    if redis_client is not None:
        try:
            redis_client.lpush(EMAIL_QUEUE_KEY, str(row.id))
        except Exception:
            pass

    record_audit(
        db,
        action="EMAIL_RETRY_QUEUED",
        actor=actor,
        target_type="email_log",
        target_id=str(row.id),
        ip_address=get_client_ip(request),
    )
    db.commit()
    return MessageResponse(message="Email queued for retry.")
