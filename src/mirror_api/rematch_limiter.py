"""In-process rematch limiter keyed by analysis id."""

from __future__ import annotations

import time
from collections.abc import Callable
from threading import Lock

__all__ = ["RematchLimiter"]

DEFAULT_MAX_ATTEMPTS = 2
DEFAULT_TTL_SECONDS = 1800.0


class RematchLimiter:
    def __init__(
        self,
        *,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        ttl_seconds: float = DEFAULT_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_attempts = max_attempts
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._entries: dict[str, tuple[float, int]] = {}
        self._lock = Lock()

    def try_acquire(self, analysis_id: str) -> bool:
        with self._lock:
            now = self._clock()
            timestamp, attempts = self._entries.get(analysis_id, (now, 0))
            if now - timestamp >= self._ttl_seconds:
                attempts = 0
                timestamp = now
            if attempts >= self._max_attempts:
                return False
            self._entries[analysis_id] = (timestamp, attempts + 1)
            return True
