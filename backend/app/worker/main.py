import logging
import socket
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import and_, or_, select

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.base import utcnow
from app.db.session import SessionLocal, get_redis_client
from app.models.email_log import EmailLog
from app.models.enums import EmailStatus, SubmissionStatus
from app.models.submission import Submission
from app.services.email_service import EMAIL_QUEUE_KEY, process_email_job
from app.services.judge_worker import (
    JUDGE_QUEUE_KEY,
    load_cases_for_submission,
    process_submission_from_db,
    reap_stuck_jobs,
    sweep_pending_submissions,
)

logger = logging.getLogger(__name__)


def sweep_pending_emails(limit: int = 25) -> int:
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
            .order_by(EmailLog.created_at.asc())
            .limit(limit)
        )
        ids = db.scalars(stmt).all()
        for email_id in ids:
            try:
                process_email_job(db, email_id)
                processed += 1
            except Exception as exc:
                logger.error("Failed processing email job %s: %s", email_id, exc)
    return processed


def sweep_pending_judge_jobs(limit: int = 20) -> int:
    """Fallback DB sweep for due QUEUED or retryable submissions."""
    with SessionLocal() as db:
        return sweep_pending_submissions(db, load_cases_for_submission, limit=limit)


def _list_due_submission_ids(limit: int) -> list[uuid.UUID]:
    now = utcnow()
    with SessionLocal() as db:
        stmt = (
            select(Submission.id)
            .where(
                and_(
                    Submission.status == SubmissionStatus.QUEUED,
                    or_(
                        Submission.next_retry_at.is_(None),
                        Submission.next_retry_at <= now,
                    ),
                )
            )
            .order_by(Submission.created_at.asc())
            .limit(limit)
        )
        return list(db.scalars(stmt).all())


def _run_judge_task(submission_id: uuid.UUID, sem: threading.BoundedSemaphore) -> None:
    try:
        with SessionLocal() as db:
            process_submission_from_db(db, submission_id)
    except Exception as exc:
        logger.error("Judge task failed for submission %s: %s", submission_id, exc)
    finally:
        sem.release()


def _dispatch_due_judge_jobs(
    executor: ThreadPoolExecutor,
    sem: threading.BoundedSemaphore,
    max_workers: int,
) -> int:
    """Dispatch due QUEUED submissions up to available concurrency slots."""
    due_ids = _list_due_submission_ids(max_workers)
    dispatched = 0
    for sub_id in due_ids:
        if not sem.acquire(blocking=False):
            break
        try:
            executor.submit(_run_judge_task, sub_id, sem)
            dispatched += 1
        except Exception:
            sem.release()
            raise
    return dispatched


def run_worker_loop() -> None:
    """Main worker loop: heartbeats, concurrent judge pool, email queue, sweeps, and reaper."""
    configure_logging()
    settings = get_settings()
    hostname = socket.gethostname()
    heartbeat_key = f"worker:heartbeat:{hostname}"
    max_workers = max(1, settings.worker_concurrency)
    sem = threading.BoundedSemaphore(max_workers)
    last_sweep = 0.0
    last_reap = 0.0
    logger.info("Worker started on host %s (concurrency=%s)", hostname, max_workers)

    with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="judge-worker") as executor:
        while True:
            redis_client = get_redis_client()
            if redis_client is not None:
                try:
                    redis_client.set(heartbeat_key, utcnow().isoformat(), ex=30)
                    has_judge_slot = sem.acquire(blocking=False)
                    if has_judge_slot:
                        item = redis_client.blpop([JUDGE_QUEUE_KEY, EMAIL_QUEUE_KEY], timeout=3)
                        if item is None:
                            sem.release()
                        else:
                            queue_name, raw_id = item
                            if str(queue_name) == JUDGE_QUEUE_KEY:
                                try:
                                    submission_id = uuid.UUID(str(raw_id))
                                except ValueError:
                                    sem.release()
                                    logger.warning(
                                        "Ignoring malformed judge job ID in Redis: %r", raw_id
                                    )
                                else:
                                    executor.submit(_run_judge_task, submission_id, sem)
                            else:
                                sem.release()
                                try:
                                    email_id = uuid.UUID(str(raw_id))
                                except ValueError:
                                    logger.warning(
                                        "Ignoring malformed email job ID in Redis: %r", raw_id
                                    )
                                else:
                                    with SessionLocal() as db:
                                        process_email_job(db, email_id)
                    else:
                        item = redis_client.blpop(EMAIL_QUEUE_KEY, timeout=1)
                        if item is not None:
                            _, raw_id = item
                            try:
                                email_id = uuid.UUID(str(raw_id))
                            except ValueError:
                                logger.warning(
                                    "Ignoring malformed email job ID in Redis: %r", raw_id
                                )
                            else:
                                with SessionLocal() as db:
                                    process_email_job(db, email_id)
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
                try:
                    _dispatch_due_judge_jobs(executor, sem, max_workers)
                except Exception as exc:
                    logger.error("Judge DB sweep failed: %s", exc)
                last_sweep = now_mono

            if now_mono - last_reap >= 30.0:
                try:
                    with SessionLocal() as db:
                        recovered = reap_stuck_jobs(db)
                        if recovered:
                            logger.warning("Reaped %s stuck RUNNING judge job(s)", recovered)
                except Exception as exc:
                    logger.error("Stuck-job reaper failed: %s", exc)
                last_reap = now_mono


if __name__ == "__main__":
    run_worker_loop()
