from dataclasses import dataclass
from typing import Any

from app.models.enums import ComparisonMode, Verdict
from app.services.comparators import compare_outputs

MAX_STUDENT_STDERR_CHARS = 4096


@dataclass(frozen=True)
class CaseSpec:
    case_id: str
    stdin: str
    expected_output: str
    is_public: bool = False
    weight: float = 1.0


@dataclass(frozen=True)
class CaseJudgment:
    case_id: str
    is_public: bool
    verdict: Verdict
    time_ms: int
    memory_kb: int
    actual_output: str
    stderr: str


@dataclass(frozen=True)
class SubmissionJudgment:
    overall_verdict: Verdict
    passed_count: int
    total_count: int
    peak_time_ms: int
    peak_memory_kb: int
    compile_output: str
    case_results: list[CaseJudgment]


_RAW_STATUS_TO_VERDICT: dict[str, Verdict] = {
    "CE": Verdict.CE,
    "RE": Verdict.RE,
    "TLE": Verdict.TLE,
    "MLE": Verdict.MLE,
    "OLE": Verdict.OLE,
    "IE": Verdict.IE,
}


def redact_stderr_for_student(stderr: str, *, is_public: bool, verdict: Verdict) -> str:
    """Prevent hidden test input leakage through runtime exception messages."""
    if is_public:
        return stderr[:MAX_STUDENT_STDERR_CHARS]
    if verdict == Verdict.RE:
        return "Runtime error on hidden test case."
    return ""


def evaluate_execution_response(
    runner_response: dict[str, Any],
    cases: list[CaseSpec],
    *,
    comparison_mode: ComparisonMode = ComparisonMode.IGNORE_TRAILING_WHITESPACE,
    float_tolerance: float = 1e-6,
    stop_on_first_fail: bool = True,
) -> SubmissionJudgment:
    """Map raw runner results and outside-sandbox output comparisons to final verdicts."""
    compile_status = runner_response.get("compile_status", "OK")
    compile_output = str(runner_response.get("compile_output") or "")
    raw_results = runner_response.get("results") or []

    if compile_status == "CE":
        return SubmissionJudgment(
            overall_verdict=Verdict.CE,
            passed_count=0,
            total_count=len(cases),
            peak_time_ms=0,
            peak_memory_kb=0,
            compile_output=compile_output,
            case_results=[],
        )

    if compile_status == "IE":
        return SubmissionJudgment(
            overall_verdict=Verdict.IE,
            passed_count=0,
            total_count=len(cases),
            peak_time_ms=0,
            peak_memory_kb=0,
            compile_output=compile_output,
            case_results=[],
        )

    raw_by_id = {str(item.get("case_id")): item for item in raw_results}
    case_results: list[CaseJudgment] = []
    passed_count = 0
    peak_time_ms = 0
    peak_memory_kb = 0
    first_failure: Verdict | None = None
    saw_ie = False

    for spec in cases:
        raw = raw_by_id.get(spec.case_id)
        if raw is None:
            if stop_on_first_fail and first_failure is not None:
                break
            saw_ie = True
            case_results.append(
                CaseJudgment(
                    case_id=spec.case_id,
                    is_public=spec.is_public,
                    verdict=Verdict.IE,
                    time_ms=0,
                    memory_kb=0,
                    actual_output="",
                    stderr="Missing result from execution runner.",
                )
            )
            continue

        raw_status = str(raw.get("status", "IE"))
        actual_output = str(raw.get("stdout") or "")
        stderr = str(raw.get("stderr") or "")
        time_ms = int(raw.get("time_ms") or 0)
        memory_kb = int(raw.get("memory_kb") or 0)

        peak_time_ms = max(peak_time_ms, time_ms)
        peak_memory_kb = max(peak_memory_kb, memory_kb)

        if raw_status == "OK":
            matched = compare_outputs(
                actual_output,
                spec.expected_output,
                mode=comparison_mode,
                float_tolerance=float_tolerance,
            )
            verdict = Verdict.AC if matched else Verdict.WA
        else:
            verdict = _RAW_STATUS_TO_VERDICT.get(raw_status, Verdict.IE)

        if verdict == Verdict.AC:
            passed_count += 1
        else:
            if verdict == Verdict.IE:
                saw_ie = True
            if first_failure is None:
                first_failure = verdict

        case_results.append(
            CaseJudgment(
                case_id=spec.case_id,
                is_public=spec.is_public,
                verdict=verdict,
                time_ms=time_ms,
                memory_kb=memory_kb,
                actual_output=actual_output,
                stderr=stderr,
            )
        )

        if stop_on_first_fail and verdict != Verdict.AC:
            break

    if saw_ie:
        overall = Verdict.IE
    elif first_failure is not None:
        overall = first_failure
    elif cases:
        overall = Verdict.AC
    else:
        overall = Verdict.IE

    return SubmissionJudgment(
        overall_verdict=overall,
        passed_count=passed_count,
        total_count=len(cases),
        peak_time_ms=peak_time_ms,
        peak_memory_kb=peak_memory_kb,
        compile_output="",
        case_results=case_results,
    )
