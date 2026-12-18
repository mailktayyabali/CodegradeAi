import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import GUID, Base, utcnow

DEFAULT_ENABLED_LANGUAGES = ["python", "cpp", "java", "javascript"]


class PlatformSettings(Base):
    __tablename__ = "platform_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    enabled_languages: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=lambda: list(DEFAULT_ENABLED_LANGUAGES)
    )
    max_time_limit_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=5000)
    max_memory_limit_mb: Mapped[int] = mapped_column(Integer, nullable=False, default=512)
    max_runs_per_minute: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    ai_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    smtp_host: Mapped[str] = mapped_column(String(255), nullable=False, default="mailpit")
    smtp_port: Mapped[int] = mapped_column(Integer, nullable=False, default=1025)
    smtp_from_email: Mapped[str] = mapped_column(String(255), nullable=False, default="noreply@codegrade.local")
    smtp_from_name: Mapped[str] = mapped_column(String(150), nullable=False, default="CodeGrade AI")
    smtp_use_tls: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
