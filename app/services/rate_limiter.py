from collections import deque
from threading import Lock
import time


class SlidingWindowLimiter:
    """Limitador em memória por janela deslizante com varredura periódica e teto rígido de chaves."""

    _SWEEP_THRESHOLD = 1024
    _SWEEP_INTERVAL_SECONDS = 30.0
    _MAX_BUCKETS = 10000

    def __init__(self) -> None:
        # Armazena (fila_de_timestamps, timestamp_de_expiracao) por chave.
        self._buckets: dict[str, tuple[deque[float], float]] = {}
        self._lock = Lock()
        self._next_sweep_at = 0.0

    def _sweep_expired(self, now: float) -> None:
        expired_keys = [
            key
            for key, (bucket, expires_at) in self._buckets.items()
            if not bucket or expires_at <= now
        ]
        for key in expired_keys:
            self._buckets.pop(key, None)
        self._next_sweep_at = now + self._SWEEP_INTERVAL_SECONDS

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
            if len(self._buckets) >= self._SWEEP_THRESHOLD and now >= self._next_sweep_at:
                self._sweep_expired(now)

            bucket = self._prune(key, now, window_seconds)
            if bucket is None:
                if len(self._buckets) >= self._MAX_BUCKETS:
                    self._sweep_expired(now)
                    while len(self._buckets) >= self._MAX_BUCKETS:
                        oldest_key = next(iter(self._buckets))
                        self._buckets.pop(oldest_key, None)
                bucket = deque()
            bucket.append(now)
            self._buckets[key] = (bucket, now + window_seconds)

    def reset(self, key: str) -> None:
        with self._lock:
            self._buckets.pop(key, None)

    def clear_all(self) -> None:
        with self._lock:
            self._buckets.clear()
            self._next_sweep_at = 0.0


auth_limiter = SlidingWindowLimiter()
