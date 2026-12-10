from collections import deque
from threading import Lock
import time


class SlidingWindowLimiter:
    """Limitador simples em memória por janela deslizante para conter força bruta."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = {}
        self._lock = Lock()

    def _prune(self, key: str, now: float, window_seconds: int) -> deque[float]:
        bucket = self._buckets.get(key)
        if bucket is None:
            bucket = deque()
            self._buckets[key] = bucket

        cutoff = now - window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        return bucket

    def is_limited(self, key: str, max_attempts: int, window_seconds: int) -> bool:
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(key, now, window_seconds)
            if not bucket:
                self._buckets.pop(key, None)
                return False
            return len(bucket) >= max_attempts

    def record(self, key: str, window_seconds: int) -> None:
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(key, now, window_seconds)
            bucket.append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._buckets.pop(key, None)

    def clear_all(self) -> None:
        with self._lock:
            self._buckets.clear()


auth_limiter = SlidingWindowLimiter()
