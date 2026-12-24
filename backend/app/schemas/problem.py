import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import ComparisonMode, ProblemDifficulty, ProblemStatus, Verdict


def _clean_tags(tags: list[str]) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in tags:
        tag = raw.strip().lower()[:40]
        if tag and tag not in seen:
            seen.add(tag)
            cleaned.append(tag)
    return cleaned[:15]


class StarterCodeUpsert(BaseModel):
    language: str = Field(min_length=1, max_length=32)
    code: str = Field(default="", max_length=65536)


class StarterCodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    language: str
    code: str


class TestCaseCreate(BaseModel):
    is_public: bool = False
    weight: float = Field(default=1.0, gt=0.0, le=1000.0)
    input_text: str = Field(default="", max_length=524288)
    expected_output_text: str = Field(default="", max_length=524288)
    explanation: str = Field(default="", max_length=4000)
    ordinal: int | None = Field(default=None, ge=1)


class TestCaseUpdate(BaseModel):
    is_public: bool | None = None
    weight: float | None = Field(default=None, gt=0.0, le=1000.0)
    input_text: str | None = Field(default=None, max_length=524288)
    expected_output_text: str | None = Field(default=None, max_length=524288)
    explanation: str | None = Field(default=None, max_length=4000)
    ordinal: int | None = Field(default=None, ge=1)


class PublicTestCaseOut(BaseModel):
    """Student-safe test case DTO (NEVER serialize hidden test cases into this schema)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ordinal: int
    weight: float
    input_text: str
    expected_output_text: str
    explanation: str


class StaffTestCaseOut(BaseModel):
    """Teacher/Admin-only test case DTO exposing public and hidden test data."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ordinal: int
    is_public: bool
    weight: float
    input_text: str
    expected_output_text: str
    explanation: str
    created_at: datetime


class ReferenceSolutionUpsert(BaseModel):
    language: str = Field(min_length=1, max_length=32)
    source_code: str = Field(min_length=1, max_length=131072)


class ReferenceSolutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    language: str
    source_code: str
    last_verified_verdict: Verdict | None = None
    verification_report_json: dict[str, Any] | None = None
    verified_at: datetime | None = None
    updated_at: datetime


class ProblemCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    statement_md: str = Field(min_length=10, max_length=65536)
    input_format_md: str = Field(default="", max_length=16384)
    output_format_md: str = Field(default="", max_length=16384)
    constraints_md: str = Field(default="", max_length=16384)
    difficulty: ProblemDifficulty = ProblemDifficulty.MEDIUM
    tags: list[str] = Field(default_factory=list)
    time_limit_ms: int = Field(default=2000, ge=100, le=30000)
    memory_limit_mb: int = Field(default=256, ge=32, le=4096)
    total_marks: float = Field(default=100.0, gt=0.0, le=10000.0)
    comparison_mode: ComparisonMode = ComparisonMode.IGNORE_TRAILING_WHITESPACE
    float_tolerance: float = Field(default=1e-6, gt=0.0, le=1.0)
    count_public_in_score: bool = True
    stop_on_first_fail: bool = True
    ai_weight_percent: int = Field(default=20, ge=0, le=100)
    judge_marking_notes: str = Field(default="", max_length=16384)

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, v: list[str]) -> list[str]:
        return _clean_tags(v)


class ProblemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    statement_md: str | None = Field(default=None, min_length=10, max_length=65536)
    input_format_md: str | None = Field(default=None, max_length=16384)
    output_format_md: str | None = Field(default=None, max_length=16384)
    constraints_md: str | None = Field(default=None, max_length=16384)
    difficulty: ProblemDifficulty | None = None
    tags: list[str] | None = None
    time_limit_ms: int | None = Field(default=None, ge=100, le=30000)
    memory_limit_mb: int | None = Field(default=None, ge=32, le=4096)
    total_marks: float | None = Field(default=None, gt=0.0, le=10000.0)
    comparison_mode: ComparisonMode | None = None
    float_tolerance: float | None = Field(default=None, gt=0.0, le=1.0)
    count_public_in_score: bool | None = None
    stop_on_first_fail: bool | None = None
    ai_weight_percent: int | None = Field(default=None, ge=0, le=100)
    judge_marking_notes: str | None = Field(default=None, max_length=16384)

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, v: list[str] | None) -> list[str] | None:
        return _clean_tags(v) if v is not None else None


class ProblemSummaryOut(BaseModel):
    """Question bank list item for Teachers and Admins."""

    id: uuid.UUID
    title: str
    slug: str
    difficulty: ProblemDifficulty
    tags: list[str]
    time_limit_ms: int
    memory_limit_mb: int
    total_marks: float
    comparison_mode: ComparisonMode
    status: ProblemStatus
    public_case_count: int
    hidden_case_count: int
    is_reference_verified: bool
    created_at: datetime
    updated_at: datetime


class StaffProblemDetailOut(BaseModel):
    """Full Problem view exclusively for Teachers and Admins."""

    id: uuid.UUID
    author_id: uuid.UUID | None
    title: str
    slug: str
    statement_md: str
    input_format_md: str
    output_format_md: str
    constraints_md: str
    difficulty: ProblemDifficulty
    tags: list[str]
    time_limit_ms: int
    memory_limit_mb: int
    total_marks: float
    comparison_mode: ComparisonMode
    float_tolerance: float
    count_public_in_score: bool
    stop_on_first_fail: bool
    ai_weight_percent: int
    judge_marking_notes: str
    status: ProblemStatus
    reference_verified_at: datetime | None
    public_case_count: int
    hidden_case_count: int
    starter_codes: list[StarterCodeOut]
    test_cases: list[StaffTestCaseOut]
    reference_solution: ReferenceSolutionOut | None
    created_at: datetime
    updated_at: datetime


class StudentProblemDetailOut(BaseModel):
    """Strictly isolated Student Problem DTO (excludes hidden cases, reference code & marking notes)."""

    id: uuid.UUID
    title: str
    slug: str
    statement_md: str
    input_format_md: str
    output_format_md: str
    constraints_md: str
    difficulty: ProblemDifficulty
    tags: list[str]
    time_limit_ms: int
    memory_limit_mb: int
    total_marks: float
    comparison_mode: ComparisonMode
    starter_codes: list[StarterCodeOut]
    public_test_cases: list[PublicTestCaseOut]


class BulkTestCaseImportResponse(BaseModel):
    imported_count: int
    public_count: int
    hidden_count: int


class VerificationCaseResultOut(BaseModel):
    case_id: str
    ordinal: int
    is_public: bool
    verdict: Verdict
    time_ms: int
    memory_kb: int
    actual_preview: str
    expected_preview: str
    stderr: str


class VerificationReportOut(BaseModel):
    passed: bool
    overall_verdict: Verdict
    passed_count: int
    total_count: int
    peak_time_ms: int
    peak_memory_kb: int
    compile_output: str
    verified_at: datetime | None
    cases: list[VerificationCaseResultOut]
