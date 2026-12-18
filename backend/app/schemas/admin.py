import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import EmailStatus, EmailTemplateType, UserRole


class PaginatedResponse[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class AdminUserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    role: UserRole
    password: str | None = Field(default=None, min_length=8, max_length=128)
    send_invite: bool = True
    is_active: bool = True


class AdminUserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    role: UserRole | None = None
    is_active: bool | None = None


class CsvImportRowResult(BaseModel):
    row_number: int
    email: str
    status: str
    detail: str


class CsvImportResponse(BaseModel):
    created_count: int
    skipped_count: int
    error_count: int
    rows: list[CsvImportRowResult]


class PlatformSettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    enabled_languages: list[str]
    max_time_limit_ms: int
    max_memory_limit_mb: int
    max_runs_per_minute: int
    ai_enabled: bool
    smtp_host: str
    smtp_port: int
    smtp_from_email: str
    smtp_from_name: str
    smtp_use_tls: bool
    updated_at: datetime


class PlatformSettingsUpdate(BaseModel):
    enabled_languages: list[str] | None = None
    max_time_limit_ms: int | None = Field(default=None, ge=500, le=30000)
    max_memory_limit_mb: int | None = Field(default=None, ge=64, le=4096)
    max_runs_per_minute: int | None = Field(default=None, ge=1, le=200)
    ai_enabled: bool | None = None
    smtp_host: str | None = Field(default=None, min_length=1, max_length=255)
    smtp_port: int | None = Field(default=None, ge=1, le=65535)
    smtp_from_email: EmailStr | None = None
    smtp_from_name: str | None = Field(default=None, min_length=1, max_length=150)
    smtp_use_tls: bool | None = None


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_id: uuid.UUID | None = None
    actor_email: str | None = None
    actor_role: str | None = None
    action: str
    target_type: str | None = None
    target_id: str | None = None
    metadata_json: dict[str, Any] | None = None
    ip_address: str | None = None
    created_at: datetime


class EmailLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recipient_email: str
    template_type: EmailTemplateType
    subject: str
    status: EmailStatus
    attempt_count: int
    max_attempts: int
    last_error: str | None = None
    created_at: datetime
    sent_at: datetime | None = None


class SystemStatusResponse(BaseModel):
    health: dict[str, Any]
    active_workers: list[str]
    users_by_role: dict[str, int]
    email_counts: dict[str, int]
    judging_queue: dict[str, int]
