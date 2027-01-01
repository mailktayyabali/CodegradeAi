import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    AggregationMode,
    AIAssessment,
    AIJudgeStatus,
    IntegrityEventType,
    ProblemDifficulty,
    ScoringMode,
    SubmissionStatus,
    Verdict,
)
from app.schemas.problem import StudentProblemDetailOut

MAX_SOURCE_BYTES = 65_536
MAX_CUSTOM_STDIN_BYTES = 1_048_576


class TestProblemConfig(BaseModel):
    problem_id: uuid.UUID
    display_order: int = Field(default=0, ge=0)
    marks_override: float | None = Field(default=None, gt=0, le=1000)


class TestCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=10_000)
    opens_at: datetime
    closes_at: datetime
    duration_minutes: int = Field(default=60, ge=5, le=720)
    allowed_languages: list[str] = Field(min_length=1)
    max_submissions_per_problem: int = Field(default=20, ge=1, le=200)
    scoring_mode: ScoringMode = ScoringMode.PARTIAL
    aggregation_mode: AggregationMode = AggregationMode.BEST
    wrong_attempt_penalty: float = Field(default=0.0, ge=0.0, le=50.0)
    access_password: str | None = Field(default=None, min_length=4, max_length=100)
    show_leaderboard: bool = False
    show_ai_feedback: bool = True
    problems: list[TestProblemConfig] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def validate_window(self) -> "TestCreate":
        if self.closes_at <= self.opens_at:
            raise ValueError("closes_at must be strictly after opens_at.")
        return self


class TestUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=10_000)
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=720)
    allowed_languages: list[str] | None = None
    max_submissions_per_problem: int | None = Field(default=None, ge=1, le=200)
    scoring_mode: ScoringMode | None = None
    aggregation_mode: AggregationMode | None = None
    wrong_attempt_penalty: float | None = Field(default=None, ge=0.0, le=50.0)
    access_password: str | None = Field(default=None, max_length=100)
    clear_access_password: bool = False
    show_leaderboard: bool | None = None
    show_ai_feedback: bool | None = None
    problems: list[TestProblemConfig] | None = None


class TestProblemOut(BaseModel):
    problem_id: uuid.UUID
    title: str
    slug: str
    difficulty: ProblemDifficulty
    display_order: int
    marks: float
    marks_override: float | None = None


class TestSummaryOut(BaseModel):
    id: uuid.UUID
    creator_id: uuid.UUID | None = None
    title: str
    opens_at: datetime
    closes_at: datetime
    duration_minutes: int
    allowed_languages: list[str]
    max_submissions_per_problem: int
    scoring_mode: ScoringMode
    aggregation_mode: AggregationMode
    access_code: str
    has_access_password: bool
    problem_count: int
    enrollment_count: int
    results_released_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TestDetailOut(TestSummaryOut):
    description: str
    wrong_attempt_penalty: float
    show_leaderboard: bool
    show_ai_feedback: bool
    problems: list[TestProblemOut]


class TestAssignRequest(BaseModel):
    student_emails: list[str] = Field(default_factory=list, max_length=200)
    student_ids: list[uuid.UUID] = Field(default_factory=list, max_length=200)


class TestAssignResponse(BaseModel):
    assigned_count: int
    already_enrolled_count: int
    not_found_emails: list[str]


class LiveDraftOut(BaseModel):
    student_id: uuid.UUID
    student_name: str
    student_email: str
    problem_id: uuid.UUID
    problem_title: str
    language: str
    source_code: str
    updated_at: datetime


class IntegrityEventCreate(BaseModel):
    problem_id: uuid.UUID | None = None
    event_type: IntegrityEventType
    metadata_json: dict[str, Any] | None = None


class IntegrityEventOut(BaseModel):
    id: uuid.UUID
    test_id: uuid.UUID
    student_id: uuid.UUID
    student_name: str
    student_email: str
    problem_id: uuid.UUID | None = None
    event_type: IntegrityEventType
    metadata_json: dict[str, Any] | None = None
    occurred_at: datetime


class StaffSubmissionSummaryOut(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    student_name: str
    student_email: str
    problem_id: uuid.UUID | None = None
    problem_title: str
    language: str
    status: SubmissionStatus
    verdict: Verdict | None = None
    passed_count: int
    total_count: int
    peak_time_ms: int
    peak_memory_kb: int
    flagged_for_review: bool = False
    flag_reason: str | None = None
    ai_status: AIJudgeStatus | None = None
    ai_assessment: AIAssessment | None = None
    ai_score: float | None = None
    created_at: datetime
    judged_at: datetime | None = None


class StudentJoinRequest(BaseModel):
    access_code: str = Field(min_length=4, max_length=24)
    access_password: str | None = Field(default=None, max_length=100)


class StudentEnrollmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    test_id: uuid.UUID
    started_at: datetime | None = None
    expires_at: datetime | None = None
    submitted_at: datetime | None = None
    auto_submitted: bool


class StudentTestSummaryOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    opens_at: datetime
    closes_at: datetime
    duration_minutes: int
    allowed_languages: list[str]
    max_submissions_per_problem: int
    problem_count: int
    has_access_password: bool
    results_released_at: datetime | None = None
    enrollment: StudentEnrollmentOut
    server_time: datetime


class StudentTestProblemStatusOut(BaseModel):
    problem_id: uuid.UUID
    title: str
    difficulty: ProblemDifficulty
    display_order: int
    marks: float
    progress: str  # NOT_ATTEMPTED | ATTEMPTED | SOLVED
    submission_count: int


class StudentTestDetailOut(StudentTestSummaryOut):
    problems: list[StudentTestProblemStatusOut]


class DraftUpsertRequest(BaseModel):
    language: str = Field(min_length=1, max_length=32)
    source_code: str = Field(max_length=MAX_SOURCE_BYTES)


class DraftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    problem_id: uuid.UUID
    language: str
    source_code: str
    updated_at: datetime


class StudentProblemInTestOut(BaseModel):
    problem: StudentProblemDetailOut
    allowed_languages: list[str]
    drafts: list[DraftOut]
    submission_count: int
    max_submissions_per_problem: int
    in_flight_submission_id: uuid.UUID | None = None
    server_time: datetime
    expires_at: datetime | None = None


class RunCodeRequest(BaseModel):
    language: str = Field(min_length=1, max_length=32)
    source_code: str = Field(min_length=1, max_length=MAX_SOURCE_BYTES)
    custom_input: str | None = Field(default=None, max_length=MAX_CUSTOM_STDIN_BYTES)


class RunCaseResultOut(BaseModel):
    label: str
    is_custom: bool
    verdict: Verdict
    input_text: str
    expected_output: str | None = None
    actual_output: str
    stderr: str
    time_ms: int
    memory_kb: int


class RunCodeResponse(BaseModel):
    compile_status: str
    compile_output: str
    results: list[RunCaseResultOut]


class SubmitCodeRequest(BaseModel):
    language: str = Field(min_length=1, max_length=32)
    source_code: str = Field(min_length=1, max_length=MAX_SOURCE_BYTES)


class StudentCaseResultOut(BaseModel):
    """Strictly zero-leak DTO: hidden test cases expose ONLY ordinal, is_public, and verdict."""

    ordinal: int
    is_public: bool
    verdict: Verdict
    time_ms: int | None = None
    memory_kb: int | None = None
    stderr: str | None = None


class StudentSubmissionOut(BaseModel):
    id: uuid.UUID
    test_id: uuid.UUID | None = None
    problem_id: uuid.UUID | None = None
    language: str
    status: SubmissionStatus
    verdict: Verdict | None = None
    passed_count: int
    total_count: int
    peak_time_ms: int
    peak_memory_kb: int
    compile_output: str
    case_results: list[StudentCaseResultOut]
    created_at: datetime
    judged_at: datetime | None = None
