"""Dashboards and their cache (src/services/analytics/dashboards.py, dashboard_cache.py)."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from src.db.attendance import AttendanceRecord
from src.db.class_sessions import ClassSession
from src.db.classes import ClassStaff
from src.db.user_organizations import UserOrganization
from src.db.users import User
from src.services.analytics import dashboard_cache, dashboards
from src.services.attendance import marking
from src.services.classes import classes
from src.services.classes.enrollment import enroll
from src.services.rules.store import save_group

pytestmark = pytest.mark.asyncio

NOW = datetime(2027, 1, 10, 12, tzinfo=timezone.utc)


class FakeRedis:
    """The few Redis calls the dashboard cache makes, kept in a dict."""

    def __init__(self):
        self.values: dict[str, str] = {}

    def get(self, key):
        return self.values.get(key)

    def incr(self, key):
        self.values[key] = str(int(self.values.get(key, 0)) + 1)

    def setex(self, key, ttl, value):
        self.values[key] = value


@pytest.fixture
def redis():
    fake = FakeRedis()
    with patch("src.services.analytics.dashboard_cache._redis", return_value=fake):
        yield fake


async def add_user(db, org, role, user_id, first_name="Person"):
    db.add(User(
        id=user_id, username=f"user{user_id}", first_name=first_name, last_name="Test", email=f"user{user_id}@test.com",
        password="x", user_uuid=f"user_u{user_id}", creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(UserOrganization(user_id=user_id, org_id=org.id, role_id=role.id, creation_date=str(datetime.now()), update_date=str(datetime.now())))
    await db.commit()


async def running_class(db, admin_user, org, course, name="Evening"):
    klass = await classes.create_class(db, admin_user.id, org.id, name, course_uuid=course.course_uuid)
    await classes.set_status(db, admin_user.id, klass.class_uuid, "open")
    await classes.set_status(db, admin_user.id, klass.class_uuid, "running")
    return klass


async def add_session(db, klass, starts_at):
    session = ClassSession(
        org_id=klass.org_id, class_id=klass.id, session_uuid=f"session_{klass.id}_{starts_at.isoformat()}",
        starts_at=starts_at, ends_at=starts_at + timedelta(hours=1), status="scheduled", counts_for_attendance=True,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def make_teacher_of(db, org, user_role, user_id, klass):
    await add_user(db, org, user_role, user_id, "Teacher")
    db.add(ClassStaff(class_id=klass.id, user_id=user_id, org_id=org.id))
    await db.commit()


# ── scope ────────────────────────────────────────────────────────────────


async def test_dashboards_scoped_to_own_classes(db, org, admin_user, user_role, course):
    mine = await running_class(db, admin_user, org, course, "Mine")
    theirs = await running_class(db, admin_user, org, course, "Theirs")
    await make_teacher_of(db, org, user_role, 61, mine)

    own = await dashboards.class_dashboard(db, 61, mine.class_uuid, NOW)
    overview = await dashboards.org_dashboard(db, 61, org.id, NOW)
    with pytest.raises(HTTPException) as refused:
        await dashboards.class_dashboard(db, 61, theirs.class_uuid, NOW)

    assert own["name"] == "Mine"
    assert [c["name"] for c in overview["classes"]] == ["Mine"]
    assert "totals" not in overview
    assert refused.value.status_code == 403


async def test_a_student_gets_no_dashboard(db, org, admin_user, user_role, course):
    klass = await running_class(db, admin_user, org, course)
    await add_user(db, org, user_role, 41, "Student")
    await enroll(db, klass, 41, "staff")

    with pytest.raises(HTTPException) as on_class:
        await dashboards.class_dashboard(db, 41, klass.class_uuid, NOW)
    with pytest.raises(HTTPException) as on_org:
        await dashboards.org_dashboard(db, 41, org.id, NOW)

    assert (on_class.value.status_code, on_org.value.status_code) == (403, 403)


# ── the cache ────────────────────────────────────────────────────────────


async def test_cache_key_includes_scope(db, org, admin_user, user_role, course, redis):
    first = await running_class(db, admin_user, org, course, "First")
    second = await running_class(db, admin_user, org, course, "Second")
    await make_teacher_of(db, org, user_role, 61, first)
    await make_teacher_of(db, org, user_role, 62, second)

    await dashboards.class_dashboard(db, admin_user.id, first.class_uuid, NOW)
    await dashboards.class_dashboard(db, 61, first.class_uuid, NOW)
    as_first_teacher = await dashboards.org_dashboard(db, 61, org.id, NOW)
    as_second_teacher = await dashboards.org_dashboard(db, 62, org.id, NOW)
    as_admin = await dashboards.org_dashboard(db, admin_user.id, org.id, NOW)

    assert dashboard_cache.cache_key(1, 0, "class:a", "admin") != dashboard_cache.cache_key(1, 0, "class:a", "staff")
    assert dashboard_cache.cache_key(1, 0, "class:a", "admin") != dashboard_cache.cache_key(1, 0, "class:b", "admin")
    assert [c["name"] for c in as_first_teacher["classes"]] == ["First"]
    assert [c["name"] for c in as_second_teacher["classes"]] == ["Second"]
    assert {c["name"] for c in as_admin["classes"]} == {"First", "Second"}
    keys = [k for k in redis.values if k.startswith("dash:") and ":v" in k]
    assert any(f":staff:org:staff:61" in k for k in keys) and any(f":staff:org:staff:62" in k for k in keys)


async def test_a_fresh_figure_is_served_from_the_cache(db, org, admin_user, course, redis):
    klass = await running_class(db, admin_user, org, course)
    await dashboards.class_dashboard(db, admin_user.id, klass.class_uuid, NOW)

    with patch("src.services.analytics.dashboards._class_figures", side_effect=AssertionError("recomputed")):
        again = await dashboards.class_dashboard(db, admin_user.id, klass.class_uuid, NOW)

    assert again["class_uuid"] == klass.class_uuid


async def test_writes_invalidate_dashboard_cache(db, org, admin_user, user_role, course, redis):
    klass = await running_class(db, admin_user, org, course)
    await add_user(db, org, user_role, 41, "Student")
    await enroll(db, klass, 41, "staff", now=NOW - timedelta(days=30))
    session = await add_session(db, klass, NOW - timedelta(days=2))
    before_marking = await dashboards.class_dashboard(db, admin_user.id, klass.class_uuid, NOW)

    await marking.mark_session(db, admin_user.id, klass.class_uuid, session.session_uuid, [{"user_id": 41, "status": "present"}], now=NOW)
    after_marking = await dashboards.class_dashboard(db, admin_user.id, klass.class_uuid, NOW)

    assert before_marking["attendance_trend"][0]["percent"] is None
    assert after_marking["attendance_trend"][0]["percent"] == 100.0


# ── the figures ──────────────────────────────────────────────────────────


async def test_a_student_below_the_attendance_rule_is_at_risk(db, org, admin_user, user_role, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "Evening", course_uuid=course.course_uuid)
    await save_group(db, admin_user.id, "class", klass.class_uuid, "delivery", {"live_classes": True})
    await save_group(db, admin_user.id, "class", klass.class_uuid, "graduation", {"min_attendance_percent": 75})
    await classes.set_status(db, admin_user.id, klass.class_uuid, "open")
    await classes.set_status(db, admin_user.id, klass.class_uuid, "running")
    for student_id in (41, 42):
        await add_user(db, org, user_role, student_id, f"Student{student_id}")
        await enroll(db, klass, student_id, "staff", now=NOW - timedelta(days=30))
    sessions = [await add_session(db, klass, NOW - timedelta(days=days)) for days in (1, 2, 3, 4)]
    for session in sessions:
        db.add(AttendanceRecord(org_id=org.id, session_id=session.id, user_id=41, status="present", source="staff"))
        db.add(AttendanceRecord(org_id=org.id, session_id=session.id, user_id=42, status="present" if session is sessions[0] else "absent", source="staff"))
    await db.commit()

    figures = await dashboards.class_dashboard(db, admin_user.id, klass.class_uuid, NOW)

    assert figures["at_risk_total"] == 1
    assert figures["at_risk"][0]["user_id"] == 42
    assert "Attendance 25% is below 75%" in figures["at_risk"][0]["reasons"][0]


async def test_empty_dashboard_renders(db, org, admin_user):
    overview = await dashboards.org_dashboard(db, admin_user.id, org.id, NOW)

    assert overview["empty"] is True
    assert overview["classes"] == []
    assert overview["totals"] == {"active_students": 0, "certificates_issued": 0, "exceptions_waiting": 0}
    json.dumps(overview, default=str)
