import threading
import time
from collections import defaultdict

import redis


class RateLimiter:
    """Sliding-window rate limiter backed by Redis with in-memory fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._memory_buckets: dict[str, list[float]] = defaultdict(list)

    def check_and_increment(
        self,
        key: str,
        limit: int,
        window_seconds: int,
        redis_client: redis.Redis | None = None,
    ) -> tuple[bool, int]:
        """Return (allowed, remaining) for a rate-limit key."""
        if redis_client is not None:
            try:
                pipe = redis_client.pipeline()
                pipe.incr(key)
                pipe.ttl(key)
                count, ttl = pipe.execute()
                if ttl == -1:
                    redis_client.expire(key, window_seconds)
                allowed = int(count) <= limit
                remaining = max(0, limit - int(count))
                return allowed, remaining
            except Exception:
                pass

        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            timestamps = [t for t in self._memory_buckets[key] if t > cutoff]
            if len(timestamps) >= limit:
                self._memory_buckets[key] = timestamps
                return False, 0
            timestamps.append(now)
            self._memory_buckets[key] = timestamps
            return True, max(0, limit - len(timestamps))

    def reset_memory(self) -> None:
        """Clear in-memory rate-limit state (primarily for tests)."""
        with self._lock:
            self._memory_buckets.clear()


rate_limiter = RateLimiter()
