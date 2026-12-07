import time
from collections import defaultdict
from threading import Lock

from redis import Redis

from app.core.config import get_settings


class LoginAttemptLimiter:
    """Redis-backed distributed limiter with a bounded local fallback."""

    def __init__(self, *, limit: int = 10, window_seconds: int = 600) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._local: dict[str, tuple[int, float]] = defaultdict(lambda: (0, 0.0))
        self._lock = Lock()

    def _redis(self) -> Redis:
        return Redis.from_url(
            get_settings().redis_url,
            decode_responses=True,
            socket_connect_timeout=0.15,
            socket_timeout=0.15,
        )

    def increment(self, key: str) -> int:
        redis_key = f"b2b:login-rate:{key}"
        try:
            client = self._redis()
            count = int(client.incr(redis_key))
            if count == 1:
                client.expire(redis_key, self.window_seconds)
            return count
        except Exception:
            with self._lock:
                count, expires_at = self._local[key]
                now = time.monotonic()
                if now >= expires_at:
                    count = 0
                count += 1
                self._local[key] = (count, now + self.window_seconds)
                return count

    def reset(self, key: str) -> None:
        try:
            self._redis().delete(f"b2b:login-rate:{key}")
        except Exception:
            with self._lock:
                self._local.pop(key, None)


login_attempt_limiter = LoginAttemptLimiter()
