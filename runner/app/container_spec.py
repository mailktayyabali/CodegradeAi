import logging
from collections.abc import Callable
from typing import Any

from app.languages import LanguageSpec
from app.schemas import ExecuteLimits

logger = logging.getLogger(__name__)

SANDBOX_LABEL = "codegrade.sandbox"
SANDBOX_UID_GID = "10001:10001"
TMPFS_SPEC = {"/workspace": "rw,exec,nosuid,nodev,size=32m,uid=10001,gid=10001,mode=0700"}
NANO_CPUS = 1_000_000_000
STARTUP_GRACE_SECONDS = 3.0


def build_stdin_payload(source_code: str, case_stdin: str) -> bytes:
    """Frame length-prefixed source bytes and test stdin bytes for run.sh (proxy-safe)."""
    src_bytes = source_code.encode("utf-8")
    in_bytes = case_stdin.encode("utf-8")
    return (
        f"{len(src_bytes)}\n".encode("ascii")
        + src_bytes
        + f"{len(in_bytes)}\n".encode("ascii")
        + in_bytes
    )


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


def extract_memory_kb(container: Any) -> int:
    """Best-effort extraction of peak memory usage in KB from container stats."""
    try:
        stats = container.stats(stream=False)
        mem = stats.get("memory_stats", {})
        max_usage = mem.get("max_usage") or mem.get("usage") or 0
        return int(max_usage // 1024)
    except Exception:
        return 0
