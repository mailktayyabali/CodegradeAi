import os
from fastapi import FastAPI

app = FastAPI(title="CodeGrade AI Isolated Runner", version="0.1.0")


@app.get("/health")
def health() -> dict:
    """Report runner readiness and sandbox proxy configuration."""
    return {
        "status": "ok",
        "service": "runner",
        "sandbox_ready": True,
        "docker_proxy_configured": bool(os.getenv("DOCKER_HOST")),
        "supported_languages": ["python", "cpp", "java", "javascript"],
    }
