import logging
import secrets
import time
from collections.abc import Callable
from typing import Any

from app.container_spec import (
    SANDBOX_LABEL,
    STARTUP_GRACE_SECONDS,
    build_container_kwargs,
    build_stdin_payload,
    extract_memory_kb,
    get_docker_client,
    reap_orphan_containers,
)
from app.languages import LANGUAGE_SPECS, LanguageSpec
from app.schemas import (
    CaseExecutionResult,
    ExecuteLimits,
    ExecuteRequest,
    ExecuteResponse,
)
from app.stream_io import (
    StreamReadResult,
    parse_stream_with_marker,
    read_multiplexed_stream,
)

logger = logging.getLogger(__name__)

# Re-exported for backwards-compatible imports and unit-test monkeypatching.
_read_multiplexed_stream = read_multiplexed_stream

__all__ = [
    "SANDBOX_LABEL",
    "build_container_kwargs",
    "build_stdin_payload",
    "execute_batch",
    "get_docker_client",
    "parse_stream_with_marker",
    "reap_orphan_containers",
    "run_single_case",
]


def _coerce_stream_result(raw: StreamReadResult | tuple[bytes, bytes, bool, bool]) -> StreamReadResult:
    if isinstance(raw, StreamReadResult):
        return raw
    stdout, stderr, timed_out, ole = raw
    return StreamReadResult(
        stdout=stdout,
        stderr=stderr,
        timed_out=timed_out,
        ole=ole,
        marker_seen=False,
        run_elapsed_ms=0,
    )


def _classify_post_run(
    spec: LanguageSpec,
    case_id: str,
    limits: ExecuteLimits,
    marker: str,
    stream: StreamReadResult,
    exit_code: int,
    oom_killed: bool,
    memory_kb: int,
) -> tuple[bool, str, CaseExecutionResult]:
    marker_found, compile_output, run_stdout, run_stderr, truncated = parse_stream_with_marker(
        stream.stdout,
        stream.stderr,
        marker,
        max_output_bytes=limits.max_output_bytes,
        max_compile_output_bytes=limits.max_compile_output_bytes,
    )
    elapsed_ms = stream.run_elapsed_ms

    if stream.ole:
        if not marker_found and spec.compiled:
            return (
                True,
                compile_output or "Compiler output exceeded limit.",
                CaseExecutionResult(case_id=case_id, status="CE", time_ms=elapsed_ms),
            )
        return (
            False,
            "",
            CaseExecutionResult(
                case_id=case_id,
                status="OLE",
                stdout=run_stdout,
                stderr=run_stderr,
                exit_code=exit_code,
                time_ms=elapsed_ms,
                memory_kb=memory_kb,
                truncated=True,
            ),
        )

    if not marker_found:
        if oom_killed:
            return (
                False,
                "",
                CaseExecutionResult(
                    case_id=case_id, status="MLE", exit_code=exit_code, time_ms=elapsed_ms, memory_kb=memory_kb
                ),
            )
        if spec.compiled:
            return (
                True,
                compile_output or "Compilation failed.",
                CaseExecutionResult(case_id=case_id, status="CE", exit_code=exit_code, time_ms=elapsed_ms),
            )
        return (
            False,
            "",
            CaseExecutionResult(
                case_id=case_id,
                status="IE",
                stderr=compile_output or "Sandbox bootstrap failed before execution.",
                exit_code=exit_code,
                time_ms=elapsed_ms,
            ),
        )

    if oom_killed:
        return (
            False,
            "",
            CaseExecutionResult(
                case_id=case_id,
                status="MLE",
                stdout=run_stdout,
                stderr=run_stderr,
                exit_code=exit_code,
                time_ms=elapsed_ms,
                memory_kb=memory_kb,
                truncated=truncated,
            ),
        )

    if elapsed_ms > limits.time_limit_ms:
        return (
            False,
            "",
            CaseExecutionResult(
                case_id=case_id,
                status="TLE",
                stdout=run_stdout,
                stderr=run_stderr,
                exit_code=exit_code,
                time_ms=limits.time_limit_ms,
                memory_kb=memory_kb,
                truncated=truncated,
            ),
        )

    if truncated:
        return (
            False,
            "",
            CaseExecutionResult(
                case_id=case_id,
                status="OLE",
                stdout=run_stdout,
                stderr=run_stderr,
                exit_code=exit_code,
                time_ms=elapsed_ms,
                memory_kb=memory_kb,
                truncated=True,
            ),
        )

    status = "OK" if exit_code == 0 else "RE"
    return (
        False,
        "",
        CaseExecutionResult(
            case_id=case_id,
            status=status,
            stdout=run_stdout,
            stderr=run_stderr,
            exit_code=exit_code,
            time_ms=elapsed_ms,
            memory_kb=memory_kb,
            truncated=False,
        ),
    )


def run_single_case(
    client: Any,
    spec: LanguageSpec,
    source_code: str,
    case_id: str,
    case_stdin: str,
    limits: ExecuteLimits,
) -> tuple[bool, str, CaseExecutionResult]:
    """Execute a single test case in a fresh ephemeral container."""
    marker = f"CG_RUN_MARKER_{secrets.token_hex(16)}"
    kwargs = build_container_kwargs(spec, limits, marker)
    payload = build_stdin_payload(source_code, case_stdin)

    container = None
    sock = None
    compile_budget = limits.compile_timeout_s if spec.compiled else 0
    compile_deadline = (
        time.monotonic() + compile_budget + (limits.time_limit_ms / 1000.0) + STARTUP_GRACE_SECONDS
    )
    max_stream_bytes = limits.max_output_bytes + limits.max_compile_output_bytes + 4096

    try:
        container = client.containers.create(**kwargs)
        sock = container.attach_socket(params={"stdin": 1, "stdout": 1, "stderr": 1, "stream": 1})
        container.start()

        raw_sock = getattr(sock, "_sock", sock)
        raw_sock.sendall(payload)
        # Do NOT call shutdown(1): HAProxy (docker-socket-proxy) drops upgraded stream responses
        # on half-close. run.sh reads exact length-prefixed byte counts for both source and stdin.

        raw_stream = _read_multiplexed_stream(
            sock,
            compile_deadline,
            max_stream_bytes,
            marker=marker,
            run_time_limit_ms=limits.time_limit_ms,
        )
        stream = _coerce_stream_result(raw_stream)

        if stream.timed_out:
            try:
                container.kill()
            except Exception:
                pass
            if not stream.marker_seen and spec.compiled:
                return (
                    True,
                    "Compilation timed out.",
                    CaseExecutionResult(case_id=case_id, status="CE", time_ms=0),
                )
            return (
                False,
                "",
                CaseExecutionResult(
                    case_id=case_id,
                    status="TLE",
                    time_ms=limits.time_limit_ms,
                ),
            )

        wait_result = container.wait(timeout=5)
        exit_code = int(wait_result.get("StatusCode", -1))
        oom_killed = False
        try:
            container.reload()
            oom_killed = bool(container.attrs.get("State", {}).get("OOMKilled", False))
        except Exception:
            pass
        memory_kb = extract_memory_kb(container)

        return _classify_post_run(spec, case_id, limits, marker, stream, exit_code, oom_killed, memory_kb)
    except Exception as exc:
        logger.error("Sandbox execution internal error for case %s: %s", case_id, exc)
        return (
            False,
            "",
            CaseExecutionResult(case_id=case_id, status="IE", stderr="Execution engine internal error."),
        )
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass
        if container is not None:
            try:
                container.kill()
            except Exception:
                pass
            try:
                container.remove(force=True)
            except Exception as exc:
                logger.warning("Failed removing sandbox container: %s", exc)


def execute_batch(
    request: ExecuteRequest,
    *,
    client_factory: Callable[[], Any] = get_docker_client,
) -> ExecuteResponse:
    """Run a submission across all requested test cases in isolated ephemeral containers."""
    spec = LANGUAGE_SPECS[request.language]
    try:
        client = client_factory()
    except Exception as exc:
        logger.error("Docker socket proxy unavailable: %s", exc)
        return ExecuteResponse(
            compile_status="IE",
            compile_output="Sandbox daemon unavailable.",
            results=[
                CaseExecutionResult(
                    case_id=case.case_id, status="IE", stderr="Sandbox daemon unavailable."
                )
                for case in request.cases
            ],
        )

    results: list[CaseExecutionResult] = []
    for case in request.cases:
        is_ce, compile_output, case_res = run_single_case(
            client, spec, request.source_code, case.case_id, case.stdin, request.limits
        )
        if is_ce:
            return ExecuteResponse(
                compile_status="CE", compile_output=compile_output, results=[case_res]
            )
        results.append(case_res)
        if request.stop_on_first_fail and case_res.status != "OK":
            break

    return ExecuteResponse(compile_status="OK", compile_output="", results=results)
