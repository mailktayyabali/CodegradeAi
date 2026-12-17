import logging
import socket
import time

from app.core.logging import configure_logging
from app.db.base import utcnow
from app.db.session import get_redis_client

logger = logging.getLogger(__name__)


def run_worker_loop() -> None:
    """Main worker loop emitting periodic Redis heartbeats."""
    configure_logging()
    hostname = socket.gethostname()
    heartbeat_key = f"worker:heartbeat:{hostname}"
    logger.info("Worker started on host %s", hostname)

    while True:
        redis_client = get_redis_client()
        if redis_client is not None:
            try:
                redis_client.set(heartbeat_key, utcnow().isoformat(), ex=30)
            except Exception as exc:
                logger.warning("Worker Redis heartbeat warning: %s", exc)
        time.sleep(5)


if __name__ == "__main__":
    run_worker_loop()
