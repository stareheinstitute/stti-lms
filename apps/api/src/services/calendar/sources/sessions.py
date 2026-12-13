"""Class sessions: the meetings of every class the user teaches or attends."""

from __future__ import annotations

from sqlmodel import select

from src.db.class_sessions import ClassSession
from src.db.classes import ClassEnrollment, ClassStaff, TeachingClass
from src.db.courses.courses import Course
from src.services.calendar.sources import register_source
from src.services.calendar.types import CalendarContext, CalendarEvent, course_ref, iso_utc


async def class_sessions(ctx: CalendarContext) -> list[CalendarEvent]:
    db = ctx.db_session
    taught = set((await db.execute(select(ClassStaff.class_id).where(ClassStaff.user_id == ctx.user_id, ClassStaff.org_id == ctx.org.id))).scalars().all())
    attended = set((await db.execute(
        select(ClassEnrollment.class_id).where(
            ClassEnrollment.user_id == ctx.user_id, ClassEnrollment.org_id == ctx.org.id, ClassEnrollment.status == "active"
        )
    )).scalars().all())
    if not taught and not attended:
        return []

    rows = (await db.execute(
        select(ClassSession, TeachingClass)
        .join(TeachingClass, TeachingClass.id == ClassSession.class_id)  # type: ignore[arg-type]
        .where(
            ClassSession.class_id.in_(taught | attended),  # type: ignore[attr-defined]
            ClassSession.starts_at < ctx.end,
            ClassSession.ends_at > ctx.start,
            TeachingClass.status != "archived",
        )
    )).all()

    courses: dict[int, Course] = {}
    events: list[CalendarEvent] = []
    for session, klass in rows:
        if klass.course_id is not None and klass.course_id not in courses:
            courses[klass.course_id] = await db.get(Course, klass.course_id)
        teaches = klass.id in taught
        events.append(CalendarEvent(
            id=f"class_session:{session.session_uuid}",
            type="class_session",
            title=f"{klass.name}: {session.title}" if session.title else klass.name,
            starts_at=iso_utc(session.starts_at),
            ends_at=iso_utc(session.ends_at),
            url=f"/dash/classes/{klass.class_uuid}" if teaches else None,
            course=course_ref(courses.get(klass.course_id)),
            status=session.status,
            meta={"class_uuid": klass.class_uuid, "session_uuid": session.session_uuid, "instructor": teaches},
        ))
    return events


register_source(class_sessions, key="class_sessions")
