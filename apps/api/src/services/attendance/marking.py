"""Marking a whole session's attendance in one step.

``mark_session`` validates every entry first and writes only if all are
acceptable, in one transaction, so a roster is saved completely or not at all.
The session row is locked while saving: two people saving together are applied
one after the other, the later write stands for each student, and the history
table keeps both.
"""

from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.attendance import ATTENDANCE_STATUSES, AttendanceChange, AttendanceRecord
from src.services.attendance import roster
from src.services.classes import access


def _refuse(detail: str, status: int = 422):
    raise HTTPException(status_code=status, detail=detail)


def _checked_entries(entries: list[dict]) -> dict[int, str]:
    if not entries:
        _refuse("Mark at least one student")
    marks: dict[int, str] = {}
    for entry in entries:
        if entry["status"] not in ATTENDANCE_STATUSES:
            _refuse(f"Status must be one of {', '.join(ATTENDANCE_STATUSES)}")
        if entry["user_id"] in marks:
            _refuse("A student appears twice in the list")
        marks[entry["user_id"]] = entry["status"]
    return marks


async def mark_session(
    db: AsyncSession,
    user_id: int,
    class_uuid: str,
    session_uuid: str,
    entries: list[dict],
    *,
    source: Optional[str] = None,
    now: Optional[datetime] = None,
) -> int:
    """Record ``entries`` (``{"user_id", "status"}``) for one session; returns how many.

    Staff may mark any time; a representative only on the session's day when
    the class rules allow it; anyone else gets 403. Cancelled sessions refuse
    marks (409) and so do students not on the roster (422). ``source`` is for
    the system's own callers ("automatic", "imported"), which skip the
    who-may-mark check.
    """
    now = now or datetime.now(timezone.utc)
    marks = _checked_entries(entries)
    klass = await access.load_class(db, class_uuid)
    session = await roster.load_session(db, klass, session_uuid, lock=True)
    actor_source = source or await roster.marking_source(db, user_id, klass, session, now)
    if actor_source is None:
        _refuse("You cannot mark this session", 403)
    if session.status == "cancelled":
        _refuse("A cancelled session cannot be marked", 409)
    listed = {user.id for _, user in await roster.eligible_enrollments(db, session)}
    if not set(marks) <= listed:
        _refuse("Only students who were in the class at that session can be marked")
    # Everything is checked; from here a failure must leave nothing behind.
    try:
        await _write(db, session, marks, actor_source, None if source else user_id, now)
        await db.commit()
    except BaseException:
        await db.rollback()
        raise
    from src.services.analytics.dashboard_cache import invalidate_dashboards
    from src.services.audit.org_log import record_event

    invalidate_dashboards(klass.org_id)
    record_event(
        None, action="attendance.marked", org_id=klass.org_id, actor=None if source else user_id, via=source,
        target_type="class_session", target_id=session_uuid, target_name=klass.name,
        details={"class_uuid": class_uuid, "students": len(marks), "source": actor_source},
    )
    # Attendance can complete someone's graduation rules; the queue re-checks them shortly.
    from src.services.classes.completion import queue_class_check

    await queue_class_check(db, klass, list(marks))
    return len(marks)


async def _write(db: AsyncSession, session, marks: dict[int, str], source: str, actor_id: Optional[int], now: datetime) -> None:
    current = {
        r.user_id: r
        for r in (await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.session_id == session.id, col(AttendanceRecord.user_id).in_(list(marks))
            )
        )).scalars().all()
    }
    for student_id, status in marks.items():
        record = current.get(student_id) or AttendanceRecord(org_id=session.org_id, session_id=session.id, user_id=student_id)
        record.status, record.source, record.marked_by, record.marked_at = status, source, actor_id, now
        db.add(record)
        db.add(AttendanceChange(
            org_id=session.org_id, session_id=session.id, user_id=student_id, status=status,
            marked_by=actor_id, source=source, marked_at=now,
        ))
    session.has_attendance = True
    db.add(session)
