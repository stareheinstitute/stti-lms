"""One-off work that is too slow for the request that causes it.

A producer calls ``enqueue`` (or ``enqueue_soon`` from code with no session);
the tick runs the handler for the job's kind. A handler may run more than once
(a retry, or a function that died after doing the work), so it must be safe to
repeat.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Awaitable, Callable, Optional

from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.background import finish_with_request
from src.db.scheduled_jobs import Job

logger = logging.getLogger(__name__)

Handler = Callable[[AsyncSession, dict], Awaitable[object]]

_pending: set[asyncio.Task] = set()


async def _webhook_delivery(db: AsyncSession, payload: dict):
    from src.services.webhooks.dispatch import _deliver_webhooks

    await _deliver_webhooks(
        payload["event_name"], payload["org_id"], payload["data"], payload["webhook_ids"]
    )


async def _ai_grading(db: AsyncSession, payload: dict):
    from src.services.courses.activities.assignment_ai_grading import run_auto_ai_grading

    await run_auto_ai_grading(payload["assignment_id"], payload["user_id"], db)


async def _repository_grading(db: AsyncSession, payload: dict):
    from src.services.ai.grading.queue import run_repository_grading

    await run_repository_grading(db, payload)


async def _video_chapters(db: AsyncSession, payload: dict):
    from src.services.utils.chapter_jobs import generate_activity_chapters

    await generate_activity_chapters(payload["activity_uuid"], force=True)


async def _meeting_sync(db: AsyncSession, payload: dict):
    from src.services.meetings.service import run_meeting_sync

    await run_meeting_sync(db, payload)


async def _meeting_cancel(db: AsyncSession, payload: dict):
    from src.services.meetings.service import run_meeting_cancel

    await run_meeting_cancel(db, payload)


async def _graduation_check(db: AsyncSession, payload: dict):
    from src.services.classes.completion import run_graduation_check

    await run_graduation_check(db, payload)


#: Job kind -> what runs it.
HANDLERS: dict[str, Handler] = {
    "webhook_delivery": _webhook_delivery,
    "ai_grading": _ai_grading,
    "repository_grading": _repository_grading,
    "video_chapters": _video_chapters,
    "meeting_sync": _meeting_sync,
    "meeting_cancel": _meeting_cancel,
    "graduation_check": _graduation_check,
}


async def enqueue(
    db: AsyncSession, kind: str, payload: dict, run_after: Optional[datetime] = None
) -> Job:
    """Record a job and commit it. ``payload`` must be JSON-serialisable and
    must not carry secrets."""
    now = datetime.now(timezone.utc)
    job = Job(kind=kind, payload=payload, run_after=run_after or now, created_at=now)
    db.add(job)
    await db.commit()
    return job


def enqueue_soon(kind: str, payload: dict) -> None:
    """``enqueue`` on a session of its own, finishing with the current request.
    Never raises into the caller."""

    async def record():
        from src.core.events.database import _async_session_factory

        try:
            async with _async_session_factory() as db:
                await enqueue(db, kind, payload)
        except Exception:
            logger.exception("Could not queue a %s job", kind)

    task = asyncio.create_task(record())
    _pending.add(task)
    task.add_done_callback(_pending.discard)
    finish_with_request(task)
