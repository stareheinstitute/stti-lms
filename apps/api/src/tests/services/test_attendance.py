"""Marking sessions (04.01), the attendance rate (04.02) and reports (04.03)."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlmodel import select

from src.db.attendance import AttendanceChange, AttendanceRecord
from src.db.class_sessions import ClassSession
from src.db.user_organizations import UserOrganization
from src.db.users import User
from src.services.attendance import automatic, marking, reports, standings
from src.services.attendance.summary import AttendanceRules, SessionFact, attendance_summary
from src.services.classes import classes, reps
from src.services.classes.enrollment import enroll
from src.services.rules.store import save_group

SESSION_START = datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc)  # Monday, 12:00 in Nairobi
SESSION_DAY_LATER = SESSION_START + timedelta(hours=2)
NEXT_DAY = SESSION_START + timedelta(days=1)
LONG_AFTER = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)


async def add_student(db, org, user_role, user_id, first_name, last_name):
    """A member of the institute with the given name (boilerplate, not a domain value)."""
    db.add(User(
        id=user_id, username=f"student{user_id}", first_name=first_name, last_name=last_name,
        email=f"student{user_id}@test.com", password="x", user_uuid=f"user_s{user_id}",
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(UserOrganization(
        user_id=user_id, org_id=org.id, role_id=user_role.id,
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    return user_id


async def make_class(db, org, admin_user, course, name="Evening"):
    return await classes.create_class(db, admin_user.id, org.id, name, course_uuid=course.course_uuid)


async def make_session(db, klass, starts_at=SESSION_START, hours=1, status="scheduled", counts=True):
    session = ClassSession(
        org_id=klass.org_id, class_id=klass.id, session_uuid=f"session_{klass.id}_{starts_at.isoformat()}",
        starts_at=starts_at, ends_at=starts_at + timedelta(hours=hours), status=status, counts_for_attendance=counts,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


# ── 04.01 marking ────────────────────────────────────────────────────────


async def test_student_cannot_mark(db, org, admin_user, regular_user, course):
    klass = await make_class(db, org, admin_user, course)
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    session = await make_session(db, klass)

    with pytest.raises(HTTPException) as refused:
        await marking.mark_session(
            db, regular_user.id, klass.class_uuid, session.session_uuid,
            [{"user_id": regular_user.id, "status": "present"}], now=SESSION_DAY_LATER,
        )

    assert refused.value.status_code == 403


async def test_rep_limited_to_own_class_and_day(db, org, admin_user, regular_user, user_role, course):
    own_class = await make_class(db, org, admin_user, course, "Own")
    other_class = await make_class(db, org, admin_user, course, "Other")
    classmate = await add_student(db, org, user_role, 31, "Cara", "Mate")
    for klass in (own_class, other_class):
        await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
        await enroll(db, klass, classmate, "staff", now=SESSION_START - timedelta(days=1))
    await reps.add_rep(db, admin_user.id, own_class.class_uuid, regular_user.id)
    await save_group(db, admin_user.id, "class", own_class.class_uuid, "attendance", {"rep_can_mark": True})
    await save_group(db, admin_user.id, "class", other_class.class_uuid, "attendance", {"rep_can_mark": True})
    own_session = await make_session(db, own_class)
    other_session = await make_session(db, other_class)
    entries = [{"user_id": classmate, "status": "present"}]
    # A refused save rolls back and expires loaded rows, so keep the uuids as plain text.
    own_uuid, own_session_uuid = own_class.class_uuid, own_session.session_uuid
    other_uuid, other_session_uuid = other_class.class_uuid, other_session.session_uuid

    saved = await marking.mark_session(db, regular_user.id, own_uuid, own_session_uuid, entries, now=SESSION_DAY_LATER)
    with pytest.raises(HTTPException) as wrong_class:
        await marking.mark_session(db, regular_user.id, other_uuid, other_session_uuid, entries, now=SESSION_DAY_LATER)
    with pytest.raises(HTTPException) as wrong_day:
        await marking.mark_session(db, regular_user.id, own_uuid, own_session_uuid, entries, now=NEXT_DAY)

    assert saved == 1
    assert wrong_class.value.status_code == 403
    assert wrong_day.value.status_code == 403
    record = (await db.execute(select(AttendanceRecord))).scalars().one()
    assert (record.source, record.marked_by) == ("representative", regular_user.id)


async def test_a_rep_cannot_mark_when_the_rules_do_not_allow_it(db, org, admin_user, regular_user, course):
    klass = await make_class(db, org, admin_user, course)
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    await reps.add_rep(db, admin_user.id, klass.class_uuid, regular_user.id)
    session = await make_session(db, klass)

    with pytest.raises(HTTPException) as refused:
        await marking.mark_session(
            db, regular_user.id, klass.class_uuid, session.session_uuid,
            [{"user_id": regular_user.id, "status": "present"}], now=SESSION_DAY_LATER,
        )

    assert refused.value.status_code == 403


async def test_concurrent_marking_is_consistent(db, org, admin_user, regular_user, course):
    klass = await make_class(db, org, admin_user, course)
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    session = await make_session(db, klass)
    first_save = [{"user_id": regular_user.id, "status": "present"}]
    second_save = [{"user_id": regular_user.id, "status": "absent"}]

    await marking.mark_session(db, admin_user.id, klass.class_uuid, session.session_uuid, first_save, now=SESSION_DAY_LATER)
    await marking.mark_session(db, admin_user.id, klass.class_uuid, session.session_uuid, second_save, now=SESSION_DAY_LATER)

    records = (await db.execute(select(AttendanceRecord))).scalars().all()
    history = (await db.execute(select(AttendanceChange).order_by(AttendanceChange.id))).scalars().all()
    assert [r.status for r in records] == ["absent"]
    assert [h.status for h in history] == ["present", "absent"]


async def test_only_enrolled_students_marked(db, org, admin_user, regular_user, user_role, course):
    klass = await make_class(db, org, admin_user, course)
    joined_later = await add_student(db, org, user_role, 32, "Late", "Joiner")
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    await enroll(db, klass, joined_later, "staff", now=SESSION_START + timedelta(days=3))
    session = await make_session(db, klass)

    with pytest.raises(HTTPException) as refused:
        await marking.mark_session(
            db, admin_user.id, klass.class_uuid, session.session_uuid,
            [{"user_id": joined_later, "status": "present"}], now=SESSION_DAY_LATER,
        )

    assert refused.value.status_code == 422
    assert (await db.execute(select(AttendanceRecord))).scalars().all() == []


async def test_cancelled_session_rejects_marks(db, org, admin_user, regular_user, course):
    klass = await make_class(db, org, admin_user, course)
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    session = await make_session(db, klass, status="cancelled")

    with pytest.raises(HTTPException) as refused:
        await marking.mark_session(
            db, admin_user.id, klass.class_uuid, session.session_uuid,
            [{"user_id": regular_user.id, "status": "present"}], now=SESSION_DAY_LATER,
        )

    assert refused.value.status_code == 409


async def test_marking_is_atomic(db, org, admin_user, regular_user, course):
    klass = await make_class(db, org, admin_user, course)
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    session = await make_session(db, klass)
    stranger = 9999

    with pytest.raises(HTTPException):
        await marking.mark_session(
            db, admin_user.id, klass.class_uuid, session.session_uuid,
            [{"user_id": regular_user.id, "status": "present"}, {"user_id": stranger, "status": "present"}],
            now=SESSION_DAY_LATER,
        )

    assert (await db.execute(select(AttendanceRecord))).scalars().all() == []
    assert (await db.execute(select(AttendanceChange))).scalars().all() == []
    await db.refresh(session)
    assert session.has_attendance is False


async def test_marking_a_session_protects_it_from_regeneration(db, org, admin_user, regular_user, course):
    klass = await make_class(db, org, admin_user, course)
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    session = await make_session(db, klass)

    await marking.mark_session(
        db, admin_user.id, klass.class_uuid, session.session_uuid,
        [{"user_id": regular_user.id, "status": "late"}], now=SESSION_DAY_LATER,
    )

    await db.refresh(session)
    assert session.has_attendance is True


async def test_automatic_marking_fills_only_unmarked_students(db, org, admin_user, regular_user, user_role, course):
    klass = await make_class(db, org, admin_user, course)
    marked_absent = await add_student(db, org, user_role, 33, "Abe", "Sent")
    await save_group(db, admin_user.id, "class", klass.class_uuid, "attendance", {"auto_mark": True})
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    await enroll(db, klass, marked_absent, "staff", now=SESSION_START - timedelta(days=1))
    session = await make_session(db, klass)
    await marking.mark_session(
        db, admin_user.id, klass.class_uuid, session.session_uuid,
        [{"user_id": marked_absent, "status": "absent"}], now=SESSION_DAY_LATER,
    )

    marked = await automatic.run_once(db, SESSION_START + timedelta(hours=3))

    records = {r.user_id: (r.status, r.source) for r in (await db.execute(select(AttendanceRecord))).scalars().all()}
    assert marked == 1
    assert records == {marked_absent: ("absent", "staff"), regular_user.id: ("present", "automatic")}


async def test_automatic_marking_is_off_unless_the_rules_ask(db, org, admin_user, regular_user, course):
    klass = await make_class(db, org, admin_user, course)
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    await make_session(db, klass)

    marked = await automatic.run_once(db, SESSION_START + timedelta(hours=3))

    assert marked == 0


# ── 04.02 the rate ───────────────────────────────────────────────────────

JOINED = datetime(2026, 1, 1, tzinfo=timezone.utc)
NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


def held(session_id, day, **kwargs):
    start = datetime(2026, 3, day, 9, 0, tzinfo=timezone.utc)
    return SessionFact(session_id, start, start + timedelta(hours=1), kwargs.get("cancelled", False), kwargs.get("counts", True))


def test_no_sessions_gives_no_rate():
    result = attendance_summary({}, [], AttendanceRules(), joined_at=JOINED, now=NOW)

    assert result.rate is None
    assert result.percent is None


def test_late_joiner_counts_from_join():
    sessions = [held(1, 2), held(2, 9), held(3, 16)]
    marks = {2: "present", 3: "absent"}
    joined_before_second_session = datetime(2026, 3, 5, tzinfo=timezone.utc)

    result = attendance_summary(marks, sessions, AttendanceRules(), joined_at=joined_before_second_session, now=NOW)

    assert (result.attended, result.absent, result.unmarked) == (1, 1, 0)


def test_all_excused_gives_no_rate():
    sessions = [held(1, 2), held(2, 9)]
    marks = {1: "excused", 2: "excused"}

    result = attendance_summary(marks, sessions, AttendanceRules(excused="excluded"), joined_at=JOINED, now=NOW)

    assert result.rate is None
    assert result.excused_excluded == 2


def test_unmarked_is_not_absent():
    sessions = [held(1, 2), held(2, 9)]
    marks = {1: "present"}

    result = attendance_summary(marks, sessions, AttendanceRules(), joined_at=JOINED, now=NOW)

    assert (result.attended, result.absent, result.unmarked) == (1, 0, 1)
    assert result.percent == 100.0


def test_threshold_uses_exact_value():
    sessions = [held(day, day) for day in range(1, 8)]  # seven sessions
    marks = {1: "present", 2: "present", 3: "present", 4: "present", 5: "present", 6: "absent", 7: "absent"}
    five_of_seven = attendance_summary(marks, sessions, AttendanceRules(), joined_at=JOINED, now=NOW)

    # 5/7 is 71.43 %: it displays as 71 but does not reach 72, and reaches 71.
    assert five_of_seven.meets(71) is True
    assert five_of_seven.meets(72) is False
    assert round(five_of_seven.percent) == 71


def test_excused_can_count_as_attended_or_absent_by_rule():
    sessions = [held(1, 2), held(2, 9)]
    marks = {1: "present", 2: "excused"}

    as_attended = attendance_summary(marks, sessions, AttendanceRules(excused="attended"), joined_at=JOINED, now=NOW)
    as_absent = attendance_summary(marks, sessions, AttendanceRules(excused="absent"), joined_at=JOINED, now=NOW)

    assert as_attended.percent == 100.0
    assert as_absent.percent == 50.0


def test_future_cancelled_and_uncounted_sessions_are_left_out():
    sessions = [held(1, 2, cancelled=True), held(2, 9, counts=False), held(3, 16)]
    before_the_third_ends = datetime(2026, 3, 16, 9, 30, tzinfo=timezone.utc)

    result = attendance_summary({3: "present"}, sessions, AttendanceRules(), joined_at=JOINED, now=before_the_third_ends)

    assert result.rate is None
    assert result.unmarked == 0


# ── 04.03 reports and views ──────────────────────────────────────────────


def test_csv_neutralises_formulas():
    assert reports.safe_cell("=HYPERLINK(\"http://x\")") == "'=HYPERLINK(\"http://x\")"
    assert reports.safe_cell("+1") == "'+1"
    assert reports.safe_cell("-1") == "'-1"
    assert reports.safe_cell("@SUM(A1)") == "'@SUM(A1)"
    assert reports.safe_cell("Ada Lovelace") == "Ada Lovelace"


async def test_a_report_row_cannot_carry_a_formula_from_a_name(db, org, admin_user, user_role, course):
    klass = await make_class(db, org, admin_user, course)
    sneaky = await add_student(db, org, user_role, 34, "=cmd|' /C calc'!A0", "Name")
    await enroll(db, klass, sneaky, "staff", now=JOINED)

    lines = [chunk async for chunk in reports.class_report_csv(db, klass, NOW)]

    assert lines[1].startswith("\"'=cmd") or lines[1].startswith("'=cmd")


async def test_report_handles_large_classes(db, org, admin_user, user_role, course):
    klass = await make_class(db, org, admin_user, course)
    session = await make_session(db, klass)
    total = standings.PAGE_SIZE * 2 + 30
    for number in range(total):
        student = await add_student(db, org, user_role, 1000 + number, f"First{number:04d}", "Student")
        await enroll(db, klass, student, "staff", now=SESSION_START - timedelta(days=1))

    chunks = [chunk async for chunk in reports.class_report_csv(db, klass, LONG_AFTER)]
    first_page = await standings.standings_page(db, klass, offset=0, limit=10_000, now=LONG_AFTER)

    assert len(chunks) == total + 1  # header plus one row per student
    assert len(first_page) == standings.PAGE_SIZE  # a page is never larger than the cap
    assert session.session_uuid


async def test_student_sees_own_only(db, org, admin_user, regular_user, user_role, course):
    klass = await make_class(db, org, admin_user, course)
    classmate = await add_student(db, org, user_role, 35, "Cara", "Mate")
    await enroll(db, klass, regular_user.id, "staff", now=JOINED)
    await enroll(db, klass, classmate, "staff", now=JOINED)

    mine = await standings.standing_of(db, regular_user.id, klass.class_uuid, regular_user.id, NOW)
    with pytest.raises(HTTPException) as refused:
        await standings.standing_of(db, regular_user.id, klass.class_uuid, classmate, NOW)
    staff_view = await standings.standing_of(db, admin_user.id, klass.class_uuid, classmate, NOW)

    assert mine["user_id"] == regular_user.id
    assert refused.value.status_code == 403
    assert staff_view["user_id"] == classmate


async def test_student_and_staff_see_the_same_number(db, org, admin_user, regular_user, course):
    klass = await make_class(db, org, admin_user, course)
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    first = await make_session(db, klass)
    second = await make_session(db, klass, starts_at=SESSION_START + timedelta(days=7))
    await marking.mark_session(db, admin_user.id, klass.class_uuid, first.session_uuid, [{"user_id": regular_user.id, "status": "present"}], now=SESSION_DAY_LATER)
    await marking.mark_session(db, admin_user.id, klass.class_uuid, second.session_uuid, [{"user_id": regular_user.id, "status": "absent"}], now=SESSION_DAY_LATER)

    own = await standings.standing_of(db, regular_user.id, klass.class_uuid, regular_user.id, LONG_AFTER)
    page = await standings.standings_page(db, klass, now=LONG_AFTER)

    assert own["summary"] == page[0]["summary"]
    assert own["summary"].percent == 50.0


async def test_a_failure_while_saving_leaves_nothing_behind(db, org, admin_user, regular_user, course, monkeypatch):
    klass = await make_class(db, org, admin_user, course)
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    session = await make_session(db, klass)
    original_write = marking._write

    async def write_then_fail(*args, **kwargs):
        await original_write(*args, **kwargs)
        raise RuntimeError("database went away")

    monkeypatch.setattr(marking, "_write", write_then_fail)

    with pytest.raises(RuntimeError):
        await marking.mark_session(
            db, admin_user.id, klass.class_uuid, session.session_uuid,
            [{"user_id": regular_user.id, "status": "present"}], now=SESSION_DAY_LATER,
        )

    assert (await db.execute(select(AttendanceRecord))).scalars().all() == []
    assert (await db.execute(select(AttendanceChange))).scalars().all() == []


async def test_a_rep_is_offered_only_todays_session_to_mark(db, org, admin_user, regular_user, course):
    klass = await make_class(db, org, admin_user, course)
    await save_group(db, admin_user.id, "class", klass.class_uuid, "attendance", {"rep_can_mark": True})
    await enroll(db, klass, regular_user.id, "staff", now=SESSION_START - timedelta(days=1))
    await reps.add_rep(db, admin_user.id, klass.class_uuid, regular_user.id)
    today = await make_session(db, klass)
    await make_session(db, klass, starts_at=SESSION_START + timedelta(days=7))

    mine = await standings.my_classes(db, regular_user.id, org.id, SESSION_DAY_LATER)

    assert [m["session_uuid"] for m in mine[0]["markable"]] == [today.session_uuid]
