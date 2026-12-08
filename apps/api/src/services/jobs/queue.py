"""One-off work that is too slow for the request that causes it.

A producer calls ``enqueue``; the tick runs the handler registered for the
job's kind. A handler may run more than once (a retry, or a function that died
after doing the work), so it must be safe to repeat.
"""

from datetime import datetime, timezone
from typing import Awaitable, Callable, Optional

from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.scheduled_jobs import Job

Handler = Callable[[AsyncSession, dict], Awaitable[object]]

#: Job kind -> what runs it.
HANDLERS: dict[str, Handler] = {}


async def enqueue(
    db: AsyncSession, kind: str, payload: dict, run_after: Optional[datetime] = None
) -> Job:
    """Record a job and commit it. ``payload`` must be JSON-serialisable and
    carry ids, never secrets or whole records."""
    now = datetime.now(timezone.utc)
    job = Job(kind=kind, payload=payload, run_after=run_after or now, created_at=now)
    db.add(job)
    await db.commit()
    return job
