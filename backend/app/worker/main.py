import logging
import socket
import time
import uuid

from sqlalchemy import and_, or_

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.base import utcnow
from app.db.session import SessionLocal, get_redis_client
from app.models.email_log import EmailLog
from app.models.enums import EmailStatus
from app.services.email_service import EMAIL_QUEUE_KEY, process_email_job
from app.services.judge_worker import reap_stuck_jobs

logger = logging.getLogger(__name__)


def sweep_pending_emails(limit: int = 20) -> int:
    """Process queued or due-for-retry EmailLog records from PostgreSQL."""
    processed = 0
    now = utcnow()
    with SessionLocal() as db:
        rows = (
            db.query(EmailLog.id)
            .filter(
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
            .order_by(EmailLog.created_at.asc())
            .limit(limit)
            .all()
        )
        email_ids = [row[0] for row in rows]
        for email_id in email_ids:
            try:
                process_email_job(db, email_id)
                processed += 1
            except Exception as exc:
                logger.error("Failed processing email job %s: %s", email_id, exc)
    return processed


def _drain_redis_email_queue(redis_client) -> None:
    """Pop any immediately available email IDs from Redis without blocking."""
    while True:
        raw_id = redis_client.rpop(EMAIL_QUEUE_KEY)
        if not raw_id:
            return
        try:
            email_id = uuid.UUID(str(raw_id))
        except ValueError:
            logger.warning("Ignoring malformed email job ID in Redis: %r", raw_id)
            continue
        with SessionLocal() as db:
            try:
                process_email_job(db, email_id)
            except Exception as exc:
                logger.error("Failed processing Redis email job %s: %s", email_id, exc)


def run_worker_loop() -> None:
    """Main worker loop emitting heartbeats, draining emails, and reaping stuck judge jobs."""
    configure_logging()
    settings = get_settings()
    hostname = socket.gethostname()
    heartbeat_key = f"worker:heartbeat:{hostname}"
    last_email_sweep = 0.0
    last_reap = 0.0
    logger.info(
        "Worker started on host %s (concurrency=%s)",
        hostname,
        settings.worker_concurrency,
    )

    while True:
        redis_client = get_redis_client()
        if redis_client is not None:
            try:
                redis_client.set(heartbeat_key, utcnow().isoformat(), ex=30)
                _drain_redis_email_queue(redis_client)
            except Exception as exc:
                logger.warning("Worker Redis loop warning: %s", exc)

        now_mono = time.monotonic()
        if now_mono - last_email_sweep >= 10.0:
            try:
                sweep_pending_emails()
            except Exception as exc:
                logger.error("Email sweep failed: %s", exc)
            last_email_sweep = now_mono

        if now_mono - last_reap >= 30.0:
            try:
                with SessionLocal() as db:
                    recovered = reap_stuck_jobs(db)
                    if recovered:
                        logger.warning("Reaped %s stuck RUNNING judge job(s)", recovered)
            except Exception as exc:
                logger.error("Stuck-job reaper failed: %s", exc)
            last_reap = now_mono

        time.sleep(1)


if __name__ == "__main__":
    run_worker_loop()
