from typing import Literal

from pydantic import BaseModel, Field

LanguageKey = Literal["python", "c", "cpp", "java", "javascript"]
ExecutionStatus = Literal["OK", "CE", "RE", "TLE", "MLE", "OLE", "IE"]

MAX_SOURCE_BYTES = 65_536
MAX_STDIN_BYTES = 8_388_608


class ExecuteLimits(BaseModel):
    time_limit_ms: int = Field(default=2000, ge=100, le=30_000)
    memory_limit_mb: int = Field(default=256, ge=32, le=4096)
    compile_timeout_s: int = Field(default=10, ge=2, le=30)
    max_output_bytes: int = Field(default=2_097_152, ge=1024, le=10_485_760)
    max_compile_output_bytes: int = Field(default=65_536, ge=1024, le=262_144)


class TestCaseInput(BaseModel):
    __test__ = False

    case_id: str = Field(min_length=1, max_length=64)
    stdin: str = Field(default="", max_length=MAX_STDIN_BYTES)


class ExecuteRequest(BaseModel):
    language: LanguageKey
    source_code: str = Field(min_length=1, max_length=MAX_SOURCE_BYTES)
    cases: list[TestCaseInput] = Field(min_length=1, max_length=100)
    limits: ExecuteLimits = Field(default_factory=ExecuteLimits)
    stop_on_first_fail: bool = True


class CaseExecutionResult(BaseModel):
    case_id: str
    status: ExecutionStatus
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = None
    time_ms: int = 0
    memory_kb: int = 0
    truncated: bool = False


class ExecuteResponse(BaseModel):
    compile_status: Literal["OK", "CE", "IE"] = "OK"
    compile_output: str = ""
    results: list[CaseExecutionResult]
