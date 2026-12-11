"""The settings engine (02.04)."""

import pytest
from fastapi import HTTPException
from sqlmodel import select

from src.db.classes import ClassEnrollment
from src.db.rules import RulesApplication
from src.services.classes import classes
from src.services.classes.enrollment import enroll
from src.services.rules import store
from src.services.rules.settings import clean_layer, resolve_settings


@pytest.mark.parametrize(
    "layers, expected_pass_mark",
    [
        ([], 50),
        ([{"assessment": {"pass_mark": 60}}], 60),
        ([{"assessment": {"pass_mark": 60}}, {"assessment": {"pass_mark": 70}}], 70),
        ([{"assessment": {"pass_mark": 60}}, {"assessment": {"pass_mark": 70}}, {"assessment": {"pass_mark": 80}}], 80),
        ([{"assessment": {"pass_mark": 60}}, {}, {"assessment": {"ai_grading_mode": "off"}}], 60),
    ],
)
def test_later_layers_win_and_unset_values_pass_through(layers, expected_pass_mark):
    assert resolve_settings(layers)["assessment"]["pass_mark"] == expected_pass_mark


def test_defaults_fill_missing_values():
    resolved = resolve_settings([])

    assert resolved["late_work"] == {
        "allow_late": False, "grace_minutes": 1, "penalty_percent_per_day": 0, "max_penalty_percent": 100,
    }
    assert resolved["delivery"]["timezone"] == "Africa/Nairobi"
    assert resolved["enrollment"]["capacity"] is None


@pytest.mark.parametrize(
    "layer",
    [
        {"graduation": {"min_attendance_percent": 101}},
        {"late_work": {"penalty_percent_per_day": -1}},
        {"enrollment": {"capacity": 0}},
        {"groups": {"min_size": 5, "max_size": 2}},
        {"delivery": {"timezone": "Mars/Olympus"}},
        {"assessment": {"pas_mark": 50}},
        {"billing": {}},
    ],
)
def test_rules_reject_out_of_range(layer):
    with pytest.raises(ValueError):
        clean_layer(layer)


async def test_admin_only_groups_are_protected(db, org, admin_user, regular_user, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    await classes.add_staff(db, admin_user.id, klass.class_uuid, regular_user.id)

    saved = await store.save_group(db, regular_user.id, "class", klass.class_uuid, "assessment", {"pass_mark": 65})
    with pytest.raises(HTTPException) as refused:
        await store.save_group(db, regular_user.id, "class", klass.class_uuid, "enrollment", {"capacity": 5})

    assert saved["effective"]["assessment"]["pass_mark"] == 65
    assert "enrollment" not in saved["editable_groups"]
    assert refused.value.status_code == 403


async def test_students_cannot_read_or_set_rules(db, org, admin_user, regular_user, course):
    for scope, key in (("org", str(org.id)), ("course", course.course_uuid)):
        with pytest.raises(HTTPException) as refused:
            await store.get_rules(db, regular_user.id, scope, key)
        assert refused.value.status_code == 403


async def test_class_shows_what_it_inherits(db, org, admin_user, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    await store.save_group(db, admin_user.id, "org", str(org.id), "assessment", {"pass_mark": 60})
    await store.save_group(db, admin_user.id, "course", course.course_uuid, "late_work", {"allow_late": True})

    rules = await store.get_rules(db, admin_user.id, "class", klass.class_uuid)

    assert rules["own"] == {}
    assert rules["inherited"]["assessment"]["pass_mark"] == 60
    assert rules["effective"]["late_work"]["allow_late"] is True


async def test_clearing_a_group_inherits_it_again(db, org, admin_user):
    await store.save_group(db, admin_user.id, "org", str(org.id), "assessment", {"pass_mark": 60})

    cleared = await store.save_group(db, admin_user.id, "org", str(org.id), "assessment", {})

    assert cleared["own"] == {}
    assert cleared["effective"]["assessment"]["pass_mark"] == 50


async def test_snapshot_does_not_change_silently_and_apply_to_current_is_recorded(
    db, org, admin_user, regular_user, course
):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    await enroll(db, klass, regular_user.id, "staff")
    await store.save_group(db, admin_user.id, "class", klass.class_uuid, "assessment", {"pass_mark": 90})
    query = select(ClassEnrollment).where(ClassEnrollment.user_id == regular_user.id)

    before = (await db.execute(query)).scalars().one().rules_snapshot["assessment"]["pass_mark"]
    changed = await store.apply_to_current_students(db, admin_user.id, klass.class_uuid)
    after = (await db.execute(query)).scalars().one().rules_snapshot["assessment"]["pass_mark"]

    assert (before, changed, after) == (50, 1, 90)
    record = (await db.execute(select(RulesApplication))).scalars().one()
    assert (record.applied_by, record.students) == (admin_user.id, 1)
    assert record.applied_at is not None
