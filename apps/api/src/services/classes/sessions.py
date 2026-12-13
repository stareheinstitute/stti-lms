"""A class's timetable, its days off, and the sessions they produce.

``sync_class_sessions`` is the one place sessions are generated. Every change
to a rule, a holiday, a class's dates or its rules calls it, and it only ever
touches *future* sessions that staff have not edited and that have no
attendance, so history and hand-made changes survive any regeneration.
"""

from datetime import date, datetime, time, timedelta, timezone
from typing import Optional
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import or_
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.class_sessions import CalendarException, ClassSession, ClassSessionPrivate, TimetableRule
from src.db.classes import TeachingClass
from src.services.calendar.types import as_utc
from src.services.classes import access
from src.services.meetings import service as meeting_service
from src.services.classes.timetable import MAX_SPAN_DAYS, days_off, expand_timetable
from src.services.rules.store import effective_for_class

# How far past today sessions are generated when a class has no end date.
OPEN_ENDED_HORIZON_DAYS = 180
MAX_RULES_PER_CLASS = 30
MAX_SESSIONS_LISTED = 500


def _name(value: str) -> str:
    cleaned = " ".join(value.split())
    if not cleaned or len(cleaned) > 120:
        raise HTTPException(status_code=422, detail="A name needs 1 to 120 characters")
    return cleaned


# ── generating sessions ──────────────────────────────────────────────────


def _may_regenerate(session: ClassSession, now: datetime) -> bool:
    """Generated, untouched, unattended and still ahead of us."""
    return (
        session.source == "rule"
        and not session.edited
        and not session.has_attendance
        and as_utc(session.starts_at) > now
    )


async def sync_class_sessions(db: AsyncSession, klass: TeachingClass, now: Optional[datetime] = None) -> dict:
    """Bring the class's future sessions in line with its rules and holidays.

    Creates what is missing, cancels sessions that fall on a day off (and
    reopens them when the day off is removed), and deletes generated sessions
    no rule produces any more. Commits. Returns ``{"created", "cancelled",
    "reopened", "deleted"}``.
    """
    now = as_utc(now or datetime.now(timezone.utc))
    settings = await effective_for_class(db, klass)
    zone = ZoneInfo(settings["delivery"]["timezone"])
    today = now.astimezone(zone).date()

    rules = (await db.execute(select(TimetableRule).where(TimetableRule.class_id == klass.id))).scalars().all()
    exceptions = (await db.execute(
        select(CalendarException).where(
            CalendarException.org_id == klass.org_id,
            or_(
                CalendarException.scope == "org",
                (CalendarException.scope == "intake") & (CalendarException.intake_id == klass.intake_id),
                (CalendarException.scope == "class") & (CalendarException.class_id == klass.id),
            ),
        )
    )).scalars().all()
    off = days_off(exceptions, klass.intake_id, klass.id)

    first_day = max(klass.starts_on or today, today)
    last_day = klass.ends_on or first_day + timedelta(days=OPEN_ENDED_HORIZON_DAYS)
    # A class that switched live classes off keeps its sessions but gets no new ones.
    slots = expand_timetable(rules, zone.key, first_day, last_day) if settings["delivery"]["live_classes"] else []

    existing = (await db.execute(select(ClassSession).where(ClassSession.class_id == klass.id))).scalars().all()
    by_start = {as_utc(s.starts_at): s for s in existing}
    outcome = {"created": 0, "cancelled": 0, "reopened": 0, "deleted": 0}
    wanted: set[datetime] = set()

    for slot in slots:
        if slot.starts_at <= now:
            continue
        wanted.add(slot.starts_at)
        is_off = slot.starts_at.astimezone(zone).date() in off
        session = by_start.get(slot.starts_at)
        if session is None:
            db.add(ClassSession(
                org_id=klass.org_id, class_id=klass.id, session_uuid=f"session_{uuid4()}",
                starts_at=slot.starts_at, ends_at=slot.ends_at, rule_id=slot.rule_id,
                status="cancelled" if is_off else "scheduled", cancel_reason="holiday" if is_off else None,
            ))
            outcome["created"] += 1
        elif _may_regenerate(session, now):
            session.ends_at, session.rule_id = slot.ends_at, slot.rule_id
            if is_off and session.status == "scheduled":
                session.status, session.cancel_reason = "cancelled", "holiday"
                outcome["cancelled"] += 1
            elif not is_off and session.status == "cancelled" and session.cancel_reason == "holiday":
                session.status, session.cancel_reason = "scheduled", None
                outcome["reopened"] += 1

    removed: list[tuple[str, str]] = []
    for start, session in by_start.items():
        if start not in wanted and _may_regenerate(session, now):
            private = await db.get(ClassSessionPrivate, session.id) if session.provider != "none" else None
            if private is not None and private.external_id:
                removed.append((session.provider, private.external_id))
            await db.delete(session)
            outcome["deleted"] += 1
    await db.commit()
    for provider, external_id in removed:
        await meeting_service.enqueue_cancel(db, provider, klass.org_id, external_id)
    return outcome


async def sync_classes_of(db: AsyncSession, org_id: int, *, intake_id: Optional[int] = None) -> None:
    """Resynchronize every live class of an institute, or of one intake."""
    query = select(TeachingClass).where(TeachingClass.org_id == org_id, col(TeachingClass.status).not_in(("archived", "completed")))
    if intake_id is not None:
        query = query.where(TeachingClass.intake_id == intake_id)
    for klass in (await db.execute(query)).scalars().all():
        await sync_class_sessions(db, klass)


# ── timetable rules ──────────────────────────────────────────────────────


def _parse_time(value: str) -> time:
    try:
        return time.fromisoformat(value)
    except ValueError:
        raise HTTPException(status_code=422, detail="Use a start time like 09:00")


async def add_rule(
    db: AsyncSession, user_id: int, class_uuid: str, *, weekday: int, starts_at: str, duration_minutes: int,
    valid_from: Optional[date] = None, valid_until: Optional[date] = None,
) -> TimetableRule:
    klass = await access.require_class_staff(db, user_id, class_uuid)
    if not 0 <= weekday <= 6:
        raise HTTPException(status_code=422, detail="The weekday is 0 (Monday) to 6 (Sunday)")
    if not 1 <= duration_minutes <= 1440:
        raise HTTPException(status_code=422, detail="A session lasts 1 minute to 24 hours")
    if valid_from and valid_until and valid_until < valid_from:
        raise HTTPException(status_code=422, detail="The rule ends before it starts")
    if not (await effective_for_class(db, klass))["delivery"]["live_classes"]:
        raise HTTPException(status_code=409, detail="Turn on live classes in this class's rules first")
    count = len((await db.execute(select(TimetableRule.id).where(TimetableRule.class_id == klass.id))).all())
    if count >= MAX_RULES_PER_CLASS:
        raise HTTPException(status_code=409, detail=f"A class can have at most {MAX_RULES_PER_CLASS} timetable rules")
    rule = TimetableRule(
        org_id=klass.org_id, class_id=klass.id, weekday=weekday, starts_at_local=_parse_time(starts_at),
        duration_minutes=duration_minutes, valid_from=valid_from, valid_until=valid_until,
    )
    db.add(rule)
    await db.commit()
    await sync_class_sessions(db, klass)
    return rule


async def remove_rule(db: AsyncSession, user_id: int, class_uuid: str, rule_id: int) -> None:
    klass = await access.require_class_staff(db, user_id, class_uuid)
    rule = await db.get(TimetableRule, rule_id)
    if rule is None or rule.class_id != klass.id:
        raise HTTPException(status_code=404, detail="Timetable rule not found")
    await db.delete(rule)
    await db.commit()
    await sync_class_sessions(db, klass)


# ── days off ─────────────────────────────────────────────────────────────


async def add_exception(
    db: AsyncSession, user_id: int, org_id: int, *, scope: str, scope_key: Optional[str], kind: str,
    name: str, starts_on: date, ends_on: date,
) -> CalendarException:
    """Add a holiday for the institute (``scope_key`` empty), an intake (its id) or
    a class (its uuid). Institute and intake holidays are for administrators;
    a class's staff manage the class's own."""
    if ends_on < starts_on:
        raise HTTPException(status_code=422, detail="The days off end before they start")
    if (ends_on - starts_on).days > MAX_SPAN_DAYS:
        raise HTTPException(status_code=422, detail="Days off can span at most a year")
    if kind not in ("holiday", "open") or (kind == "open" and scope != "class"):
        raise HTTPException(status_code=422, detail="Only a class can mark days it does meet")
    row = CalendarException(org_id=org_id, scope=scope, kind=kind, name=_name(name), starts_on=starts_on, ends_on=ends_on)
    klass: Optional[TeachingClass] = None
    if scope == "class":
        klass = await access.require_class_staff(db, user_id, scope_key or "")
        if klass.org_id != org_id:
            raise HTTPException(status_code=404, detail="Class not found")
        row.class_id = klass.id
    elif scope == "intake":
        await access.require_admin_of(db, user_id, org_id)
        from src.db.classes import Intake

        intake = await db.get(Intake, int(scope_key)) if scope_key and scope_key.isdigit() else None
        if intake is None or intake.org_id != org_id:
            raise HTTPException(status_code=404, detail="Intake not found")
        row.intake_id = intake.id
    elif scope == "org":
        await access.require_admin_of(db, user_id, org_id)
    else:
        raise HTTPException(status_code=422, detail="Unknown scope")
    db.add(row)
    await db.commit()
    await _resync_for(db, row)
    return row


async def remove_exception(db: AsyncSession, user_id: int, exception_id: int) -> None:
    row = await db.get(CalendarException, exception_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    if row.scope == "class":
        klass = await db.get(TeachingClass, row.class_id)
        await access.require_class_staff(db, user_id, klass.class_uuid)
    else:
        await access.require_admin_of(db, user_id, row.org_id)
    await db.delete(row)
    await db.commit()
    await _resync_for(db, row)


async def _resync_for(db: AsyncSession, row: CalendarException) -> None:
    if row.scope == "class":
        await sync_class_sessions(db, await db.get(TeachingClass, row.class_id))
    else:
        await sync_classes_of(db, row.org_id, intake_id=row.intake_id)


async def list_exceptions(db: AsyncSession, user_id: int, org_id: int) -> list[CalendarException]:
    """Institute and intake holidays, for any member of the institute."""
    from src.security.org_auth import require_org_membership

    await require_org_membership(user_id, org_id, db)
    query = select(CalendarException).where(CalendarException.org_id == org_id, CalendarException.scope != "class")
    return list((await db.execute(query.order_by(col(CalendarException.starts_on)))).scalars().all())


# ── sessions ─────────────────────────────────────────────────────────────


def _check_times(starts_at: datetime, ends_at: datetime) -> tuple[datetime, datetime]:
    starts_at, ends_at = as_utc(starts_at), as_utc(ends_at)
    if ends_at <= starts_at or ends_at - starts_at > timedelta(hours=24):
        raise HTTPException(status_code=422, detail="A session ends after it starts and lasts at most 24 hours")
    return starts_at, ends_at


async def _session_of(db: AsyncSession, klass: TeachingClass, session_uuid: str) -> ClassSession:
    session = (await db.execute(
        select(ClassSession).where(ClassSession.session_uuid == session_uuid, ClassSession.class_id == klass.id)
    )).scalars().first()
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


async def _refuse_clash(db: AsyncSession, klass: TeachingClass, starts_at: datetime, ignoring: Optional[int] = None) -> None:
    clash = (await db.execute(
        select(ClassSession.id).where(ClassSession.class_id == klass.id, ClassSession.starts_at == starts_at)
    )).scalars().first()
    if clash is not None and clash != ignoring:
        raise HTTPException(status_code=409, detail="The class already has a session at that time")


async def add_session(
    db: AsyncSession, user_id: int, class_uuid: str, *, starts_at: datetime, ends_at: datetime, title: Optional[str] = None
) -> ClassSession:
    """A one-off session. Staff-made sessions are never regenerated."""
    klass = await access.require_class_staff(db, user_id, class_uuid)
    starts_at, ends_at = _check_times(starts_at, ends_at)
    await _refuse_clash(db, klass, starts_at)
    session = ClassSession(
        org_id=klass.org_id, class_id=klass.id, session_uuid=f"session_{uuid4()}", starts_at=starts_at,
        ends_at=ends_at, title=_name(title) if title else None, source="manual", edited=True,
    )
    db.add(session)
    await db.commit()
    return session


async def change_session(
    db: AsyncSession, user_id: int, class_uuid: str, session_uuid: str, *, starts_at: Optional[datetime] = None,
    ends_at: Optional[datetime] = None, title: Optional[str] = None, cancelled: Optional[bool] = None,
    counts_for_attendance: Optional[bool] = None,
) -> ClassSession:
    """Move, rename, cancel or restore one session. Any change marks it as
    edited, so regeneration leaves it as staff set it."""
    klass = await access.require_class_staff(db, user_id, class_uuid)
    session = await _session_of(db, klass, session_uuid)
    if starts_at is not None or ends_at is not None:
        if session.has_attendance:
            raise HTTPException(status_code=409, detail="Attendance was taken, so this session cannot be moved")
        new_start, new_end = _check_times(starts_at or session.starts_at, ends_at or session.ends_at)
        await _refuse_clash(db, klass, new_start, ignoring=session.id)
        session.starts_at, session.ends_at = new_start, new_end
    if title is not None:
        session.title = _name(title)
    if counts_for_attendance is not None:
        session.counts_for_attendance = counts_for_attendance
    if cancelled is not None:
        session.status, session.cancel_reason = ("cancelled", "staff") if cancelled else ("scheduled", None)
    session.edited = True
    await db.commit()
    await meeting_service.session_changed(db, session)
    return session


async def list_sessions(db: AsyncSession, klass: TeachingClass) -> list[ClassSession]:
    query = select(ClassSession).where(ClassSession.class_id == klass.id).order_by(col(ClassSession.starts_at)).limit(MAX_SESSIONS_LISTED)
    return list((await db.execute(query)).scalars().all())


async def schedule_of(db: AsyncSession, user_id: int, class_uuid: str) -> list[ClassSession]:
    """The sessions of a class, for its staff and its students."""
    klass, _ = await access.require_class_member(db, user_id, class_uuid)
    return await list_sessions(db, klass)


async def timetable_of(db: AsyncSession, user_id: int, class_uuid: str) -> dict:
    """What the timetable screen shows: whether live classes are on, the zone,
    the rules, the holidays that apply to this class and its sessions."""
    klass = await access.require_class_staff(db, user_id, class_uuid)
    delivery = (await effective_for_class(db, klass))["delivery"]
    rules = (await db.execute(select(TimetableRule).where(TimetableRule.class_id == klass.id).order_by(col(TimetableRule.weekday), col(TimetableRule.starts_at_local)))).scalars().all()
    exceptions = (await db.execute(
        select(CalendarException).where(
            CalendarException.org_id == klass.org_id,
            or_(
                CalendarException.scope == "org",
                (CalendarException.scope == "intake") & (CalendarException.intake_id == klass.intake_id),
                (CalendarException.scope == "class") & (CalendarException.class_id == klass.id),
            ),
        ).order_by(col(CalendarException.starts_on))
    )).scalars().all()
    return {
        "live_classes": delivery["live_classes"],
        "timezone": delivery["timezone"],
        "rules": rules,
        "exceptions": exceptions,
        "sessions": await list_sessions(db, klass),
    }
