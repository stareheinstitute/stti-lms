"""Automatic marking, for classes whose rules switch ``auto_mark`` on.

Some time after a session ends, every student on its roster that nobody has
marked is recorded present, with source "automatic". Anything staff or a
representative already recorded is left alone, and either can change an
automatic mark afterwards. Sessions are looked at for a week after they end,
so a missed run catches up without rewriting old terms.
"""

from datetime import datetime, timedelta, timezone

from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.attendance import AttendanceRecord
from src.db.class_sessions import ClassSession
from src.db.classes import TeachingClass
from src.services.attendance import marking, roster
from src.services.rules.store import effective_for_class

LOOK_BACK = timedelta(days=7)
#: Minutes after the end of a session before it is marked, so late staff edits win.
GRACE = timedelta(minutes=30)


async def run_once(db: AsyncSession, now: datetime | None = None) -> int:
    """Mark due sessions; returns how many students were marked."""
    now = now or datetime.now(timezone.utc)
    due = (await db.execute(
        select(ClassSession).where(
            ClassSession.status == "scheduled",
            ClassSession.counts_for_attendance.is_(True),
            ClassSession.ends_at <= now - GRACE,
            ClassSession.ends_at >= now - LOOK_BACK,
        )
    )).scalars().all()
    wanted: dict[int, bool] = {}
    total = 0
    for session in due:
        klass = await db.get(TeachingClass, session.class_id)
        if klass.id not in wanted:
            wanted[klass.id] = (await effective_for_class(db, klass))["attendance"]["auto_mark"]
        if wanted[klass.id]:
            total += await _mark_unmarked(db, klass, session, now)
    return total


async def _mark_unmarked(db: AsyncSession, klass: TeachingClass, session: ClassSession, now: datetime) -> int:
    recorded = set((await db.execute(
        select(AttendanceRecord.user_id).where(AttendanceRecord.session_id == session.id)
    )).scalars().all())
    entries = [
        {"user_id": user.id, "status": "present"}
        for _, user in await roster.eligible_enrollments(db, session)
        if user.id not in recorded
    ]
    if not entries:
        return 0
    return await marking.mark_session(
        db, 0, klass.class_uuid, session.session_uuid, entries, source="automatic", now=now
    )
