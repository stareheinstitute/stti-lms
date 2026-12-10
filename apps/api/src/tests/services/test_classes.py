"""Classes (02.02) and class enrollment (02.03)."""

from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from src.db.classes import ClassRep, TeachingClass
from src.db.courses.courses import Course
from src.db.trail_runs import TrailRun
from src.db.usergroup_user import UserGroupUser
from src.db.usergroups import UserGroup
from src.services.classes import classes, members, reps
from src.services.classes.enrollment import enroll, withdraw
from src.services.courses.courses import delete_course
from src.services.rules.store import save_group
from src.services.usergroups import codes, groups


async def test_class_targets_exactly_one_thing(db, org, admin_user, course):
    for targets in ({}, {"course_uuid": course.course_uuid, "path_uuid": "path_x"}):
        with pytest.raises(HTTPException) as refused:
            await classes.create_class(db, admin_user.id, org.id, "Evening", **targets)
        assert refused.value.status_code == 422

    # The database refuses it too.
    group = UserGroup(org_id=org.id, name="g", description="", usergroup_uuid="usergroup_g")
    db.add(group)
    await db.flush()
    db.add(TeachingClass(org_id=org.id, class_uuid="class_bad", name="Bad", usergroup_id=group.id))
    with pytest.raises(IntegrityError):
        await db.commit()
    await db.rollback()


async def test_instructor_creates_two_classes_only_for_a_course_they_teach(db, org, admin_user, regular_user, course):
    with pytest.raises(HTTPException) as refused:
        await classes.create_class(db, regular_user.id, org.id, "Mine", course_uuid=course.course_uuid)
    assert refused.value.status_code == 403

    await classes.create_class(db, admin_user.id, org.id, "Morning", course_uuid=course.course_uuid)
    await classes.create_class(db, admin_user.id, org.id, "Evening", course_uuid=course.course_uuid)

    listed = await classes.list_classes(db, admin_user.id, org.id)
    assert sorted(c["name"] for c in listed) == ["Evening", "Morning"]


async def test_class_dates_are_ordered(db, org, admin_user, course):
    with pytest.raises(HTTPException) as refused:
        await classes.create_class(
            db, admin_user.id, org.id, "Backwards", course_uuid=course.course_uuid,
            starts_on=date(2027, 3, 1), ends_on=date(2027, 2, 1),
        )

    assert refused.value.status_code == 422


@pytest.mark.parametrize(
    "path, refused_move",
    [
        ([], "running"),
        ([], "completed"),
        (["open"], "completed"),
        (["open", "running", "completed"], "open"),
        (["archived"], "draft"),
    ],
)
async def test_status_moves_follow_the_table(db, org, admin_user, course, path, refused_move):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    for status in path:
        await classes.set_status(db, admin_user.id, klass.class_uuid, status)

    with pytest.raises(HTTPException) as refused:
        await classes.set_status(db, admin_user.id, klass.class_uuid, refused_move)

    assert refused.value.status_code == 409


async def test_course_with_classes_cannot_be_deleted(db, org, admin_user, course, mock_request, bypass_rbac):
    await classes.create_class(db, admin_user.id, org.id, "January evening", course_uuid=course.course_uuid)

    with pytest.raises(HTTPException) as refused:
        await delete_course(mock_request, course.course_uuid, admin_user, db)

    assert refused.value.status_code == 409
    assert "January evening" in refused.value.detail
    assert await db.get(Course, course.id) is not None


async def test_class_group_is_managed_by_the_class(db, org, admin_user, regular_user, course, mock_request):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)

    with pytest.raises(HTTPException) as refused:
        await groups.add_members(
            mock_request, db, admin_user, klass.usergroup_id, groups.MembersBody(user_ids=[regular_user.id])
        )

    assert refused.value.status_code == 409


async def test_enroll_is_idempotent_and_starts_the_course(db, org, admin_user, regular_user, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)

    first = await enroll(db, klass, regular_user.id, "staff")
    second = await enroll(db, klass, regular_user.id, "staff")

    assert first.id == second.id
    members_of_group = (await db.execute(
        select(UserGroupUser).where(UserGroupUser.usergroup_id == klass.usergroup_id)
    )).scalars().all()
    assert [m.user_id for m in members_of_group] == [regular_user.id]
    runs = (await db.execute(select(TrailRun).where(TrailRun.user_id == regular_user.id))).scalars().all()
    assert [r.course_id for r in runs] == [course.id]


async def test_capacity_is_enforced(db, org, admin_user, regular_user, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "Small", course_uuid=course.course_uuid)
    await save_group(db, admin_user.id, "class", klass.class_uuid, "enrollment", {"capacity": 1})
    await enroll(db, klass, regular_user.id, "staff")

    with pytest.raises(HTTPException) as full:
        await enroll(db, klass, admin_user.id, "staff")

    assert full.value.detail == "This class is full"


async def test_window_applies_to_self_enrolment_only(db, org, admin_user, regular_user, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    await classes.set_status(db, admin_user.id, klass.class_uuid, "open")
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    await save_group(
        db, admin_user.id, "class", klass.class_uuid, "enrollment", {"self_enroll": True, "closes_at": yesterday}
    )

    with pytest.raises(HTTPException) as closed:
        await enroll(db, klass, regular_user.id, "self")
    by_staff = await enroll(db, klass, regular_user.id, "staff")

    assert closed.value.detail == "Enrollment has closed"
    assert by_staff.status == "active"


async def test_student_can_join_two_classes(db, org, admin_user, regular_user, course):
    morning = await classes.create_class(db, admin_user.id, org.id, "Morning", course_uuid=course.course_uuid)
    evening = await classes.create_class(db, admin_user.id, org.id, "Evening", course_uuid=course.course_uuid)

    await enroll(db, morning, regular_user.id, "staff")
    await enroll(db, evening, regular_user.id, "staff")

    runs = (await db.execute(select(TrailRun).where(TrailRun.user_id == regular_user.id))).scalars().all()
    assert len(runs) == 1  # progress is shared


async def test_withdrawal_removes_rep_role_and_group_membership(db, org, admin_user, regular_user, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    await enroll(db, klass, regular_user.id, "staff")
    await reps.add_rep(db, admin_user.id, klass.class_uuid, regular_user.id)

    record = await withdraw(db, klass, regular_user.id)

    assert record.status == "withdrawn"
    assert await db.get(ClassRep, (klass.id, regular_user.id)) is None
    detail = await classes.class_detail(db, admin_user.id, klass.class_uuid)
    assert detail["student_count"] == 0


async def test_a_student_joins_with_a_code_and_appears_on_the_roster(
    db, org, admin_user, regular_user, course, mock_request
):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    await classes.set_status(db, admin_user.id, klass.class_uuid, "open")
    code = await codes.create_code(mock_request, db, admin_user, klass.usergroup_id, codes.CodeBody())

    result = await codes.redeem(mock_request, db, regular_user, code["code"])

    assert result["status"] == "joined"
    detail = await classes.class_detail(db, admin_user.id, klass.class_uuid)
    assert [(s["email"], s["status"]) for s in detail["students"]] == [("regular@test.com", "active")]


async def test_import_adds_members_and_reports_strangers(db, org, admin_user, regular_user, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)

    results = await members.import_students(
        db, admin_user.id, klass.class_uuid, "email\nRegular@Test.com\nnobody@test.com\n"
    )

    assert results == [
        {"email": "regular@test.com", "result": "added"},
        {"email": "nobody@test.com", "result": "not_a_member"},
    ]


async def test_students_see_no_roster(db, org, admin_user, regular_user, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    await enroll(db, klass, regular_user.id, "staff")

    detail = await classes.class_detail(db, regular_user.id, klass.class_uuid)

    assert detail["students"] is None
    assert detail["my_status"] == "active"
