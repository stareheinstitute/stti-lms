"""Who a session's roster lists, and who may mark it.

A student is listed when they were enrolled by the time the session ended and
have not been withdrawn. Staff may mark at any time. A class representative
may mark only when the class's attendance rules allow it, and only on the
session's own day in the class's time zone.
"""

from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.attendance import AttendanceRecord
from src.db.class_sessions import ClassSession
from src.db.classes import ClassEnrollment, ClassRep, TeachingClass
from src.db.users import User
from src.services.classes import access
from src.services.rules.store import effective_for_class

#: Statuses of an enrollment that still belong on a roster.
LISTED_ENROLLMENT_STATUSES = ("active", "completed")


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


async def load_session(db: AsyncSession, klass: TeachingClass, session_uuid: str, *, lock: bool = False) -> ClassSession:
    query = select(ClassSession).where(ClassSession.class_id == klass.id, ClassSession.session_uuid == session_uuid)
    session = (await db.execute(query.with_for_update() if lock else query)).scalars().first()
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


async def eligible_enrollments(db: AsyncSession, session: ClassSession) -> list[tuple[ClassEnrollment, User]]:
    rows = await db.execute(
        select(ClassEnrollment, User)
        .join(User, User.id == ClassEnrollment.user_id)
        .where(
            ClassEnrollment.class_id == session.class_id,
            col(ClassEnrollment.status).in_(LISTED_ENROLLMENT_STATUSES),
        )
        .order_by(User.last_name, User.first_name, User.id)
    )
    return [(e, u) for e, u in rows.all() if _utc(e.joined_at) <= _utc(session.ends_at)]


async def marking_source(
    db: AsyncSession, user_id: int, klass: TeachingClass, session: ClassSession, now: datetime
) -> Optional[str]:
    """"staff", "representative", or None when this person may not mark the session."""
    if await access.is_class_staff(db, user_id, klass):
        return "staff"
    rules = await effective_for_class(db, klass)
    if not rules["attendance"]["rep_can_mark"]:
        return None
    if await db.get(ClassRep, (klass.id, user_id)) is None or not await access.is_enrolled(db, user_id, klass):
        return None
    zone = ZoneInfo(rules["delivery"]["timezone"])
    if _utc(session.starts_at).astimezone(zone).date() != _utc(now).astimezone(zone).date():
        return None
    return "representative"


async def roster_of(db: AsyncSession, user_id: int, class_uuid: str, session_uuid: str, now: Optional[datetime] = None) -> dict:
    """The students to mark, with what is recorded so far, for people allowed to mark."""
    now = now or datetime.now(timezone.utc)
    klass = await access.load_class(db, class_uuid)
    session = await load_session(db, klass, session_uuid)
    source = await marking_source(db, user_id, klass, session, now)
    if source is None:
        raise HTTPException(status_code=403, detail="You cannot mark this session")
    marks = {
        r.user_id: r
        for r in (await db.execute(select(AttendanceRecord).where(AttendanceRecord.session_id == session.id))).scalars().all()
    }
    students = [
        {
            "user_id": user.id, "name": f"{user.first_name} {user.last_name}".strip() or user.username,
            "status": marks[user.id].status if user.id in marks else None,
        }
        for _, user in await eligible_enrollments(db, session)
    ]
    return {"cancelled": session.status == "cancelled", "marking_as": source, "students": students}
