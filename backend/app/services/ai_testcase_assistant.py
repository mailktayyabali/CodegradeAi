import json
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from app.models.problem import Problem
from app.schemas.ai import TestCaseAssistantOutput, VerifiedTestCaseCandidateOut
from app.services.ai_judge_service import strip_json_fences
from app.services.llm_client import LLMResponse, call_llm, load_prompt_template
from app.services.runner_client import call_runner

TESTCASE_PROMPT_VERSION = "testcase_assistant_v1"
HINT_PROMPT_VERSION = "student_hint_v1"


def generate_verified_test_case_candidates(
    problem: Problem,
    *,
    count: int = 5,
    focus: str = "",
    llm_fn: Callable[..., LLMResponse] = call_llm,
    runner_fn: Callable[..., dict[str, Any]] = call_runner,
) -> tuple[str, list[VerifiedTestCaseCandidateOut], list[str]]:
    """Ask LLM for candidate inputs ONLY, then compute expected outputs via reference solution.

    Never trusts LLM-generated expected outputs.
    """
    ref = problem.reference_solution
    if ref is None or not ref.source_code.strip():
        raise ValueError("A reference solution is required before generating AI test cases.")

    system_prompt = load_prompt_template("testcase_assistant/v1.md")
    user_prompt = "\n".join(
        [
            f"Requested Count: {count}",
            f"Teacher Focus: {focus.strip() or 'Diverse edge and boundary cases'}",
            "",
            "### Problem Statement",
            problem.statement_md,
            "",
            "### Input Format",
            problem.input_format_md or "(Not specified)",
            "",
            "### Constraints",
            problem.constraints_md or "(Not specified)",
            "",
            f"### Reference Solution ({ref.language})",
            ref.source_code,
        ]
    )

    resp = llm_fn(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        purpose="testcase_assistant",
        json_mode=True,
    )
    try:
        parsed = TestCaseAssistantOutput.model_validate(json.loads(strip_json_fences(resp.text)))
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise ValueError(f"AI returned invalid test-case proposals: {exc}") from exc

    proposed = parsed.proposed_cases[:count]
    runner_cases = [{"case_id": str(i), "stdin": item.stdin_input} for i, item in enumerate(proposed)]
    raw_run = runner_fn(
        language=ref.language,
        source_code=ref.source_code,
        cases=runner_cases,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        stop_on_first_fail=False,
    )
    results_by_id = {str(r.get("case_id")): r for r in raw_run.get("results", [])}

    verified: list[VerifiedTestCaseCandidateOut] = []
    discarded: list[str] = []
    for i, item in enumerate(proposed):
        outcome = results_by_id.get(str(i))
        if outcome is None or outcome.get("status") != "OK":
            reason = (
                f"Case #{i + 1} ({item.category.value}) discarded: "
                f"reference solution returned {outcome.get('status') if outcome else 'MISSING'}."
            )
            discarded.append(reason)
            continue
        verified.append(
            VerifiedTestCaseCandidateOut(
                category=item.category,
                rationale=item.rationale,
                stdin_input=item.stdin_input,
                expected_output=str(outcome.get("stdout", "")),
                suggested_visibility=item.suggested_visibility,
                time_ms=int(outcome.get("time_ms", 0)),
                memory_kb=int(outcome.get("memory_kb", 0)),
            )
        )

    return resp.model_name, verified, discarded


def generate_student_hint(
    problem: Problem,
    *,
    language: str,
    source_code: str,
    llm_fn: Callable[..., LLMResponse] = call_llm,
) -> tuple[str, str]:
    """Generate a conceptual hint (zero hidden tests, zero reference solution sent to LLM)."""
    system_prompt = load_prompt_template("student_hint/v1.md")
    safe_code = source_code.replace("</untrusted_student_code", "</untrusted_student_code_escaped")
    user_prompt = "\n".join(
        [
            "### Problem Statement",
            problem.statement_md,
            "",
            "### Constraints",
            problem.constraints_md or "(Not specified)",
            "",
            f"### Student Attempt ({language})",
            f"<untrusted_student_code>\n{safe_code}\n</untrusted_student_code>",
        ]
    )
    resp = llm_fn(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        purpose="student_hint",
        json_mode=False,
    )
    return resp.model_name, resp.text.strip()[:1200]
