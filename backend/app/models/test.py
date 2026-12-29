import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, utcnow
from app.models.enums import AggregationMode, IntegrityEventType, ScoringMode


class Test(Base):
    """Timed coding assessment referencing published problems from the bank."""

    __test__ = False
    __tablename__ = "tests"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    creator_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")

    opens_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    allowed_languages: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    max_submissions_per_problem: Mapped[int] = mapped_column(Integer, nullable=False, default=20)

    scoring_mode: Mapped[ScoringMode] = mapped_column(
        Enum(ScoringMode, name="scoring_mode", native_enum=False),
        nullable=False,
        default=ScoringMode.PARTIAL,
    )
    aggregation_mode: Mapped[AggregationMode] = mapped_column(
        Enum(AggregationMode, name="aggregation_mode", native_enum=False),
        nullable=False,
        default=AggregationMode.BEST,
    )
    wrong_attempt_penalty: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    access_code: Mapped[str] = mapped_column(String(24), nullable=False, unique=True, index=True)
    access_password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)

    results_released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    show_leaderboard: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    show_ai_feedback: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    problems: Mapped[list["TestProblem"]] = relationship(
        back_populates="test",
        cascade="all, delete-orphan",
        order_by="TestProblem.display_order",
    )
    enrollments: Mapped[list["TestEnrollment"]] = relationship(
        back_populates="test",
        cascade="all, delete-orphan",
    )


class TestProblem(Base):
    """Association between a timed test and a published problem."""

    __test__ = False
    __tablename__ = "test_problems"
    __table_args__ = (UniqueConstraint("test_id", "problem_id", name="uq_test_problem"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    test_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    problem_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    marks_override: Mapped[float | None] = mapped_column(Float, nullable=True)

    test: Mapped[Test] = relationship(back_populates="problems")


class TestEnrollment(Base):
    """Student assignment/join state and server-authoritative exam deadline."""

    __test__ = False
    __tablename__ = "test_enrollments"
    __table_args__ = (UniqueConstraint("test_id", "student_id", name="uq_test_enrollment"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    test_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    auto_submitted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    test: Mapped[Test] = relationship(back_populates="enrollments")


class CodeDraft(Base):
    """Autosaved student source code per (student, test, problem, language)."""

    __tablename__ = "code_drafts"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "test_id",
            "problem_id",
            "language",
            name="uq_code_draft_key",
        ),
    )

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
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class IntegrityEvent(Base):
    """Disclosed client-side exam integrity telemetry recorded for teacher review."""

    __tablename__ = "integrity_events"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    test_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    problem_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("problems.id", ondelete="SET NULL"), nullable=True, index=True
    )
    event_type: Mapped[IntegrityEventType] = mapped_column(
        Enum(IntegrityEventType, name="integrity_event_type", native_enum=False),
        nullable=False,
        index=True,
    )
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
