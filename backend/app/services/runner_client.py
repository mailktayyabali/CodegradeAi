import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _ie_fallback(cases: list[dict[str, str]], message: str) -> dict[str, Any]:
    return {
        "compile_status": "IE",
        "compile_output": message,
        "results": [
            {"case_id": case["case_id"], "status": "IE", "stderr": message}
            for case in cases
        ],
    }


def call_runner(
    *,
    language: str,
    source_code: str,
    cases: list[dict[str, str]],
    time_limit_ms: int = 2000,
    memory_limit_mb: int = 256,
    compile_timeout_s: int = 10,
    max_output_bytes: int = 2_097_152,
    stop_on_first_fail: bool = True,
    max_timeout_s: float | None = None,
) -> dict[str, Any]:
    """Send stdin-only execution payload to the isolated runner service.

    Expected outputs MUST NEVER be passed to this function.
    """
    settings = get_settings()
    url = f"{settings.runner_url.rstrip('/')}/execute"
    headers: dict[str, str] = {}
    token = getattr(settings, "runner_internal_token", "").strip()
    if token:
        headers["X-Runner-Token"] = token

    payload = {
        "language": language,
        "source_code": source_code,
        "cases": [{"case_id": c["case_id"], "stdin": c["stdin"]} for c in cases],
        "limits": {
            "time_limit_ms": time_limit_ms,
            "memory_limit_mb": memory_limit_mb,
            "compile_timeout_s": compile_timeout_s,
            "max_output_bytes": max_output_bytes,
        },
        "stop_on_first_fail": stop_on_first_fail,
    }

    per_case_s = compile_timeout_s + (time_limit_ms / 1000.0) + 5.0
    cap_s = max_timeout_s if max_timeout_s is not None else 180.0
    timeout_s = min(max(15.0, per_case_s * max(1, len(cases))), cap_s)

    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=timeout_s)
        if response.status_code != 200:
            logger.error("Runner returned HTTP %s: %s", response.status_code, response.text[:300])
            return _ie_fallback(cases, f"Runner returned HTTP {response.status_code}.")
        return response.json()
    except Exception as exc:
        logger.error("Runner request failed: %s", exc)
        return _ie_fallback(cases, "Execution runner unreachable.")
