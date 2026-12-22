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
# One person may not use up the shared budget alone.
DEFAULT_USER_DAILY_LIMIT = 15


class CounterStore(Protocol):
    async def increment(self, key: str) -> int: ...

    async def peek(self, key: str) -> int: ...


class MemoryCounterStore:
    """For tests and single-process use only: a serverless host has no shared memory."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = {}

    async def increment(self, key: str) -> int:
        self._counts[key] = self._counts.get(key, 0) + 1
        return self._counts[key]

    async def peek(self, key: str) -> int:
        return self._counts.get(key, 0)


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
        return await self.peek(key)

    async def peek(self, key: str) -> int:
        from sqlalchemy import select

        from src.db.ai_quota import AiCallCounter

        found = (await self._db.execute(select(AiCallCounter.calls).where(AiCallCounter.counter_key == key))).scalar_one_or_none()
        return int(found or 0)


def daily_limit_from_environment() -> int:
    """Calls a day across all free models: the administrator's saved value, else the environment, else the default."""
    from src.services.ai.llm.model_settings import active_settings

    return active_settings().daily_call_limit or int(os.environ.get("STTIHUB_AI_DAILY_LIMIT") or DEFAULT_DAILY_LIMIT)


def per_user_daily_limit() -> int:
    """Free-model calls one person may cause a day: saved value, else the environment, else the default."""
    from src.services.ai.llm.model_settings import active_settings

    return active_settings().per_user_daily_limit or int(os.environ.get("STTIHUB_AI_USER_DAILY_LIMIT") or DEFAULT_USER_DAILY_LIMIT)


class DailyQuota:
    """Counts calls per UTC day, the day OpenRouter resets its free limit."""

    def __init__(self, store: CounterStore, limit: int, clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self._store, self._limit, self._clock = store, limit, clock

    async def reserve(self) -> bool:
        """Use one call if today's budget has room; False means wait for the reset."""
        now = self._clock()
        used = await self._store.increment(f"ai-calls:{now.date().isoformat()}")
        return used <= self._limit

    async def has_room(self) -> bool:
        """Whether one more call fits today, without using it."""
        return await self._store.peek(f"ai-calls:{self._clock().date().isoformat()}") < self._limit

    def next_reset(self) -> datetime:
        now = self._clock()
        return datetime.combine(now.date() + timedelta(days=1), time.min, tzinfo=timezone.utc)


def is_free_model(model_name: str) -> bool:
    """OpenRouter's free models are the ones whose slug ends in ``:free`` plus its free router."""
    return model_name.endswith(":free") or model_name == "openrouter/free"


async def charge_free_call(
    model_name: str,
    user_id: Optional[int],
    store: CounterStore,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> None:
    """Count one call on a free model against today's shared and per-person budgets.

    Raises ``ModelRateLimitError`` (the provider's own 429 type, so every caller
    already shows the friendly "AI limit reached" message) when either budget
    is spent. Does nothing for paid models.
    """
    from pydantic_ai.exceptions import ModelRateLimitError

    if not is_free_model(model_name):
        return
    day = clock().date().isoformat()
    if await store.increment(f"ai-calls:{day}") > daily_limit_from_environment():
        raise ModelRateLimitError(model_name, "The free AI allowance for today is used up; it resets at midnight UTC.")
    if user_id and await store.increment(f"ai-calls:user:{user_id}:{day}") > per_user_daily_limit():
        raise ModelRateLimitError(model_name, "You have reached your daily AI limit; it resets at midnight UTC.")
