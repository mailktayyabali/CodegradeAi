import pytest

from app.core.config import get_settings
from app.services.runner_client import call_runner


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict, text: str = "") -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self) -> dict:
        return self._payload


def test_call_runner_sends_token_and_never_expected_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RUNNER_INTERNAL_TOKEN", "runner-secret-xyz")
    get_settings.cache_clear()

    captured: dict = {}

    def _fake_post(url: str, *, json: dict, headers: dict, timeout: float):
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        captured["timeout"] = timeout
        return _FakeResponse(
            200,
            {"compile_status": "OK", "results": [{"case_id": "c1", "status": "OK", "stdout": "4"}]},
        )

    monkeypatch.setattr("app.services.runner_client.httpx.post", _fake_post)

    res = call_runner(
        language="python",
        source_code="print(4)",
        cases=[{"case_id": "c1", "stdin": "2\n", "expected_output": "SECRET_EXPECTED_991"}],
    )
    assert res["compile_status"] == "OK"
    assert captured["headers"]["X-Runner-Token"] == "runner-secret-xyz"
    assert "SECRET_EXPECTED_991" not in str(captured["json"])
    assert set(captured["json"]["cases"][0].keys()) == {"case_id", "stdin"}
    get_settings.cache_clear()


def test_call_runner_falls_back_to_ie_on_http_error_or_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.services.runner_client.httpx.post",
        lambda *_a, **_kw: _FakeResponse(503, {}, text="overloaded"),
    )
    res_http = call_runner(
        language="python",
        source_code="print(1)",
        cases=[{"case_id": "c1", "stdin": ""}],
    )
    assert res_http["compile_status"] == "IE"
    assert res_http["results"][0]["status"] == "IE"

    def _boom(*_a, **_kw):
        raise ConnectionError("refused")

    monkeypatch.setattr("app.services.runner_client.httpx.post", _boom)
    res_exc = call_runner(
        language="python",
        source_code="print(1)",
        cases=[{"case_id": "c1", "stdin": ""}],
    )
    assert res_exc["compile_status"] == "IE"
    assert "unreachable" in res_exc["compile_output"].lower()
