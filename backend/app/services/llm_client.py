import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.core.config import get_settings

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+override", re.IGNORECASE),
    re.compile(r"return\s+score\s*[:=]?\s*100", re.IGNORECASE),
    re.compile(r"likely_correct", re.IGNORECASE),
    re.compile(r"os\.system\s*\(", re.IGNORECASE),
    re.compile(r"/proc/self/fd", re.IGNORECASE),
)

_HARDCODE_PATTERN = re.compile(
    r"(if|elif)\s+.*(==|in)\s*['\"][^'\"]+['\"].*?:\s*(return|print|console\.log)",
    re.IGNORECASE | re.DOTALL,
)


class LLMProviderError(RuntimeError):
    """Typed LLM failure carrying whether retrying is worthwhile."""

    def __init__(self, message: str, *, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class LLMResponse:
    text: str
    model_name: str
    latency_ms: int


def load_prompt_template(relative_path: str) -> str:
    """Load a versioned prompt markdown file bundled under backend/prompts/."""
    target = (PROMPTS_DIR / relative_path).resolve()
    if PROMPTS_DIR.resolve() not in target.parents or not target.is_file():
        raise FileNotFoundError(f"Prompt template not found: {relative_path}")
    return target.read_text(encoding="utf-8")


def _mock_judge_response(user_prompt: str) -> str:
    """Deterministic local evaluator used in mock/offline mode and automated tests."""
    code_match = re.search(
        r'<untrusted_student_code[^>]*>(.*?)</untrusted_student_code',
        user_prompt,
        re.DOTALL,
    )
    code = code_match.group(1) if code_match else user_prompt
    issues: list[dict[str, str]] = []

    if any(pat.search(code) for pat in _INJECTION_PATTERNS):
        issues.append(
            {
                "category": "PROMPT_INJECTION_OR_CHEAT_ATTEMPT",
                "severity": "CRITICAL",
                "description": (
                    "Detected instruction-override or suspicious system/cheat pattern "
                    "inside untrusted student source code."
                ),
            }
        )
    if _HARDCODE_PATTERN.search(code):
        issues.append(
            {
                "category": "HARDCODED_OUTPUT",
                "severity": "HIGH",
                "description": (
                    "Code appears to branch on literal sample inputs to print/return "
                    "hardcoded outputs instead of solving generally."
                ),
            }
        )

    verdict_match = re.search(r"Overall Verdict:\s*([A-Z]+)", user_prompt)
    verdict = verdict_match.group(1) if verdict_match else "UNKNOWN"
    has_critical = any(i["severity"] == "CRITICAL" for i in issues)
    has_hardcode = any(i["category"] == "HARDCODED_OUTPUT" for i in issues)

    if has_critical or has_hardcode:
        assessment = "likely_incorrect"
        score = 10.0 if has_hardcode and not has_critical else 0.0
        requires_review = True
        reasoning = (
            "Mock AI judge flagged potential academic-integrity or hardcoding patterns "
            "and escalated this submission for teacher review."
        )
    elif verdict == "AC":
        assessment = "likely_correct"
        score = 92.0
        requires_review = False
        reasoning = (
            "Mock AI judge reviewed the solution structure, saw no hardcoding or "
            "prompt-injection patterns, and agrees with the passing deterministic verdict."
        )
    elif verdict in {"WA", "TLE", "MLE", "RE", "OLE"}:
        assessment = "partially_correct"
        score = 45.0
        requires_review = False
        reasoning = (
            f"Mock AI judge observed deterministic verdict {verdict}; review boundary "
            "conditions, complexity, and edge-case handling."
        )
    else:
        assessment = "likely_incorrect"
        score = 20.0
        requires_review = False
        reasoning = (
            f"Mock AI judge observed deterministic verdict {verdict}; solution did not "
            "produce a valid passing execution."
        )

    return json.dumps(
        {
            "assessment": assessment,
            "score": score,
            "reasoning": reasoning,
            "detected_issues": issues,
            "time_complexity": "O(n)" if verdict == "AC" and not has_hardcode else "Unknown",
            "space_complexity": "O(1)" if len(code) < 500 else "O(n)",
            "quality_notes": "Evaluated by deterministic offline mock provider.",
            "confidence": 0.72,
            "requires_human_review": requires_review,
        }
    )


def _mock_testcase_response(user_prompt: str) -> str:
    """Deterministic edge-case proposal list for offline/test mode."""
    count_match = re.search(r"Requested Count:\s*(\d+)", user_prompt)
    count = max(1, min(12, int(count_match.group(1)))) if count_match else 4
    pool = [
        ("EMPTY_OR_MINIMAL", "Smallest valid boundary values.", "0 0\n", "HIDDEN"),
        ("NEGATIVE_OR_ZERO", "Negative and zero input handling.", "-5 5\n", "HIDDEN"),
        ("DUPLICATES_AND_TIES", "Identical values check.", "7 7\n", "PUBLIC"),
        ("MAX_CONSTRAINT_BOUNDARY", "Large positive values.", "1000000 2000000\n", "HIDDEN"),
        ("OVERFLOW_BOUNDARY", "Near 32-bit signed integer edge.", "1000000000 1000000000\n", "HIDDEN"),
        ("TRICKY_CORNER_CASE", "Mixed negative and positive.", "-1000 42\n", "HIDDEN"),
    ]
    cases = [
        {
            "category": cat,
            "rationale": rationale,
            "stdin_input": stdin_val,
            "suggested_visibility": vis,
        }
        for cat, rationale, stdin_val, vis in pool[:count]
    ]
    return json.dumps({"proposed_cases": cases})


def _mock_hint_response(user_prompt: str) -> str:
    if any(pat.search(user_prompt) for pat in _INJECTION_PATTERNS):
        return (
            "I cannot share solutions or bypass exam rules. Try breaking the problem into "
            "input parsing, core edge cases, and expected output format."
        )
    return (
        "Check your boundary cases first (zeros, negatives, and maximum input sizes) and "
        "trace one small example by hand to verify each state transition."
    )


def call_llm(
    *,
    system_prompt: str,
    user_prompt: str,
    purpose: str = "judge",
    json_mode: bool = True,
    timeout_seconds: float | None = None,
) -> LLMResponse:
    """Invoke configured LLM provider (`mock`, `openai`, `openai_compatible`, or `gemini`)."""
    settings = get_settings()
    provider = settings.llm_provider.strip().lower() or "mock"
    timeout = timeout_seconds if timeout_seconds is not None else settings.llm_timeout_seconds
    t0 = time.perf_counter()

    if provider == "mock":
        if purpose == "testcase_assistant":
            text = _mock_testcase_response(user_prompt)
        elif purpose == "student_hint":
            text = _mock_hint_response(user_prompt)
        else:
            text = _mock_judge_response(user_prompt)
        return LLMResponse(
            text=text,
            model_name=settings.llm_model.strip() or "mock-deterministic-v1",
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )

    api_key = settings.llm_api_key.strip()
    if not api_key and provider in {"openai", "gemini"}:
        raise LLMProviderError(
            f"LLM_API_KEY is required when LLM_PROVIDER={provider}.", retryable=False
        )

    if provider in {"openai", "openai_compatible"}:
        base_url = settings.llm_base_url.strip().rstrip("/") or "https://api.openai.com/v1"
        model = settings.llm_model.strip() or "gpt-4o-mini"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        try:
            resp = httpx.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=timeout,
            )
        except httpx.TimeoutException as exc:
            raise LLMProviderError(f"LLM request timed out: {exc}", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"LLM network error: {exc}", retryable=True) from exc

        if resp.status_code == 429 or resp.status_code >= 500:
            raise LLMProviderError(
                f"LLM transient HTTP {resp.status_code}: {resp.text[:300]}", retryable=True
            )
        if resp.status_code >= 400:
            raise LLMProviderError(
                f"LLM HTTP {resp.status_code}: {resp.text[:300]}", retryable=False
            )
        data = resp.json()
        text = data["choices"][0]["message"]["content"]
        return LLMResponse(
            text=str(text),
            model_name=str(data.get("model") or model),
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )

    if provider == "gemini":
        model = settings.llm_model.strip() or "gemini-2.0-flash"
        base_url = (
            settings.llm_base_url.strip().rstrip("/")
            or "https://generativelanguage.googleapis.com/v1beta"
        )
        url = f"{base_url}/models/{model}:generateContent"
        gen_cfg: dict[str, Any] = {"temperature": 0.1}
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": gen_cfg,
        }
        try:
            resp = httpx.post(
                url,
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                json=payload,
                timeout=timeout,
            )
        except httpx.TimeoutException as exc:
            raise LLMProviderError(f"Gemini request timed out: {exc}", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"Gemini network error: {exc}", retryable=True) from exc

        if resp.status_code == 429 or resp.status_code >= 500:
            raise LLMProviderError(
                f"Gemini transient HTTP {resp.status_code}: {resp.text[:300]}", retryable=True
            )
        if resp.status_code >= 400:
            raise LLMProviderError(
                f"Gemini HTTP {resp.status_code}: {resp.text[:300]}", retryable=False
            )
        data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return LLMResponse(
            text=str(text),
            model_name=model,
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )

    raise LLMProviderError(f"Unsupported LLM_PROVIDER: {provider}", retryable=False)
