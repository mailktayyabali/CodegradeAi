import select
import struct
import time
from dataclasses import dataclass
from typing import Any

RUNTIME_FLUSH_GRACE_SECONDS = 0.15


@dataclass(frozen=True)
class StreamReadResult:
    """Multiplexed container stdout/stderr capture with post-marker runtime timing."""

    stdout: bytes
    stderr: bytes
    timed_out: bool
    ole: bool
    marker_seen: bool
    run_elapsed_ms: int


def _has_marker(stdout_buf: bytes | bytearray, marker: str) -> bool:
    if not marker:
        return False
    marker_bytes = f"\n{marker}\n".encode("ascii")
    if marker_bytes in stdout_buf:
        return True
    return stdout_buf.startswith(f"{marker}\n".encode("ascii"))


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
        alt_marker = f"{marker}\n".encode("ascii")
        if raw_stdout.startswith(alt_marker):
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


def read_multiplexed_stream(
    sock: Any,
    compile_deadline: float,
    max_total_bytes: int,
    *,
    marker: str = "",
    run_time_limit_ms: int = 2000,
) -> StreamReadResult:
    """Read Docker multiplexed stdout/stderr frames with separate compile vs run deadlines.

    Runtime timing begins ONLY after the per-run compile marker is emitted on stdout so
    compilation duration never causes false TLE verdicts on compiled languages.
    """
    raw_sock = getattr(sock, "_sock", sock)
    raw_sock.setblocking(False)

    stdout_buf = bytearray()
    stderr_buf = bytearray()
    frame_buf = bytearray()
    timed_out = False
    ole = False
    marker_seen = False
    run_started_at: float | None = None
    active_deadline = compile_deadline

    while True:
        remaining = active_deadline - time.monotonic()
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
                if not marker_seen and _has_marker(stdout_buf, marker):
                    marker_seen = True
                    run_started_at = time.monotonic()
                    active_deadline = (
                        run_started_at
                        + (run_time_limit_ms / 1000.0)
                        + RUNTIME_FLUSH_GRACE_SECONDS
                    )
            elif stream_type == 2:
                stderr_buf.extend(payload)

            if len(stdout_buf) + len(stderr_buf) > max_total_bytes:
                ole = True
                break

        if ole:
            break

    run_elapsed_ms = (
        int((time.monotonic() - run_started_at) * 1000) if run_started_at is not None else 0
    )
    return StreamReadResult(
        stdout=bytes(stdout_buf),
        stderr=bytes(stderr_buf),
        timed_out=timed_out,
        ole=ole,
        marker_seen=marker_seen,
        run_elapsed_ms=run_elapsed_ms,
    )
