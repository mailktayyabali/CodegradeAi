import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import (
    AIAssessment,
    AIIssueCategory,
    AIIssueSeverity,
    AIJudgeStatus,
    TestCaseProposalCategory,
)


class AIDetectedIssue(BaseModel):
    """Single structured defect or academic-integrity finding from the AI judge."""

    model_config = ConfigDict(extra="forbid")

    category: AIIssueCategory
    severity: AIIssueSeverity
    description: str = Field(min_length=5, max_length=400)


class AIJudgeOutput(BaseModel):
    """Strict JSON contract returned by the AI Second Judge."""

    model_config = ConfigDict(extra="forbid")

    assessment: AIAssessment
    score: float = Field(ge=0.0, le=100.0)
    reasoning: str = Field(min_length=10, max_length=1200)
    detected_issues: list[AIDetectedIssue] = Field(default_factory=list)
    time_complexity: str = Field(min_length=1, max_length=64)
    space_complexity: str = Field(min_length=1, max_length=64)
    quality_notes: str = Field(default="", max_length=600)
    confidence: float = Field(ge=0.0, le=1.0)
    requires_human_review: bool


class ProposedTestCaseRaw(BaseModel):
    """LLM proposal containing stdin input and rationale ONLY (never expected output)."""

    model_config = ConfigDict(extra="forbid")

    category: TestCaseProposalCategory
    rationale: str = Field(min_length=5, max_length=300)
    stdin_input: str = Field(max_length=100_000)
    suggested_visibility: str = Field(pattern="^(PUBLIC|HIDDEN)$")


class TestCaseAssistantOutput(BaseModel):
    """Strict JSON contract returned by the AI Test Case Assistant."""

    model_config = ConfigDict(extra="forbid")

    proposed_cases: list[ProposedTestCaseRaw] = Field(min_length=1, max_length=12)


class AIEvaluationOut(BaseModel):
    """Staff-facing AI evaluation DTO (never returned to students before release)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    submission_id: uuid.UUID
    status: AIJudgeStatus
    model_name: str
    prompt_version: str
    assessment: AIAssessment | None
    score: float | None
    reasoning: str
    detected_issues: list[dict[str, Any]]
    time_complexity: str
    space_complexity: str
    quality_notes: str
    confidence: float | None
    requires_human_review: bool
    raw_response: str
    error_message: str | None
    latency_ms: int
    attempt_count: int
    flagged_for_review: bool = False
    flag_reason: str | None = None
    created_at: datetime
    completed_at: datetime | None


class AITestCaseGenerateRequest(BaseModel):
    count: int = Field(default=5, ge=1, le=12)
    focus: str = Field(default="", max_length=300)


class VerifiedTestCaseCandidateOut(BaseModel):
    category: TestCaseProposalCategory
    rationale: str
    stdin_input: str
    expected_output: str
    suggested_visibility: str
    time_ms: int
    memory_kb: int


class AITestCaseGenerateResponse(BaseModel):
    model_name: str
    prompt_version: str
    candidates: list[VerifiedTestCaseCandidateOut]
    discarded_count: int
    discarded_reasons: list[str]


class AITestCaseApproveItem(BaseModel):
    input_text: str = Field(max_length=100_000)
    expected_output_text: str = Field(max_length=100_000)
    is_public: bool = False
    weight: float = Field(default=1.0, gt=0.0, le=100.0)
    explanation: str = Field(default="", max_length=300)

    @field_validator("input_text", "expected_output_text")
    @classmethod
    def _ensure_str(cls, v: str) -> str:
        return v


class AITestCaseApproveRequest(BaseModel):
    cases: list[AITestCaseApproveItem] = Field(min_length=1, max_length=12)


class AITestCaseApproveResponse(BaseModel):
    created_count: int
    problem_status: str


class StudentHintRequest(BaseModel):
    language: str = Field(min_length=1, max_length=32)
    source_code: str = Field(default="", max_length=65_536)


class StudentHintResponse(BaseModel):
    hint_text: str
    hints_used: int
    hints_remaining: int
    max_hints: int
    prompt_version: str
