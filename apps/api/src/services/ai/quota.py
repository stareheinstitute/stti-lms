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
    async def increment(self, key: str) -> int: ...


class MemoryCounterStore:
    """For tests and single-process use only: a serverless host has no shared memory."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = {}

    async def increment(self, key: str) -> int:
        self._counts[key] = self._counts.get(key, 0) + 1
        return self._counts[key]


class DatabaseCounterStore:
    """The shared counter: one row per key, raised atomically in the database."""

    def __init__(self, db) -> None:
        self._db = db

    async def increment(self, key: str) -> int:
        from sqlalchemy import select
        from sqlalchemy.dialects.postgresql import insert as pg_insert
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        from src.db.ai_quota import AiCallCounter

        insert = pg_insert if self._db.bind.dialect.name == "postgresql" else sqlite_insert
        statement = insert(AiCallCounter).values(counter_key=key, calls=1)
        statement = statement.on_conflict_do_update(
            index_elements=["counter_key"], set_={"calls": AiCallCounter.calls + 1}
        )
        await self._db.execute(statement)
        await self._db.commit()
        return (await self._db.execute(select(AiCallCounter.calls).where(AiCallCounter.counter_key == key))).scalar_one()


def daily_limit_from_environment() -> int:
    return int(os.environ.get("STTIHUB_AI_DAILY_LIMIT") or DEFAULT_DAILY_LIMIT)


class DailyQuota:
    """Counts calls per UTC day, the day OpenRouter resets its free limit."""

    def __init__(self, store: CounterStore, limit: int, clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self._store, self._limit, self._clock = store, limit, clock

    async def reserve(self) -> bool:
        """Use one call if today's budget has room; False means wait for the reset."""
        now = self._clock()
        used = await self._store.increment(f"ai-calls:{now.date().isoformat()}")
        return used <= self._limit

    def next_reset(self) -> datetime:
        now = self._clock()
        return datetime.combine(now.date() + timedelta(days=1), time.min, tzinfo=timezone.utc)
