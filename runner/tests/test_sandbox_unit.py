import struct

import pytest
from fastapi.testclient import TestClient

from app.languages import LANGUAGE_SPECS
from app.main import app
from app.sandbox import (
    build_container_kwargs,
    build_stdin_payload,
    execute_batch,
    parse_stream_with_marker,
)
from app.schemas import ExecuteLimits, ExecuteRequest, TestCaseInput
from app.stream_io import StreamReadResult


def _docker_frame(stream_type: int, data: bytes) -> bytes:
    return struct.pack(">B3sI", stream_type, b"\x00\x00\x00", len(data)) + data


class FakeSocket:
    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = list(chunks)
        self.sent = bytearray()
        self.shutdown_called = False
        self.closed = False
        self._sock = self

    def setblocking(self, _flag: bool) -> None:
        pass

    def sendall(self, data: bytes) -> None:
        self.sent.extend(data)

    def shutdown(self, _how: int) -> None:
        self.shutdown_called = True

    def recv(self, _size: int) -> bytes:
        if not self._chunks:
            return b""
        return self._chunks.pop(0)

    def fileno(self) -> int:
        raise RuntimeError("fake socket has no OS fd")

    def close(self) -> None:
        self.closed = True


class FakeContainer:
    def __init__(self, exit_code: int = 0, oom_killed: bool = False) -> None:
        self.id = "fake-container-id"
        self._exit_code = exit_code
        self.attrs = {"State": {"OOMKilled": oom_killed}}
        self.started = False
        self.killed = False
        self.removed = False
        self.sock = FakeSocket([])

    def attach_socket(self, params: dict) -> FakeSocket:
        return self.sock

    def start(self) -> None:
        self.started = True

    def wait(self, timeout: int = 5) -> dict:
        return {"StatusCode": self._exit_code}

    def reload(self) -> None:
        pass

    def stats(self, stream: bool = False) -> dict:
        return {"memory_stats": {"max_usage": 12 * 1024 * 1024}}

    def kill(self) -> None:
        self.killed = True

    def remove(self, force: bool = False) -> None:
        self.removed = True


class FakeContainersAPI:
    def __init__(self, containers: list[FakeContainer]) -> None:
        self._containers = list(containers)
        self.created_kwargs: list[dict] = []

    def create(self, **kwargs) -> FakeContainer:
        self.created_kwargs.append(kwargs)
        return self._containers.pop(0)


class FakeDockerClient:
    def __init__(self, containers: list[FakeContainer]) -> None:
        self.containers = FakeContainersAPI(containers)


def test_build_container_kwargs_enforces_sandbox_controls() -> None:
    spec = LANGUAGE_SPECS["cpp"]
    limits = ExecuteLimits(time_limit_ms=1500, memory_limit_mb=128, compile_timeout_s=8)
    kwargs = build_container_kwargs(spec, limits, "CG_RUN_MARKER_abc")

    assert kwargs["network_mode"] == "none"
    assert kwargs["user"] == "10001:10001"
    assert kwargs["read_only"] is True
    assert kwargs["tmpfs"] == {
        "/workspace": "rw,exec,nosuid,nodev,size=32m,uid=10001,gid=10001,mode=0700"
    }
    assert kwargs["cap_drop"] == ["ALL"]
    assert kwargs["security_opt"] == ["no-new-privileges:true"]
    assert kwargs["pids_limit"] == 32
    assert kwargs["mem_limit"] == "128m"
    assert kwargs["memswap_limit"] == "128m"
    assert kwargs["oom_kill_disable"] is False
    assert kwargs["environment"] == {}
    assert kwargs["labels"] == {"codegrade.sandbox": "true"}


def test_java_includes_jvm_memory_overhead() -> None:
    spec = LANGUAGE_SPECS["java"]
    limits = ExecuteLimits(memory_limit_mb=256)
    kwargs = build_container_kwargs(spec, limits, "MARKER")
    assert kwargs["mem_limit"] == "384m"
    assert kwargs["pids_limit"] == 64


def test_stdin_payload_framing_handles_utf8() -> None:
    src = "print('héllo')"
    inp = "1 2\n"
    payload = build_stdin_payload(src, inp)
    first_nl = payload.index(b"\n")
    src_len = int(payload[:first_nl].decode("ascii"))
    src_bytes = src.encode("utf-8")
    assert src_len == len(src_bytes)
    after_src = payload[first_nl + 1 + src_len :]
    assert payload[first_nl + 1 : first_nl + 1 + src_len] == src_bytes
    second_nl = after_src.index(b"\n")
    in_len = int(after_src[:second_nl].decode("ascii"))
    assert in_len == len(inp.encode("utf-8"))
    assert after_src[second_nl + 1 : second_nl + 1 + in_len] == b"1 2\n"


def test_parse_stream_with_marker_splits_and_caps_output() -> None:
    marker = "CG_RUN_MARKER_test"
    found, comp, out, err, trunc = parse_stream_with_marker(
        f"\n{marker}\n42\n".encode(),
        b"",
        marker,
        max_output_bytes=1024,
        max_compile_output_bytes=1024,
    )
    assert found is True
    assert comp == ""
    assert out == "42\n"
    assert err == ""
    assert trunc is False

    # Missing marker returns compile error output
    found2, comp2, out2, _, _ = parse_stream_with_marker(
        b"",
        b"error: expected ';'",
        marker,
        max_output_bytes=1024,
        max_compile_output_bytes=1024,
    )
    assert found2 is False
    assert "expected ';'" in comp2
    assert out2 == ""


def test_execute_batch_handles_ok_ce_mle_and_always_removes_container(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    c1 = FakeContainer(exit_code=0)
    fake_client = FakeDockerClient([c1])

    def _fake_read(sock, _deadline, _cap, **_kwargs):
        marker = fake_client.containers.created_kwargs[-1]["command"][1]
        return StreamReadResult(
            stdout=f"\n{marker}\nhello\n".encode(),
            stderr=b"",
            timed_out=False,
            ole=False,
            marker_seen=True,
            run_elapsed_ms=12,
        )

    monkeypatch.setattr("app.sandbox._read_multiplexed_stream", _fake_read)

    req = ExecuteRequest(
        language="python",
        source_code="print('hello')",
        cases=[TestCaseInput(case_id="c1", stdin="")],
    )
    resp = execute_batch(req, client_factory=lambda: fake_client)
    assert resp.compile_status == "OK"
    assert len(resp.results) == 1
    assert resp.results[0].status == "OK"
    assert resp.results[0].stdout == "hello\n"
    assert c1.killed is True
    assert c1.removed is True

    # Compile error short-circuits remaining cases
    c2 = FakeContainer(exit_code=1)
    fake_client2 = FakeDockerClient([c2])
    monkeypatch.setattr(
        "app.sandbox._read_multiplexed_stream",
        lambda _s, _d, _c, **_kw: StreamReadResult(
            stdout=b"",
            stderr=b"main.cpp:1: error",
            timed_out=False,
            ole=False,
            marker_seen=False,
            run_elapsed_ms=0,
        ),
    )
    req_ce = ExecuteRequest(
        language="cpp",
        source_code="int main( {",
        cases=[TestCaseInput(case_id="c1"), TestCaseInput(case_id="c2")],
    )
    resp_ce = execute_batch(req_ce, client_factory=lambda: fake_client2)
    assert resp_ce.compile_status == "CE"
    assert "main.cpp:1: error" in resp_ce.compile_output
    assert len(resp_ce.results) == 1
    assert c2.removed is True

    # OOMKilled maps cleanly to MLE
    c3 = FakeContainer(exit_code=137, oom_killed=True)
    fake_client3 = FakeDockerClient([c3])

    def _fake_read_mle(sock, _deadline, _cap, **_kwargs):
        marker = fake_client3.containers.created_kwargs[-1]["command"][1]
        return StreamReadResult(
            stdout=f"\n{marker}\n".encode(),
            stderr=b"",
            timed_out=False,
            ole=False,
            marker_seen=True,
            run_elapsed_ms=30,
        )

    monkeypatch.setattr("app.sandbox._read_multiplexed_stream", _fake_read_mle)
    resp_mle = execute_batch(req, client_factory=lambda: fake_client3)
    assert resp_mle.results[0].status == "MLE"
    assert c3.removed is True


def test_execute_endpoint_requires_internal_token_when_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RUNNER_INTERNAL_TOKEN", "super-secret-runner-token")
    client = TestClient(app)

    payload = {
        "language": "python",
        "source_code": "print(1)",
        "cases": [{"case_id": "1", "stdin": ""}],
    }
    assert client.post("/execute", json=payload).status_code == 401
    assert (
        client.post("/execute", json=payload, headers={"X-Runner-Token": "wrong"}).status_code
        == 401
    )

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("RUNNER_INTERNAL_TOKEN", "")
    assert client.post("/execute", json=payload).status_code == 503


def test_execute_endpoint_rejects_invalid_language_or_oversized_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("RUNNER_INTERNAL_TOKEN", raising=False)
    monkeypatch.setenv("APP_ENV", "development")
    client = TestClient(app)

    bad_lang = client.post(
        "/execute",
        json={"language": "bash", "source_code": "id", "cases": [{"case_id": "1"}]},
    )
    assert bad_lang.status_code == 422

    too_big = client.post(
        "/execute",
        json={"language": "python", "source_code": "a" * 70_000, "cases": [{"case_id": "1"}]},
    )
    assert too_big.status_code == 422


def test_compile_time_does_not_cause_false_tle(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fast post-marker runtime must pass even if compilation took longer than time_limit_ms."""
    c_ok = FakeContainer(exit_code=0)
    fake_client = FakeDockerClient([c_ok])

    def _slow_compile_fast_run(_sock, _deadline, _cap, **_kwargs):
        marker = fake_client.containers.created_kwargs[-1]["command"][1]
        return StreamReadResult(
            stdout=f"\n{marker}\n42\n".encode(),
            stderr=b"",
            timed_out=False,
            ole=False,
            marker_seen=True,
            run_elapsed_ms=15,
        )

    monkeypatch.setattr("app.sandbox._read_multiplexed_stream", _slow_compile_fast_run)
    req = ExecuteRequest(
        language="cpp",
        source_code="int main(){return 0;}",
        cases=[TestCaseInput(case_id="c1", stdin="")],
        limits=ExecuteLimits(time_limit_ms=500, memory_limit_mb=256),
    )
    resp = execute_batch(req, client_factory=lambda: fake_client)
    assert resp.compile_status == "OK"
    assert resp.results[0].status == "OK"
    assert resp.results[0].time_ms == 15
    assert c_ok.removed is True

    # Timeout before marker emission on compiled language -> CE (compile timeout), not runtime TLE
    c_timeout = FakeContainer(exit_code=137)
    fake_client_timeout = FakeDockerClient([c_timeout])
    monkeypatch.setattr(
        "app.sandbox._read_multiplexed_stream",
        lambda _s, _d, _c, **_kw: StreamReadResult(
            stdout=b"",
            stderr=b"",
            timed_out=True,
            ole=False,
            marker_seen=False,
            run_elapsed_ms=0,
        ),
    )
    resp_ce = execute_batch(req, client_factory=lambda: fake_client_timeout)
    assert resp_ce.compile_status == "CE"
    assert "timed out" in resp_ce.compile_output.lower()
    assert c_timeout.removed is True

