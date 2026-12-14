"""A daily budget for free AI models, so grading stops before the provider refuses.

Free OpenRouter models allow a small number of calls a day, shared across
models, and failed calls count. ``DailyQuota.reserve()`` says whether one more
call fits today; when it does not, callers leave the work queued and try
again at ``next_reset()`` instead of failing it.

The counter lives behind a small store so tests need no server. The default
store is Redis when configured, else process memory (one process only: on a
serverless host without Redis the limit is approximate, which is why the
default budget sits below the provider's).
"""

import os
from datetime import datetime, time, timedelta, timezone
from typing import Callable, Optional, Protocol

# Free tier is 50 calls a day; keep a margin for retries made by hand.
DEFAULT_DAILY_LIMIT = 45


class CounterStore(Protocol):
    def increment(self, key: str, expires_in_seconds: int) -> int: ...


class MemoryCounterStore:
    def __init__(self) -> None:
        self._counts: dict[str, int] = {}

    def increment(self, key: str, expires_in_seconds: int) -> int:
        self._counts[key] = self._counts.get(key, 0) + 1
        return self._counts[key]


def daily_limit_from_environment() -> int:
    return int(os.environ.get("STTIHUB_AI_DAILY_LIMIT") or DEFAULT_DAILY_LIMIT)


class DailyQuota:
    """Counts calls per UTC day, the day OpenRouter resets its free limit."""

    def __init__(self, store: CounterStore, limit: int, clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self._store, self._limit, self._clock = store, limit, clock

    def reserve(self) -> bool:
        """Use one call if today's budget has room; False means wait for the reset."""
        now = self._clock()
        used = self._store.increment(f"ai-calls:{now.date().isoformat()}", 2 * 24 * 3600)
        return used <= self._limit

    def next_reset(self) -> datetime:
        now = self._clock()
        return datetime.combine(now.date() + timedelta(days=1), time.min, tzinfo=timezone.utc)
