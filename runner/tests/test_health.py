from fastapi.testclient import TestClient

from app.main import app


def test_runner_health() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "runner"
    assert payload["sandbox_ready"] is True
    assert isinstance(payload["docker_proxy_configured"], bool)
    assert set(payload["supported_languages"]) == {"python", "c", "cpp", "java", "javascript"}
