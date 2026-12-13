"""Class timetables, holidays and generated sessions (03.01)."""

from datetime import date, datetime, timezone

import pytest
from fastapi import HTTPException
from sqlmodel import select

from src.db.class_sessions import ClassSession
from src.services.classes import classes, sessions
from src.services.rules.store import save_group

# Three Mondays, far enough ahead that every generated session is in the future.
FIRST_MONDAY = date(2099, 1, 5)
LAST_MONDAY = date(2099, 1, 19)


async def live_class(db, org, admin_user, course):
    klass = await classes.create_class(
        db, admin_user.id, org.id, "Evening", course_uuid=course.course_uuid,
        starts_on=FIRST_MONDAY, ends_on=date(2099, 1, 25),
    )
    await save_group(db, admin_user.id, "class", klass.class_uuid, "delivery", {"live_classes": True})
    return klass


async def all_sessions(db, klass):
    rows = await db.execute(select(ClassSession).where(ClassSession.class_id == klass.id).order_by(ClassSession.starts_at))
    return list(rows.scalars().all())


async def test_a_weekly_rule_makes_a_session_for_each_week(db, org, admin_user, course):
    klass = await live_class(db, org, admin_user, course)

    await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=0, starts_at="09:00", duration_minutes=60)

    made = await all_sessions(db, klass)
    assert [s.starts_at.date() for s in made] == [FIRST_MONDAY, date(2099, 1, 12), LAST_MONDAY]
    assert {s.status for s in made} == {"scheduled"}


async def test_a_timetable_needs_live_classes_to_be_on(db, org, admin_user, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "Self-paced", course_uuid=course.course_uuid)

    with pytest.raises(HTTPException) as refused:
        await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=0, starts_at="09:00", duration_minutes=60)

    assert refused.value.status_code == 409


async def test_only_the_classes_staff_change_its_timetable(db, org, admin_user, regular_user, course):
    klass = await live_class(db, org, admin_user, course)

    with pytest.raises(HTTPException) as refused:
        await sessions.add_rule(db, regular_user.id, klass.class_uuid, weekday=0, starts_at="09:00", duration_minutes=60)

    assert refused.value.status_code == 403


async def test_regeneration_keeps_attended_sessions(db, org, admin_user, course):
    klass = await live_class(db, org, admin_user, course)
    monday = await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=0, starts_at="09:00", duration_minutes=60)
    attended, untouched, _ = await all_sessions(db, klass)
    attended.has_attendance = True
    await db.commit()
    attended_uuid, untouched_uuid = attended.session_uuid, untouched.session_uuid

    await sessions.remove_rule(db, admin_user.id, klass.class_uuid, monday.id)
    await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=2, starts_at="09:00", duration_minutes=60)

    remaining = {s.session_uuid: s for s in await all_sessions(db, klass)}
    assert attended_uuid in remaining
    assert untouched_uuid not in remaining
    assert sorted(s.starts_at.weekday() for s in remaining.values()) == [0, 2, 2, 2]


async def test_a_session_staff_moved_is_not_regenerated(db, org, admin_user, course):
    klass = await live_class(db, org, admin_user, course)
    await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=0, starts_at="09:00", duration_minutes=60)
    first, *_ = await all_sessions(db, klass)
    moved_to = datetime(2099, 1, 6, 15, 0, tzinfo=timezone.utc)

    await sessions.change_session(
        db, admin_user.id, klass.class_uuid, first.session_uuid,
        starts_at=moved_to, ends_at=datetime(2099, 1, 6, 16, 0, tzinfo=timezone.utc),
    )
    await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=3, starts_at="10:00", duration_minutes=60)

    kept = [s for s in await all_sessions(db, klass) if s.session_uuid == first.session_uuid]
    assert kept[0].starts_at.replace(tzinfo=timezone.utc) == moved_to
    assert kept[0].edited


async def test_new_holiday_cancels_future_sessions(db, org, admin_user, course):
    klass = await live_class(db, org, admin_user, course)
    await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=0, starts_at="09:00", duration_minutes=60)

    holiday = await sessions.add_exception(
        db, admin_user.id, org.id, scope="org", scope_key=None, kind="holiday", name="Founders' day",
        starts_on=date(2099, 1, 12), ends_on=date(2099, 1, 12),
    )

    made = await all_sessions(db, klass)
    assert len(made) == 3
    assert [(s.starts_at.date(), s.status, s.cancel_reason) for s in made] == [
        (FIRST_MONDAY, "scheduled", None),
        (date(2099, 1, 12), "cancelled", "holiday"),
        (LAST_MONDAY, "scheduled", None),
    ]

    await sessions.remove_exception(db, admin_user.id, holiday.id)

    assert {s.status for s in await all_sessions(db, klass)} == {"scheduled"}


async def test_a_class_can_meet_on_an_institute_holiday(db, org, admin_user, course):
    klass = await live_class(db, org, admin_user, course)
    await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=0, starts_at="09:00", duration_minutes=60)
    await sessions.add_exception(
        db, admin_user.id, org.id, scope="org", scope_key=None, kind="holiday", name="Closed",
        starts_on=date(2099, 1, 12), ends_on=date(2099, 1, 12),
    )

    await sessions.add_exception(
        db, admin_user.id, org.id, scope="class", scope_key=klass.class_uuid, kind="open", name="We meet",
        starts_on=date(2099, 1, 12), ends_on=date(2099, 1, 12),
    )

    assert {s.status for s in await all_sessions(db, klass)} == {"scheduled"}


async def test_only_administrators_add_institute_holidays(db, org, admin_user, regular_user, course):
    with pytest.raises(HTTPException) as refused:
        await sessions.add_exception(
            db, regular_user.id, org.id, scope="org", scope_key=None, kind="holiday", name="Mine",
            starts_on=date(2099, 1, 12), ends_on=date(2099, 1, 12),
        )

    assert refused.value.status_code == 403


async def test_a_second_session_at_the_same_time_is_refused(db, org, admin_user, course):
    klass = await live_class(db, org, admin_user, course)
    start = datetime(2099, 2, 2, 9, 0, tzinfo=timezone.utc)
    end = datetime(2099, 2, 2, 10, 0, tzinfo=timezone.utc)
    await sessions.add_session(db, admin_user.id, klass.class_uuid, starts_at=start, ends_at=end, title="Revision")

    with pytest.raises(HTTPException) as refused:
        await sessions.add_session(db, admin_user.id, klass.class_uuid, starts_at=start, ends_at=end)

    assert refused.value.status_code == 409


# ── meeting links (03.02) ────────────────────────────────────────────────

from src.services.classes.enrollment import enroll  # noqa: E402
from src.services.meetings import links  # noqa: E402


async def class_with_one_session(db, org, admin_user, course):
    klass = await live_class(db, org, admin_user, course)
    await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=0, starts_at="09:00", duration_minutes=60)
    first, *_ = await all_sessions(db, klass)
    return klass, first


@pytest.mark.parametrize("link", ["http://meet.google.com/abc-defg-hij", "javascript:alert(1)", "meet.google.com/abc", "https://user:pw@zoom.us/j/1"])
async def test_meeting_link_must_be_https(db, org, admin_user, course, link):
    klass, session = await class_with_one_session(db, org, admin_user, course)

    with pytest.raises(HTTPException) as refused:
        await links.set_manual_link(db, admin_user.id, klass.class_uuid, session.session_uuid, join_url=link)

    assert refused.value.status_code == 422


async def test_a_link_to_an_unusual_site_needs_confirming(db, org, admin_user, course):
    klass, session = await class_with_one_session(db, org, admin_user, course)

    with pytest.raises(HTTPException):
        await links.set_manual_link(db, admin_user.id, klass.class_uuid, session.session_uuid, join_url="https://classroom.example.org/room/7")
    saved = await links.set_manual_link(
        db, admin_user.id, klass.class_uuid, session.session_uuid,
        join_url="https://classroom.example.org/room/7", confirmed_host=True,
    )

    assert saved["join_url"] == "https://classroom.example.org/room/7"


async def test_join_url_needs_enrollment(db, org, admin_user, regular_user, course):
    klass, session = await class_with_one_session(db, org, admin_user, course)
    await links.set_manual_link(db, admin_user.id, klass.class_uuid, session.session_uuid, join_url="https://meet.google.com/abc-defg-hij")

    with pytest.raises(HTTPException) as outsider:
        await links.link_for(db, regular_user.id, klass.class_uuid, session.session_uuid)
    await enroll(db, klass, regular_user.id, "staff")
    student_view = await links.link_for(db, regular_user.id, klass.class_uuid, session.session_uuid)

    assert outsider.value.status_code == 403
    assert student_view["join_url"] == "https://meet.google.com/abc-defg-hij"


async def test_host_url_is_staff_only(db, org, admin_user, regular_user, course):
    klass, session = await class_with_one_session(db, org, admin_user, course)
    await links.set_manual_link(
        db, admin_user.id, klass.class_uuid, session.session_uuid,
        join_url="https://zoom.us/j/123", host_url="https://zoom.us/s/123?zak=host-secret",
    )
    await enroll(db, klass, regular_user.id, "staff")

    student_view = await links.link_for(db, regular_user.id, klass.class_uuid, session.session_uuid)
    staff_view = await links.link_for(db, admin_user.id, klass.class_uuid, session.session_uuid)

    assert student_view["host_url"] is None
    assert "host-secret" not in str(student_view)
    assert staff_view["host_url"] == "https://zoom.us/s/123?zak=host-secret"


async def test_cancelled_session_hides_link(db, org, admin_user, regular_user, course):
    klass, session = await class_with_one_session(db, org, admin_user, course)
    await links.set_manual_link(db, admin_user.id, klass.class_uuid, session.session_uuid, join_url="https://meet.google.com/abc-defg-hij")
    await enroll(db, klass, regular_user.id, "staff")

    await sessions.change_session(db, admin_user.id, klass.class_uuid, session.session_uuid, cancelled=True)

    for person in (regular_user, admin_user):
        view = await links.link_for(db, person.id, klass.class_uuid, session.session_uuid)
        assert view["join_url"] is None
        assert view["state"] == "cancelled"


async def test_students_see_the_schedule_but_outsiders_do_not(db, org, admin_user, regular_user, course):
    klass, _ = await class_with_one_session(db, org, admin_user, course)

    with pytest.raises(HTTPException) as outsider:
        await sessions.schedule_of(db, regular_user.id, klass.class_uuid)
    await enroll(db, klass, regular_user.id, "staff")
    schedule = await sessions.schedule_of(db, regular_user.id, klass.class_uuid)

    assert outsider.value.status_code == 403
    assert len(schedule) == 3
