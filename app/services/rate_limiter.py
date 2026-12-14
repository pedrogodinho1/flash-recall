from collections import deque
from threading import Lock
import time


class SlidingWindowLimiter:
    """Limitador em memória por janela deslizante com limpeza periódica contra crescimento ilimitado."""

    _SWEEP_THRESHOLD = 1024

    def __init__(self) -> None:
        # Armazena (fila_de_timestamps, timestamp_de_expiracao) por chave.
        self._buckets: dict[str, tuple[deque[float], float]] = {}
        self._lock = Lock()

    def _sweep_expired(self, now: float) -> None:
        expired_keys = [
            key
            for key, (bucket, expires_at) in self._buckets.items()
            if not bucket or expires_at <= now
        ]
        for key in expired_keys:
            self._buckets.pop(key, None)

    def _prune(self, key: str, now: float, window_seconds: int) -> deque[float] | None:
        entry = self._buckets.get(key)
        if entry is None:
            return None

        bucket, _expires_at = entry
        cutoff = now - window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if not bucket:
            self._buckets.pop(key, None)
            return None
        return bucket

    def is_limited(self, key: str, max_attempts: int, window_seconds: int) -> bool:
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(key, now, window_seconds)
            return bool(bucket and len(bucket) >= max_attempts)

    def record(self, key: str, window_seconds: int) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._buckets) >= self._SWEEP_THRESHOLD:
                self._sweep_expired(now)

            bucket = self._prune(key, now, window_seconds)
            if bucket is None:
                bucket = deque()
            bucket.append(now)
            self._buckets[key] = (bucket, now + window_seconds)

    def reset(self, key: str) -> None:
        with self._lock:
            self._buckets.pop(key, None)

    def clear_all(self) -> None:
        with self._lock:
            self._buckets.clear()


auth_limiter = SlidingWindowLimiter()
