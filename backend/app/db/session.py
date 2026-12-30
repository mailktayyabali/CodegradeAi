import logging
import threading
from collections.abc import Generator

import redis
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

_redis_lock = threading.Lock()
_redis_client: redis.Redis | None = None
_redis_client_url: str | None = None


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_redis_client() -> redis.Redis | None:
    """Return a shared Redis client backed by a singleton ConnectionPool."""
    global _redis_client, _redis_client_url
    url = get_settings().redis_url
    if _redis_client is not None and _redis_client_url == url:
        return _redis_client
    with _redis_lock:
        if _redis_client is not None and _redis_client_url == url:
            return _redis_client
        try:
            client = redis.Redis.from_url(
                url,
                decode_responses=True,
                socket_connect_timeout=1.5,
                health_check_interval=30,
            )
            _redis_client = client
            _redis_client_url = url
            return client
        except Exception:
            return None


def schedule_redis_lpush(
    db: Session,
    redis_client: redis.Redis | None,
    queue_key: str,
    job_id: str,
) -> None:
    """Push a job ID to Redis ONLY after the active SQLAlchemy transaction commits.

    Prevents the classic outbox race where the worker pops a queued ID before
    PostgreSQL commits the row (and drops pushes on transaction rollback).
    Callers should invoke this after flushing or within an active transaction.
    """
    if redis_client is None:
        return

    pending = db.info.setdefault("_pending_redis_pushes", [])
    pending.append((redis_client, queue_key, job_id))

    if db.info.get("_redis_push_hooks_registered"):
        return
    db.info["_redis_push_hooks_registered"] = True

    @event.listens_for(db, "after_commit")
    def _flush_redis_pushes(session: Session) -> None:
        items = session.info.pop("_pending_redis_pushes", [])
        for client, key, value in items:
            try:
                client.lpush(key, value)
            except Exception as exc:
                logger.warning("Failed pushing job %s to Redis %s: %s", value, key, exc)

    @event.listens_for(db, "after_rollback")
    def _clear_redis_pushes(session: Session) -> None:
        session.info.pop("_pending_redis_pushes", None)
