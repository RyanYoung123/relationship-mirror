"""In-process daily quota for Zhihu CLI invocations.

The CLI may be called at most ``limit`` times per UTC day. Counts reset on the
next UTC date and are guarded by a lock so concurrent requests cannot overshoot
the limit within one process.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from threading import Lock

__all__ = ["DailyQuota"]

DEFAULT_DAILY_QUOTA = 5000


class DailyQuota:
    def __init__(
        self,
        limit: int = DEFAULT_DAILY_QUOTA,
        *,
        today: Callable[[], date] | None = None,
    ) -> None:
        if limit <= 0:
            raise ValueError("limit must be positive")

        self._limit = limit
        self._today = today or (lambda: datetime.now(UTC).date())
        self._current_day = self._today()
        self._used = 0
        self._lock = Lock()

    @property
    def limit(self) -> int:
        return self._limit

    @property
    def used(self) -> int:
        with self._lock:
            return self._used

    def try_acquire(self) -> bool:
        with self._lock:
            today = self._today()
            if today != self._current_day:
                self._current_day = today
                self._used = 0

            if self._used >= self._limit:
                return False

            self._used += 1
            return True
