import logging
import secrets
import select
import struct
import time
from collections.abc import Callable
from typing import Any

from app.languages import LANGUAGE_SPECS, LanguageSpec
from app.schemas import (
    CaseExecutionResult,
    ExecuteLimits,
    ExecuteRequest,
    ExecuteResponse,
)

logger = logging.getLogger(__name__)

SANDBOX_LABEL = "codegrade.sandbox"
SANDBOX_UID_GID = "10001:10001"
TMPFS_SPEC = {"/workspace": "rw,nosuid,nodev,size=32m"}
NANO_CPUS = 1_000_000_000
STARTUP_GRACE_SECONDS = 3.0


def build_stdin_payload(source_code: str, case_stdin: str) -> bytes:
    """Frame source code length, source bytes, and single test stdin for run.sh."""
    src_bytes = source_code.encode("utf-8")
    in_bytes = case_stdin.encode("utf-8")
    header = f"{len(src_bytes)}\n".encode("ascii")
    return header + src_bytes + in_bytes


def build_container_kwargs(
    spec: LanguageSpec,
    limits: ExecuteLimits,
    marker: str,
) -> dict[str, Any]:
    """Construct locked-down Docker container creation arguments."""
    effective_mem_mb = limits.memory_limit_mb + spec.memory_overhead_mb
    compile_timeout = limits.compile_timeout_s if spec.compiled else 0
    return {
        "image": spec.image,
        "command": [spec.key, marker, str(compile_timeout), str(limits.memory_limit_mb)],
        "user": SANDBOX_UID_GID,
        "working_dir": "/workspace",
        "network_mode": "none",
        "read_only": True,
        "tmpfs": TMPFS_SPEC,
        "cap_drop": ["ALL"],
        "security_opt": ["no-new-privileges:true"],
        "pids_limit": spec.pids_limit,
        "mem_limit": f"{effective_mem_mb}m",
        "memswap_limit": f"{effective_mem_mb}m",
        "oom_kill_disable": False,
        "nano_cpus": NANO_CPUS,
        "stdin_open": True,
        "environment": {},
        "labels": {SANDBOX_LABEL: "true"},
        "detach": True,
    }


def parse_stream_with_marker(
    raw_stdout: bytes,
    raw_stderr: bytes,
    marker: str,
    *,
    max_output_bytes: int,
    max_compile_output_bytes: int,
) -> tuple[bool, str, str, str, bool]:
    """Split compile-phase output from execution-phase stdout using per-run marker.

    Returns (marker_found, compile_output, run_stdout, run_stderr, truncated).
    """
    marker_bytes = f"\n{marker}\n".encode("ascii")
    idx = raw_stdout.find(marker_bytes)
    if idx == -1:
        # Handle edge case where marker appears without leading newline.
        alt_marker = f"{marker}\n".encode("ascii")
        if raw_stdout.startswith(alt_marker):
            idx = 0
            after_marker = raw_stdout[len(alt_marker) :]
        else:
            combined_compile = (raw_stderr + raw_stdout)[:max_compile_output_bytes]
            return (
                False,
                combined_compile.decode("utf-8", errors="replace"),
                "",
                "",
                len(raw_stderr) + len(raw_stdout) > max_compile_output_bytes,
            )
    else:
        after_marker = raw_stdout[idx + len(marker_bytes) :]

    truncated = len(after_marker) > max_output_bytes or len(raw_stderr) > max_output_bytes
    run_stdout = after_marker[:max_output_bytes].decode("utf-8", errors="replace")
    run_stderr = raw_stderr[:max_output_bytes].decode("utf-8", errors="replace")
    return True, "", run_stdout, run_stderr, truncated


def _read_multiplexed_stream(
    sock: Any,
    deadline: float,
    max_total_bytes: int,
) -> tuple[bytes, bytes, bool, bool]:
    """Read Docker multiplexed stdout/stderr frames with hard byte and wall-clock caps.

    Returns (stdout_bytes, stderr_bytes, timed_out, output_limit_exceeded).
    """
    raw_sock = getattr(sock, "_sock", sock)
    raw_sock.setblocking(False)

    stdout_buf = bytearray()
    stderr_buf = bytearray()
    frame_buf = bytearray()
    timed_out = False
    ole = False

    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            timed_out = True
            break

        ready, _, _ = select.select([raw_sock], [], [], min(remaining, 0.2))
        if not ready:
            continue

        chunk = raw_sock.recv(65_536)
        if not chunk:
            break
        frame_buf.extend(chunk)

        while len(frame_buf) >= 8:
            stream_type, _, payload_len = struct.unpack(">B3sI", frame_buf[:8])
            if len(frame_buf) < 8 + payload_len:
                break
            payload = frame_buf[8 : 8 + payload_len]
            del frame_buf[: 8 + payload_len]

            if stream_type == 1:
                stdout_buf.extend(payload)
            elif stream_type == 2:
                stderr_buf.extend(payload)

            if len(stdout_buf) + len(stderr_buf) > max_total_bytes:
                ole = True
                return bytes(stdout_buf), bytes(stderr_buf), False, True

    return bytes(stdout_buf), bytes(stderr_buf), timed_out, ole


def get_docker_client() -> Any:
    """Create a Docker SDK client pointing at DOCKER_HOST (docker-socket-proxy)."""
    import docker

    return docker.from_env(timeout=15)


def reap_orphan_containers(
    client_factory: Callable[[], Any] = get_docker_client,
) -> int:
    """Remove leftover sandbox containers labeled by this runner after a crash."""
    removed = 0
    try:
        client = client_factory()
        orphans = client.containers.list(all=True, filters={"label": f"{SANDBOX_LABEL}=true"})
        for container in orphans:
            try:
                container.remove(force=True)
                removed += 1
            except Exception as exc:
                logger.warning("Failed removing orphan container %s: %s", container.id, exc)
    except Exception as exc:
        logger.warning("Orphan container reap skipped: %s", exc)
    return removed


def _extract_memory_kb(container: Any) -> int:
    """Best-effort extraction of peak memory usage in KB from container stats."""
    try:
        stats = container.stats(stream=False)
        mem = stats.get("memory_stats", {})
        max_usage = mem.get("max_usage") or mem.get("usage") or 0
        return int(max_usage // 1024)
    except Exception:
        return 0


def run_single_case(
    client: Any,
    spec: LanguageSpec,
    source_code: str,
    case_id: str,
    case_stdin: str,
    limits: ExecuteLimits,
) -> tuple[bool, str, CaseExecutionResult]:
    """Execute a single test case in a fresh ephemeral container.

    Returns (is_compile_error, compile_output, case_result).
    """
    marker = f"CG_RUN_MARKER_{secrets.token_hex(16)}"
    kwargs = build_container_kwargs(spec, limits, marker)
    payload = build_stdin_payload(source_code, case_stdin)

    container = None
    sock = None
    start_time = time.monotonic()
    compile_budget = limits.compile_timeout_s if spec.compiled else 0
    total_deadline = (
        start_time + compile_budget + (limits.time_limit_ms / 1000.0) + STARTUP_GRACE_SECONDS
    )
    max_stream_bytes = limits.max_output_bytes + limits.max_compile_output_bytes + 4096

    try:
        container = client.containers.create(**kwargs)
        sock = container.attach_socket(params={"stdin": 1, "stdout": 1, "stderr": 1, "stream": 1})
        container.start()

        raw_sock = getattr(sock, "_sock", sock)
        raw_sock.sendall(payload)
        raw_sock.shutdown(1)  # Signal EOF on stdin while keeping stdout/stderr open.

        exec_started = time.monotonic()
        raw_stdout, raw_stderr, timed_out, ole = _read_multiplexed_stream(
            sock, total_deadline, max_stream_bytes
        )
        elapsed_ms = int((time.monotonic() - exec_started) * 1000)

        if timed_out:
            try:
                container.kill()
            except Exception:
                pass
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
        memory_kb = _extract_memory_kb(container)

        marker_found, compile_output, run_stdout, run_stderr, truncated = parse_stream_with_marker(
            raw_stdout,
            raw_stderr,
            marker,
            max_output_bytes=limits.max_output_bytes,
            max_compile_output_bytes=limits.max_compile_output_bytes,
        )

        if ole:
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
                        case_id=case_id,
                        status="MLE",
                        exit_code=exit_code,
                        time_ms=elapsed_ms,
                        memory_kb=memory_kb,
                    ),
                )
            if spec.compiled:
                return (
                    True,
                    compile_output or "Compilation failed.",
                    CaseExecutionResult(
                        case_id=case_id,
                        status="CE",
                        exit_code=exit_code,
                        time_ms=elapsed_ms,
                    ),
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
    except Exception as exc:
        logger.error("Sandbox execution internal error for case %s: %s", case_id, exc)
        return (
            False,
            "",
            CaseExecutionResult(
                case_id=case_id,
                status="IE",
                stderr="Execution engine internal error.",
            ),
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
                    case_id=case.case_id,
                    status="IE",
                    stderr="Sandbox daemon unavailable.",
                )
                for case in request.cases
            ],
        )

    results: list[CaseExecutionResult] = []
    for case in request.cases:
        is_ce, compile_output, case_res = run_single_case(
            client,
            spec,
            request.source_code,
            case.case_id,
            case.stdin,
            request.limits,
        )
        if is_ce:
            return ExecuteResponse(
                compile_status="CE",
                compile_output=compile_output,
                results=[case_res],
            )
        results.append(case_res)
        if request.stop_on_first_fail and case_res.status != "OK":
            break

    return ExecuteResponse(compile_status="OK", compile_output="", results=results)
