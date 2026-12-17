import pytest
from fastapi.testclient import TestClient


class _HealthyRedis:
    def ping(self) -> bool:
        return True


class _FakeRunnerResp:
    status_code = 200

    def json(self) -> dict:
        return {"status": "ok", "service": "runner"}


def test_liveness_probe(client: TestClient) -> None:
    resp = client.get("/health/live")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_readiness_health_degraded_without_redis_or_runner(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 503
    data = resp.json()
    assert data["status"] == "degraded"
    assert data["components"]["database"]["status"] == "ok"
    assert data["components"]["redis"]["status"] == "error"
    assert data["components"]["runner"]["status"] == "error"


def test_readiness_health_all_ok(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.api.health.get_redis_client", lambda: _HealthyRedis())
    monkeypatch.setattr("app.api.health.httpx.get", lambda *_args, **_kwargs: _FakeRunnerResp())

    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["components"]["database"]["status"] == "ok"
    assert data["components"]["redis"]["status"] == "ok"
    assert data["components"]["runner"]["status"] == "ok"
