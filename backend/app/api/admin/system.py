import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

import app.api.admin as admin_pkg
from app.api.deps import get_client_ip, require_csrf
from app.api.health import collect_health_report
from app.db.base import utcnow
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.email_log import EmailLog
from app.models.enums import EmailStatus, EmailTemplateType, SubmissionStatus, UserRole, Verdict
from app.models.submission import Submission
from app.models.user import User, UserSession
from app.schemas.admin import (
    AuditLogOut,
    EmailLogOut,
    PaginatedResponse,
    PlatformSettingsOut,
    PlatformSettingsUpdate,
    SystemStatusResponse,
)
from app.schemas.auth import MessageResponse
from app.services.audit_service import record_audit
from app.services.email_service import EMAIL_QUEUE_KEY
from app.services.settings_service import get_or_create_platform_settings

router = APIRouter()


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
        invalid = set(langs) - admin_pkg.ALLOWED_LANGUAGE_KEYS
        if invalid:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Unsupported languages: {', '.join(sorted(invalid))}",
            )
        if not langs:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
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
    redis_client = admin_pkg.get_redis_client()
    if redis_client is not None:
        try:
            keys = list(redis_client.scan_iter(match="worker:heartbeat:*", count=100))
            active_workers = sorted(str(k).replace("worker:heartbeat:", "") for k in keys)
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

    redis_client = admin_pkg.get_redis_client()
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
