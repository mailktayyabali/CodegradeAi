import logging
import socket
import time
import uuid

from sqlalchemy import and_, or_, select

from app.core.logging import configure_logging
from app.db.base import utcnow
from app.db.session import SessionLocal, get_redis_client
from app.models.email_log import EmailLog
from app.models.enums import EmailStatus
from app.services.email_service import EMAIL_QUEUE_KEY, process_email_job

logger = logging.getLogger(__name__)


def sweep_pending_emails() -> int:
    """Process due QUEUED or retryable FAILED email logs from PostgreSQL."""
    processed = 0
    now = utcnow()
    with SessionLocal() as db:
        stmt = (
            select(EmailLog.id)
            .where(
                or_(
                    EmailLog.status == EmailStatus.QUEUED,
                    and_(
                        EmailLog.status == EmailStatus.FAILED,
                        EmailLog.attempt_count < EmailLog.max_attempts,
                        EmailLog.next_retry_at.is_not(None),
                        EmailLog.next_retry_at <= now,
                    ),
                )
            )
            .limit(25)
        )
        ids = db.scalars(stmt).all()
        for email_id in ids:
            process_email_job(db, email_id)
            processed += 1
    return processed


def run_worker_loop() -> None:
    """Main worker loop: heartbeats, Redis email pop, and periodic DB sweep."""
    configure_logging()
    hostname = socket.gethostname()
    heartbeat_key = f"worker:heartbeat:{hostname}"
    logger.info("Worker started on host %s", hostname)

    last_sweep = 0.0
    while True:
        redis_client = get_redis_client()
        if redis_client is not None:
            try:
                redis_client.set(heartbeat_key, utcnow().isoformat(), ex=30)
                item = redis_client.blpop(EMAIL_QUEUE_KEY, timeout=5)
                if item is not None:
                    _, raw_id = item
                    with SessionLocal() as db:
                        process_email_job(db, uuid.UUID(raw_id))
            except Exception as exc:
                logger.warning("Worker Redis loop warning: %s", exc)
                time.sleep(2)
        else:
            time.sleep(5)

        now_mono = time.monotonic()
        if now_mono - last_sweep >= 10.0:
            try:
                sweep_pending_emails()
            except Exception as exc:
                logger.error("Email DB sweep failed: %s", exc)
            last_sweep = now_mono


if __name__ == "__main__":
    run_worker_loop()
