"""The single entry point for scheduled and queued work in serverless mode.

Something outside the app calls it every minute. Each call runs what is due
now, once: a job that missed several runs is not replayed. Overlapping calls
are safe, because work is claimed with a row lock and a lease before it runs.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.scheduled_jobs import Job, JobSchedule
from src.services.jobs import queue
from src.services.jobs.schedules import Schedule, active_schedules

logger = logging.getLogger(__name__)

#: No new work is claimed after this; functions are stopped at 300 seconds.
TIME_BUDGET_SECONDS = 240
#: How long a claim holds. Longer than any function can live.
LEASE = timedelta(seconds=330)
MAX_ATTEMPTS = 3
RETRY_DELAY = timedelta(minutes=5)
_ERROR_CHARS = 500


@dataclass
class TickReport:
    ran: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


class _Budget:
    def __init__(self, clock: Callable[[], float]):
        self._clock = clock
        self._deadline = clock() + TIME_BUDGET_SECONDS

    def remaining(self) -> float:
        return max(0.0, self._deadline - self._clock())


async def run_due_jobs(
    db: AsyncSession, now: Optional[datetime] = None, clock: Callable[[], float] = time.monotonic
) -> TickReport:
    """Run every recurring job and queued job that is due at ``now``, within
    the time budget. A failure is recorded and does not stop the others."""
    now = now or datetime.now(timezone.utc)
    budget = _Budget(clock)
    report = TickReport()
    await _run_schedules(db, now, budget, report)
    await _run_queue(db, now, budget, report)
    return report


def _is_after(moment: Optional[datetime], now: datetime) -> bool:
    if moment is None:
        return False
    # SQLite returns stored times without their zone; they are UTC.
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)) > now


async def _run_schedules(db: AsyncSession, now: datetime, budget: _Budget, report: TickReport) -> None:
    schedules = active_schedules()
    await _add_missing_rows(db, schedules)
    for schedule in schedules:
        if not budget.remaining():
            return
        if not await _claim_schedule(db, schedule, now):
            continue
        error = await _attempt(db, lambda: schedule.run(db, now), budget, schedule.name)
        row = await db.get(JobSchedule, schedule.name)
        row.locked_until = None
        row.last_error = error
        db.add(row)
        await db.commit()
        (report.failed if error else report.ran).append(schedule.name)


async def _add_missing_rows(db: AsyncSession, schedules: list[Schedule]) -> None:
    known = set((await db.execute(select(JobSchedule.name))).scalars().all())
    missing = [s for s in schedules if s.name not in known]
    if not missing:
        return
    db.add_all(JobSchedule(name=s.name, every_seconds=s.every_seconds) for s in missing)
    try:
        await db.commit()
    except IntegrityError:
        # Another tick added them first.
        await db.rollback()


async def _claim_schedule(db: AsyncSession, schedule: Schedule, now: datetime) -> bool:
    row = (await db.execute(
        select(JobSchedule).where(JobSchedule.name == schedule.name).with_for_update(skip_locked=True)
    )).scalars().first()
    due = row is not None and not _is_after(row.locked_until, now) and not (
        row.last_started_at is not None
        and _is_after(row.last_started_at + timedelta(seconds=schedule.every_seconds), now)
    )
    if due:
        row.every_seconds = schedule.every_seconds
        row.last_started_at = now
        row.locked_until = now + LEASE
        db.add(row)
    await db.commit()
    return due


async def _run_queue(db: AsyncSession, now: datetime, budget: _Budget, report: TickReport) -> None:
    while budget.remaining():
        job = await _claim_job(db, now)
        if job is None:
            return
        job_id, kind, payload = job.id, job.kind, dict(job.payload)
        error = await _attempt(db, lambda: _handle(db, kind, payload), budget, kind)
        row = await db.get(Job, job_id)
        row.last_error = error
        if error is None:
            row.status = "done"
        elif row.attempts >= MAX_ATTEMPTS:
            row.status = "failed"
        else:
            row.run_after = now + RETRY_DELAY
        db.add(row)
        await db.commit()
        (report.failed if error else report.ran).append(kind)


async def _claim_job(db: AsyncSession, now: datetime) -> Optional[Job]:
    while True:
        job = (await db.execute(
            select(Job)
            .where(Job.status == "pending", Job.run_after <= now)
            .order_by(Job.run_after, Job.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )).scalars().first()
        if job is None:
            await db.commit()
            return None
        # Its last attempt never reported back: the function died with it.
        if job.attempts >= MAX_ATTEMPTS:
            job.status = "failed"
            db.add(job)
            await db.commit()
            continue
        job.attempts += 1
        job.run_after = now + LEASE
        db.add(job)
        await db.commit()
        return job


async def _handle(db: AsyncSession, kind: str, payload: dict) -> None:
    handler = queue.HANDLERS.get(kind)
    if handler is None:
        raise LookupError(f"No handler for job kind {kind!r}")
    await handler(db, payload)


async def _attempt(db: AsyncSession, work, budget: _Budget, name: str) -> Optional[str]:
    """Run ``work`` in what is left of the budget. Returns why it failed."""
    try:
        await asyncio.wait_for(work(), timeout=budget.remaining())
        return None
    except Exception as exc:
        logger.exception("Job %s failed", name)
        await db.rollback()
        return f"{type(exc).__name__}: {exc}"[:_ERROR_CHARS]
