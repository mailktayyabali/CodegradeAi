import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, utcnow
from app.models.enums import AIAssessment, AIJudgeStatus
from app.models.submission import Submission


class AIEvaluation(Base):
    """Audit and structured judgment produced by the AI Second Judge."""

    __tablename__ = "ai_evaluations"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("submissions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    status: Mapped[AIJudgeStatus] = mapped_column(
        Enum(AIJudgeStatus, name="ai_judge_status", native_enum=False),
        nullable=False,
        default=AIJudgeStatus.PENDING,
        index=True,
    )
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False, default="ai_judge_v1")

    assessment: Mapped[AIAssessment | None] = mapped_column(
        Enum(AIAssessment, name="ai_assessment", native_enum=False),
        nullable=True,
    )
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    reasoning: Mapped[str] = mapped_column(Text, nullable=False, default="")
    detected_issues: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    time_complexity: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    space_complexity: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    quality_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    raw_response: Mapped[str] = mapped_column(Text, nullable=False, default="")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    submission: Mapped[Submission] = relationship(back_populates="ai_evaluation")


class AIHintLog(Base):
    """Audit log for optional rate-limited student conceptual AI hints."""

    __tablename__ = "ai_hint_logs"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    test_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    problem_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False, default="student_hint_v1")
    hint_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
