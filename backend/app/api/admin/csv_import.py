import csv
import io
from datetime import timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import EmailStr, TypeAdapter, ValidationError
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
from app.schemas.admin import CsvImportResponse, CsvImportRowResult
from app.services.audit_service import record_audit
from app.services.email_service import enqueue_email

MAX_CSV_BYTES = 2 * 1024 * 1024
_email_adapter = TypeAdapter(EmailStr)

router = APIRouter()


@router.post("/users/import-csv", response_model=CsvImportResponse)
async def import_students_csv(
    request: Request,
    file: UploadFile = File(...),
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> CsvImportResponse:
    """Bulk import Student accounts from CSV (columns: email, full_name[, password])."""
    _, actor = auth
    raw_bytes = await file.read(MAX_CSV_BYTES + 1)
    if len(raw_bytes) > MAX_CSV_BYTES:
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
    redis_client = admin_pkg.get_redis_client()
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
        metadata={"created": created_count, "skipped": skipped_count, "errors": error_count},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return CsvImportResponse(
        created_count=created_count,
        skipped_count=skipped_count,
        error_count=error_count,
        rows=rows_out,
    )
