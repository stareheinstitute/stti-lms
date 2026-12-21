"""Late work: the pure rules, the migration report and the learner's gate
(src/services/courses/activities/lateness.py and deadlines.py)."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from src.db.assignment_extensions import AssignmentExtension  # noqa: F401  (registers the table)
from src.db.user_organizations import UserOrganization
from src.services.classes import classes
from src.services.classes.enrollment import enroll
from src.services.courses.activities import deadlines
from src.services.courses.activities.lateness import (
    LateRules, apply_penalty, convert_legacy_due_dates, deadline_state, lateness, legacy_deadline, validate_extension,
)

pytestmark = pytest.mark.asyncio

DUE = datetime(2030, 3, 1, 12, 0, tzinfo=timezone.utc)


async def test_bad_due_date_is_reported_and_leaves_no_deadline():
    converted, unreadable = convert_legacy_due_dates([
        (1, "2030-03-01T12:00:00+00:00"), (2, "next Friday"), (3, ""), (4, None), (5, "2030-03-01"),
    ])

    assert sorted(converted) == [1, 5]
    assert unreadable == [(2, "next Friday")]
    assert legacy_deadline("next Friday") is None


async def test_a_date_without_a_time_means_the_end_of_that_day():
    due = legacy_deadline("2030-03-01T00:00:00+00:00"[:10])

    assert due == datetime(2030, 3, 2).astimezone().astimezone(timezone.utc)


async def test_grace_period_is_on_time():
    rules = LateRules(allow_late=False, grace_minutes=10)

    verdict = lateness(DUE + timedelta(minutes=10), DUE, rules)

    assert verdict.on_time and not verdict.refused


async def test_just_past_grace_is_late_and_counted_in_started_days():
    rules = LateRules(allow_late=True, grace_minutes=10, penalty_percent_per_day=10, max_penalty_percent=100)

    verdict = lateness(DUE + timedelta(days=1, minutes=1), DUE, rules)

    assert verdict.late_minutes == 1441 and verdict.penalty_percent == 20


async def test_penalty_is_capped_by_the_rules_and_never_drops_a_score_below_zero():
    rules = LateRules(allow_late=True, grace_minutes=0, penalty_percent_per_day=30, max_penalty_percent=50)

    verdict = lateness(DUE + timedelta(days=10), DUE, rules)

    assert verdict.penalty_percent == 50
    assert apply_penalty(80, verdict.penalty_percent) == 40
    assert apply_penalty(80, 250) == 0
    assert apply_penalty(0, 50) == 0


async def test_late_refused_when_disallowed():
    verdict = lateness(DUE + timedelta(hours=1), DUE, LateRules(allow_late=False, grace_minutes=1))

    assert verdict.refused


async def test_no_deadline_is_never_late():
    verdict = lateness(DUE + timedelta(days=900), None, LateRules(allow_late=False))

    assert verdict.on_time


async def test_an_extension_moves_the_deadline_for_that_learner():
    rules = LateRules(allow_late=False, grace_minutes=0)

    verdict = lateness(DUE + timedelta(hours=5), DUE, rules, extension_until=DUE + timedelta(hours=6))

    assert verdict.on_time


async def test_extension_cannot_shorten():
    with pytest.raises(ValueError):
        validate_extension(DUE, DUE - timedelta(hours=1))
    with pytest.raises(ValueError):
        validate_extension(DUE, DUE)
    validate_extension(DUE, DUE + timedelta(minutes=1))


async def test_gate_refuses_a_late_learner_without_late_rules(db, assignment, regular_user):
    assignment.due_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
    db.add(assignment)
    await db.commit()

    with pytest.raises(HTTPException) as refused:
        await deadlines.enforce_deadline(db, assignment, regular_user.id)

    assert refused.value.status_code == 403 and refused.value.detail == "Assignment deadline has passed"


async def test_gate_uses_the_late_rules_the_learner_enrolled_under(db, org, admin_user, regular_user, course, assignment):
    klass = await classes.create_class(db, admin_user.id, org.id, "Evening", course_uuid=course.course_uuid)
    enrollment = await enroll(db, klass, regular_user.id, "staff")
    enrollment.rules_snapshot = {"late_work": {"allow_late": True, "grace_minutes": 0, "penalty_percent_per_day": 10, "max_penalty_percent": 30}}
    db.add(enrollment)
    assignment.due_at = datetime(2030, 3, 1, 12, 0, tzinfo=timezone.utc)
    db.add(assignment)
    await db.commit()

    verdict = await deadlines.enforce_deadline(db, assignment, regular_user.id, now=datetime(2030, 3, 2, 13, 0, tzinfo=timezone.utc))

    assert verdict.late_minutes == 1500 and verdict.penalty_percent == 20


async def test_extension_needs_a_reason_and_a_later_time(db, assignment, admin_user, regular_user):
    assignment.due_at = DUE
    db.add(assignment)
    await db.commit()

    with pytest.raises(HTTPException) as no_reason:
        await deadlines.grant_extension(db, admin_user.id, assignment, regular_user.id, DUE + timedelta(days=1), "  ")
    with pytest.raises(HTTPException) as shorter:
        await deadlines.grant_extension(db, admin_user.id, assignment, regular_user.id, DUE - timedelta(days=1), "Ill")

    assert no_reason.value.status_code == 422 and shorter.value.status_code == 422


async def test_extension_is_per_student(db, assignment, admin_user, regular_user):
    assignment.due_at = DUE
    db.add(assignment)
    await db.commit()
    await deadlines.grant_extension(db, admin_user.id, assignment, regular_user.id, DUE + timedelta(days=2), "Ill")
    late = DUE + timedelta(days=1)

    helped = await deadlines.enforce_deadline(db, assignment, regular_user.id, now=late)
    with pytest.raises(HTTPException):
        await deadlines.enforce_deadline(db, assignment, admin_user.id, now=late)

    assert helped.on_time


async def test_deadline_state_is_open_before_the_deadline_and_closed_after_it_when_late_work_is_off():
    rules = LateRules(allow_late=False, grace_minutes=1)

    before = deadline_state(DUE - timedelta(hours=2), DUE, rules)
    after = deadline_state(DUE + timedelta(hours=2), DUE, rules)

    assert before["state"] == "open" and before["penalty_percent"] == 0
    assert after["state"] == "closed"


async def test_deadline_state_is_late_with_its_cost_when_late_work_is_allowed():
    rules = LateRules(allow_late=True, grace_minutes=0, penalty_percent_per_day=10, max_penalty_percent=40)

    state = deadline_state(DUE + timedelta(hours=5), DUE, rules)

    assert state["state"] == "late"
    assert state["late_minutes"] == 300 and state["penalty_percent"] == 10
    assert state["max_penalty_percent"] == 40


async def test_deadline_state_follows_an_extension_and_reports_no_deadline_when_there_is_none():
    rules = LateRules(allow_late=False, grace_minutes=1)
    extended = DUE + timedelta(days=3)

    during = deadline_state(DUE + timedelta(days=1), DUE, rules, extended)
    nothing = deadline_state(DUE, None, rules)

    assert during["state"] == "open" and during["deadline"] == extended.isoformat()
    assert nothing["state"] == "no_deadline" and nothing["deadline"] is None
