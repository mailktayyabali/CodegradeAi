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
from app.models.enums import ComparisonMode, ProblemDifficulty, ProblemStatus, Verdict


class Problem(Base):
    """Reusable coding problem stored in the central question bank."""

    __tablename__ = "problems"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), unique=True, nullable=False, index=True)
    statement_md: Mapped[str] = mapped_column(Text, nullable=False)
    input_format_md: Mapped[str] = mapped_column(Text, nullable=False, default="")
    output_format_md: Mapped[str] = mapped_column(Text, nullable=False, default="")
    constraints_md: Mapped[str] = mapped_column(Text, nullable=False, default="")
    difficulty: Mapped[ProblemDifficulty] = mapped_column(
        Enum(ProblemDifficulty, name="problem_difficulty", native_enum=False),
        nullable=False,
        default=ProblemDifficulty.MEDIUM,
        index=True,
    )
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    time_limit_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=2000)
    memory_limit_mb: Mapped[int] = mapped_column(Integer, nullable=False, default=256)
    total_marks: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    comparison_mode: Mapped[ComparisonMode] = mapped_column(
        Enum(ComparisonMode, name="comparison_mode", native_enum=False),
        nullable=False,
        default=ComparisonMode.IGNORE_TRAILING_WHITESPACE,
    )
    float_tolerance: Mapped[float] = mapped_column(Float, nullable=False, default=1e-6)
    count_public_in_score: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    stop_on_first_fail: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    ai_weight_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    judge_marking_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[ProblemStatus] = mapped_column(
        Enum(ProblemStatus, name="problem_status", native_enum=False),
        nullable=False,
        default=ProblemStatus.DRAFT,
        index=True,
    )
    reference_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    starter_codes: Mapped[list["ProblemStarterCode"]] = relationship(
        back_populates="problem",
        cascade="all, delete-orphan",
        order_by="ProblemStarterCode.language",
    )
    test_cases: Mapped[list["TestCase"]] = relationship(
        back_populates="problem",
        cascade="all, delete-orphan",
        order_by="TestCase.ordinal",
    )
    reference_solution: Mapped["ReferenceSolution | None"] = relationship(
        back_populates="problem",
        cascade="all, delete-orphan",
        uselist=False,
    )


class ProblemStarterCode(Base):
    """Per-language starter template shown in the student solve editor."""

    __tablename__ = "problem_starter_codes"
    __table_args__ = (
        UniqueConstraint("problem_id", "language", name="uq_starter_problem_language"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    problem_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False, default="")

    problem: Mapped[Problem] = relationship(back_populates="starter_codes")


class TestCase(Base):
    """Public or hidden test case (hidden rows MUST NEVER reach student serializers)."""

    __test__ = False
    __tablename__ = "test_cases"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    problem_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    input_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    expected_output_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    problem: Mapped[Problem] = relationship(back_populates="test_cases")


class ReferenceSolution(Base):
    """Teacher's authoritative solution required to pass 100% of test cases before publish."""

    __tablename__ = "reference_solutions"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    problem_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("problems.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    last_verified_verdict: Mapped[Verdict | None] = mapped_column(
        Enum(Verdict, name="verdict", native_enum=False), nullable=True
    )
    verification_report_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    problem: Mapped[Problem] = relationship(back_populates="reference_solution")
