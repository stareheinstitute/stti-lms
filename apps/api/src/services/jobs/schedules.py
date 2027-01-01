"""The recurring jobs of the app: what each is called, how often it runs and
what it does. The same work the in-process loops do on a long-running server.
"""

import asyncio
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Awaitable, Callable

from sqlalchemy import inspect
from sqlmodel.ext.asyncio.session import AsyncSession


@dataclass(frozen=True)
class Schedule:
    name: str
    every_seconds: int
    run: Callable[[AsyncSession, datetime], Awaitable[object]]


async def _drip_emails(db: AsyncSession, now: datetime):
    from src.services.courses.drip_scheduler import run_once

    return await run_once(db, now)


async def _usergroup_sync(db: AsyncSession, now: datetime):
    from src.services.usergroups.scheduler import run_once

    return await run_once(db, now)


async def _unread_message_emails(db: AsyncSession, now: datetime):
    from src.services.messaging.scheduler import run_once

    return await run_once(db, now)


async def _message_reminders(db: AsyncSession, now: datetime):
    from src.services.messaging.reminders import deliver_due

    return await deliver_due(db, now)


async def _notifications(db: AsyncSession, now: datetime):
    from src.services.notifications.scheduler import run_once

    return await run_once(db, now)


async def _attendance_auto_mark(db: AsyncSession, now: datetime):
    from src.services.attendance.automatic import run_once

    return await run_once(db, now)


async def _graduation_sweep(db: AsyncSession, now: datetime):
    from src.services.classes.completion import sweep

    return await sweep(db, now)


async def _has_vector_table(db: AsyncSession) -> bool:
    """False where the database has no pgvector, so AI search has no table.
    The search jobs then do nothing rather than fail every minute."""
    connection = await db.connection()
    return await connection.run_sync(lambda sync: inspect(sync).has_table("course_embedding"))


async def _search_index_queue(db: AsyncSession, now: datetime):
    from src.services.ai.rag.queue import drain_due

    if await _has_vector_table(db):
        return await drain_due()


async def _search_index_backfill(db: AsyncSession, now: datetime):
    from src.services.ai.rag.scheduler import run_once

    if await _has_vector_table(db):
        return await run_once(db, now)


async def _content_backfill(db: AsyncSession, now: datetime):
    from src.services.backfill.scheduler import run_once

    return await run_once(db, now)


async def _landing_migration(db: AsyncSession, now: datetime):
    from src.services.landing.migrate_legacy import run

    return await run()


async def _temp_cleanup(db: AsyncSession, now: datetime):
    from src.services.courses.migration.migration_service import cleanup_old_temp_migrations

    cleanup_old_temp_migrations()


async def _upload_cleanup(db: AsyncSession, now: datetime):
    from src.services.utils.direct_upload import remove_orphan_uploads

    return await asyncio.to_thread(remove_orphan_uploads, now)


async def _audit_retention(db: AsyncSession, now: datetime):
    from src.services.audit.org_log_store import purge_expired

    return await purge_expired(db, now)


async def _support_digest(db: AsyncSession, now: datetime):
    from src.services.support.emails import send_admin_digest

    return await send_admin_digest(db, now)


def active_schedules() -> list[Schedule]:
    """The jobs to run on this installation. The environment variables that
    switch a loop off, or change its interval, do the same here."""
    from src.services.ai.rag.scheduler import interval_hours as rag_hours
    from src.services.backfill.scheduler import interval_hours as backfill_hours

    schedules = [
        # (variable that switches it off, job)
        ("STTIHUB_DRIP_EMAILS_DISABLED", Schedule("drip_emails", 3600, _drip_emails)),
        ("STTIHUB_USERGROUP_SYNC_DISABLED", Schedule("usergroup_sync", 900, _usergroup_sync)),
        ("STTIHUB_MESSAGING_EMAILS_DISABLED", Schedule("unread_message_emails", 300, _unread_message_emails)),
        ("STTIHUB_MESSAGING_EMAILS_DISABLED", Schedule("message_reminders", 60, _message_reminders)),
        ("STTIHUB_NOTIFICATIONS_SCHEDULER_DISABLED", Schedule("notifications", 900, _notifications)),
        (None, Schedule("attendance_auto_mark", 900, _attendance_auto_mark)),
        (None, Schedule("graduation_sweep", 3600, _graduation_sweep)),
        (None, Schedule("audit_retention", 86400, _audit_retention)),
        (None, Schedule("support_digest", 900, _support_digest)),
        (None, Schedule("search_index_queue", 60, _search_index_queue)),
        (None, Schedule("search_index_backfill", int(rag_hours() * 3600), _search_index_backfill)),
        (None, Schedule("content_backfill", int(backfill_hours() * 3600), _content_backfill)),
        ("STTIHUB_LANDING_MIGRATION_DISABLED", Schedule("landing_migration", 86400, _landing_migration)),
        (None, Schedule("temp_cleanup", 600, _temp_cleanup)),
        (None, Schedule("upload_cleanup", 86400, _upload_cleanup)),
    ]
    return [
        schedule
        for off_switch, schedule in schedules
        if schedule.every_seconds > 0 and not (off_switch and os.getenv(off_switch))
    ]
