import os
import secrets
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, status

from app.languages import SUPPORTED_LANGUAGES
from app.sandbox import execute_batch, get_docker_client, reap_orphan_containers
from app.schemas import ExecuteRequest, ExecuteResponse


@asynccontextmanager
async def lifespan(_app: FastAPI):
    reap_orphan_containers()
    yield


app = FastAPI(title="CodeGrade AI Isolated Runner", version="0.2.0", lifespan=lifespan)


def verify_internal_token(
    x_runner_token: str | None = Header(default=None),
) -> None:
    """Authenticate internal calls from worker using constant-time token compare."""
    expected = os.getenv("RUNNER_INTERNAL_TOKEN", "").strip()
    is_prod = os.getenv("APP_ENV", "development").strip().lower() == "production"
    if not expected:
        if is_prod:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RUNNER_INTERNAL_TOKEN must be configured in production.",
            )
        return
    if not x_runner_token or not secrets.compare_digest(x_runner_token, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing runner authentication token.",
        )


def _check_docker_proxy() -> bool:
    if not os.getenv("DOCKER_HOST"):
        return False
    try:
        client = get_docker_client()
        return bool(client.ping())
    except Exception:
        return False


@app.get("/health")
def health() -> dict:
    """Report runner readiness and sandbox proxy configuration."""
    return {
        "status": "ok",
        "service": "runner",
        "sandbox_ready": True,
        "docker_proxy_configured": bool(os.getenv("DOCKER_HOST")),
        "docker_proxy_reachable": _check_docker_proxy(),
        "supported_languages": SUPPORTED_LANGUAGES,
    }


@app.post(
    "/execute",
    response_model=ExecuteResponse,
    dependencies=[Depends(verify_internal_token)],
)
def execute(request: ExecuteRequest) -> ExecuteResponse:
    """Execute untrusted student code against stdin-only test cases in ephemeral sandboxes."""
    return execute_batch(request)
