"""Each student's attendance standing in a class, for screens, reports and graduation.

Loads the facts and hands them to ``attendance_summary``; no rate is computed
here. Students are read in pages so a large class never loads whole.
"""

from datetime import datetime, timedelta, timezone
from typing import AsyncIterator, Optional

from fastapi import HTTPException
from sqlmodel import col, func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.attendance import AttendanceRecord
from src.db.class_sessions import ClassSession
from src.db.classes import ClassEnrollment, TeachingClass
from src.db.users import User
from src.services.attendance.roster import LISTED_ENROLLMENT_STATUSES, _utc, marking_source
from src.services.attendance.summary import AttendanceRules, AttendanceSummary, SessionFact, attendance_summary, judge_mark
from src.services.classes import access
from src.services.rules.store import effective_for_class

PAGE_SIZE = 100


async def _session_rows(db: AsyncSession, klass: TeachingClass) -> list[ClassSession]:
    rows = await db.execute(select(ClassSession).where(ClassSession.class_id == klass.id).order_by(ClassSession.starts_at))
    return list(rows.scalars().all())


def _fact(session: ClassSession) -> SessionFact:
    return SessionFact(
        session.id, _utc(session.starts_at), _utc(session.ends_at), session.status == "cancelled",
        session.counts_for_attendance,
    )


async def _rules_of(db: AsyncSession, klass: TeachingClass) -> AttendanceRules:
    return AttendanceRules.from_settings((await effective_for_class(db, klass))["attendance"])


def _entry(user: User, enrollment: ClassEnrollment, marks: dict[int, str], facts, rules, now) -> dict:
    summary: AttendanceSummary = attendance_summary(
        marks, facts, rules, joined_at=_utc(enrollment.joined_at), now=now
    )
    return {
        "user_id": user.id,
        "name": f"{user.first_name} {user.last_name}".strip() or user.username,
        "email": user.email,
        "marks": marks,
        "summary": summary,
    }


async def _marks_by_student(db: AsyncSession, sessions: list[ClassSession], user_ids: list[int]) -> dict[int, dict[int, str]]:
    by_student: dict[int, dict[int, str]] = {uid: {} for uid in user_ids}
    if not sessions or not user_ids:
        return by_student
    rows = await db.execute(
        select(AttendanceRecord).where(
            col(AttendanceRecord.session_id).in_([s.id for s in sessions]), col(AttendanceRecord.user_id).in_(user_ids)
        )
    )
    for record in rows.scalars().all():
        by_student[record.user_id][record.session_id] = record.status
    return by_student


async def _student_page(db: AsyncSession, klass: TeachingClass, offset: int, limit: int):
    return (await db.execute(
        select(ClassEnrollment, User)
        .join(User, User.id == ClassEnrollment.user_id)
        .where(ClassEnrollment.class_id == klass.id, col(ClassEnrollment.status).in_(LISTED_ENROLLMENT_STATUSES))
        .order_by(User.last_name, User.first_name, User.id)
        .offset(offset).limit(limit)
    )).all()


async def standings_page(
    db: AsyncSession, klass: TeachingClass, *, offset: int = 0, limit: int = PAGE_SIZE, now: Optional[datetime] = None
) -> list[dict]:
    """One page of students with their summaries, in name order."""
    now = now or datetime.now(timezone.utc)
    sessions = await _session_rows(db, klass)
    facts, rules = [_fact(s) for s in sessions], await _rules_of(db, klass)
    page = await _student_page(db, klass, offset, min(limit, PAGE_SIZE))
    marks = await _marks_by_student(db, sessions, [user.id for _, user in page])
    return [_entry(user, enrollment, marks[user.id], facts, rules, now) for enrollment, user in page]


async def count_students(db: AsyncSession, klass: TeachingClass) -> int:
    return (await db.execute(
        select(func.count()).select_from(ClassEnrollment).where(
            ClassEnrollment.class_id == klass.id, col(ClassEnrollment.status).in_(LISTED_ENROLLMENT_STATUSES)
        )
    )).scalar_one()


async def all_standings(db: AsyncSession, klass: TeachingClass, now: Optional[datetime] = None) -> AsyncIterator[list[dict]]:
    """Every student, one page at a time (an async generator)."""
    offset = 0
    while True:
        page = await standings_page(db, klass, offset=offset, limit=PAGE_SIZE, now=now)
        if not page:
            return
        yield page
        offset += PAGE_SIZE


async def summaries_for(
    db: AsyncSession, klass: TeachingClass, enrollments: list[ClassEnrollment], now: Optional[datetime] = None
) -> dict[int, AttendanceSummary]:
    """user id -> attendance summary for these enrollments, in a fixed number of queries.

    Graduation reads attendance only through here, so the rate it judges is the
    one every attendance screen shows.
    """
    now = now or datetime.now(timezone.utc)
    sessions = await _session_rows(db, klass)
    facts, rules = [_fact(s) for s in sessions], await _rules_of(db, klass)
    marks = await _marks_by_student(db, sessions, [e.user_id for e in enrollments])
    return {
        e.user_id: attendance_summary(marks[e.user_id], facts, rules, joined_at=_utc(e.joined_at), now=now)
        for e in enrollments
    }


async def counted_sessions(db: AsyncSession, klass: TeachingClass) -> list[ClassSession]:
    """The sessions that appear as columns in a report: not cancelled, flagged to count."""
    return [s for s in await _session_rows(db, klass) if s.status != "cancelled" and s.counts_for_attendance]


async def standing_of(db: AsyncSession, actor_id: int, class_uuid: str, student_id: int, now: Optional[datetime] = None) -> dict:
    """One student's summary and session-by-session marks.

    Students see only themselves; staff see anyone in the class.
    """
    now = now or datetime.now(timezone.utc)
    klass = await access.load_class(db, class_uuid)
    if actor_id != student_id and not await access.is_class_staff(db, actor_id, klass):
        raise HTTPException(status_code=403, detail="You can only see your own attendance")
    row = (await db.execute(
        select(ClassEnrollment, User).join(User, User.id == ClassEnrollment.user_id).where(
            ClassEnrollment.class_id == klass.id, ClassEnrollment.user_id == student_id,
            col(ClassEnrollment.status).in_(LISTED_ENROLLMENT_STATUSES),
        )
    )).first()
    if row is None:
        raise HTTPException(status_code=404 if actor_id != student_id else 403, detail="Not a student of this class")
    sessions = await _session_rows(db, klass)
    marks = (await _marks_by_student(db, sessions, [student_id]))[student_id]
    entry = _entry(row[1], row[0], marks, [_fact(s) for s in sessions], await _rules_of(db, klass), now)
    entry["sessions"] = [
        {"session_uuid": s.session_uuid, "starts_at": _utc(s.starts_at), "title": s.title, "cancelled": s.status == "cancelled",
         "counts": s.counts_for_attendance, "status": marks.get(s.id)}
        for s in sessions
    ]
    return entry


async def my_classes(db: AsyncSession, user_id: int, org_id: int, now: Optional[datetime] = None) -> list[dict]:
    """The viewer's own standing in each class they belong to in the institute."""
    classes = (await db.execute(
        select(TeachingClass).join(ClassEnrollment, ClassEnrollment.class_id == TeachingClass.id).where(
            TeachingClass.org_id == org_id, ClassEnrollment.user_id == user_id,
            col(ClassEnrollment.status).in_(LISTED_ENROLLMENT_STATUSES),
        ).order_by(TeachingClass.name)
    )).scalars().all()
    found = []
    for klass in classes:
        standing = await standing_of(db, user_id, klass.class_uuid, user_id, now)
        found.append({
            "class_uuid": klass.class_uuid, "class_name": klass.name, **standing,
            "markable": await _sessions_markable_by(db, user_id, klass, now),
        })
    return found


async def _sessions_markable_by(db: AsyncSession, user_id: int, klass: TeachingClass, now: datetime) -> list[dict]:
    """Today's sessions this person may mark as a class representative (empty for other students)."""
    around_now = [
        s for s in await _session_rows(db, klass)
        if s.status == "scheduled" and abs(_utc(s.starts_at) - _utc(now)) <= timedelta(days=1)
    ]
    return [
        {"session_uuid": s.session_uuid, "starts_at": _utc(s.starts_at), "title": s.title}
        for s in around_now
        if await marking_source(db, user_id, klass, s, now) == "representative"
    ]


async def session_trend(db: AsyncSession, klass: TeachingClass, now: Optional[datetime] = None, limit: int = 12) -> list[dict]:
    """The attendance rate of each of the latest ended, counted sessions, oldest first.

    A session's rate is the share of its judged marks that count as attended, by the
    class's attendance rules; with no judged marks it is None (not available), never 0.
    """
    now = now or datetime.now(timezone.utc)
    ended = [s for s in await counted_sessions(db, klass) if _utc(s.ends_at) <= now][-limit:]
    if not ended:
        return []
    rules = await _rules_of(db, klass)
    tallies: dict[int, list[int]] = {s.id: [0, 0] for s in ended}  # [attended, judged]
    rows = await db.execute(select(AttendanceRecord.session_id, AttendanceRecord.status).where(col(AttendanceRecord.session_id).in_(list(tallies))))
    for session_id, status in rows.all():
        verdict = judge_mark(status, rules)
        if verdict is not None:
            tallies[session_id][1] += 1
            tallies[session_id][0] += 1 if verdict else 0
    return [
        {"session_uuid": s.session_uuid, "title": s.title, "starts_at": s.starts_at,
         "attended": tallies[s.id][0], "counted": tallies[s.id][1],
         "percent": None if tallies[s.id][1] == 0 else round(100.0 * tallies[s.id][0] / tallies[s.id][1], 1)}
        for s in ended
    ]
