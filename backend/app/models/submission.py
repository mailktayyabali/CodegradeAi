import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, utcnow
from app.models.enums import ComparisonMode, SubmissionStatus, Verdict


class Submission(Base):
    """Code submission record and judging queue state."""

    __tablename__ = "submissions"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Linked via FK migrations in Phases 3 and 4 once problems/tests tables exist.
    test_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True, index=True)
    problem_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True, index=True)

    language: Mapped[str] = mapped_column(String(32), nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[SubmissionStatus] = mapped_column(
        Enum(SubmissionStatus, name="submission_status", native_enum=False),
        nullable=False,
        default=SubmissionStatus.QUEUED,
        index=True,
    )
    verdict: Mapped[Verdict | None] = mapped_column(
        Enum(Verdict, name="verdict", native_enum=False),
        nullable=True,
        index=True,
    )
    passed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    peak_time_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    peak_memory_kb: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    compile_output: Mapped[str] = mapped_column(Text, nullable=False, default="")

    comparison_mode: Mapped[ComparisonMode] = mapped_column(
        Enum(ComparisonMode, name="comparison_mode", native_enum=False),
        nullable=False,
        default=ComparisonMode.IGNORE_TRAILING_WHITESPACE,
    )
    float_tolerance: Mapped[float] = mapped_column(Float, nullable=False, default=1e-6)
    stop_on_first_fail: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    time_limit_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=2000)
    memory_limit_mb: Mapped[int] = mapped_column(Integer, nullable=False, default=256)

    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    flagged_for_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    flag_reason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    judged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    case_results: Mapped[list["SubmissionCaseResult"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
        order_by="SubmissionCaseResult.ordinal",
    )
    ai_evaluation: Mapped["AIEvaluation | None"] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="submission",
        cascade="all, delete-orphan",
        uselist=False,
    )


class SubmissionCaseResult(Base):
    """Per-test-case execution outcome (hidden outputs never serialized to students)."""

    __tablename__ = "submission_case_results"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    test_case_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True, index=True)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verdict: Mapped[Verdict] = mapped_column(
        Enum(Verdict, name="verdict", native_enum=False),
        nullable=False,
    )
    time_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    memory_kb: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    actual_output: Mapped[str] = mapped_column(Text, nullable=False, default="")
    stderr: Mapped[str] = mapped_column(Text, nullable=False, default="")

    submission: Mapped[Submission] = relationship(back_populates="case_results")
