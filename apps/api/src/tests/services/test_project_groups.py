"""Project groups and shared hand-ins (src/services/classes/project_groups.py)."""

import random
from datetime import datetime

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from src.db.courses.assignments import AssignmentUserSubmission, AssignmentUserSubmissionStatus
from src.db.project_groups import GroupSubmission, ProjectGroupMember
from src.db.user_organizations import UserOrganization
from src.db.users import User
from src.services.classes import classes, project_groups
from src.services.classes.enrollment import enroll
from src.services.rules.store import save_group

pytestmark = pytest.mark.asyncio


async def add_student(db, org, user_role, user_id, first_name):
    """A member of the institute (boilerplate, not a domain value)."""
    db.add(User(
        id=user_id, username=f"student{user_id}", first_name=first_name, last_name="Test",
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


async def class_with_students(db, org, admin_user, course, user_role, student_ids):
    klass = await classes.create_class(db, admin_user.id, org.id, "Evening", course_uuid=course.course_uuid)
    for user_id in student_ids:
        await add_student(db, org, user_role, user_id, f"Student{user_id}")
        await enroll(db, klass, user_id, "staff")
    return klass


# ── random allocation ────────────────────────────────────────────────────


@pytest.mark.parametrize("students, smallest, largest", [(10, 2, 4), (13, 2, 6), (7, 3, 4), (5, 5, 5)])
async def test_allocation_respects_size_limits(students, smallest, largest):
    groups = project_groups.plan_allocation(list(range(students)), smallest, largest, random.Random(1))

    assert sorted(m for g in groups for m in g) == list(range(students))
    assert all(smallest <= len(g) <= largest for g in groups)


async def test_allocation_explains_when_no_split_exists():
    with pytest.raises(ValueError) as explanation:
        project_groups.plan_allocation(list(range(7)), 4, 6, random.Random(1))

    assert "7 students cannot be split into groups of 4 to 6" in str(explanation.value)


async def test_staff_allocation_leaves_students_with_a_group_alone(db, org, admin_user, course, user_role):
    klass = await class_with_students(db, org, admin_user, course, user_role, [41, 42, 43, 44, 45])
    await save_group(db, admin_user.id, "class", klass.class_uuid, "groups", {"min_size": 2, "max_size": 3})
    first = await project_groups.create_group(db, admin_user.id, klass.class_uuid, "Chosen", [41, 42])

    made = await project_groups.allocate_randomly(db, admin_user.id, klass.class_uuid, random.Random(3))

    members = (await db.execute(select(ProjectGroupMember.user_id).where(ProjectGroupMember.group_id == first.id))).scalars().all()
    assert sorted(members) == [41, 42]
    assert len(made) == 1


# ── hand-ins ─────────────────────────────────────────────────────────────


async def test_ungrouped_student_cannot_submit(db, org, admin_user, course, user_role, assignment):
    await class_with_students(db, org, admin_user, course, user_role, [41])
    assignment.group_mode = True
    db.add(assignment)
    await db.commit()

    with pytest.raises(HTTPException) as refused:
        await project_groups.claim_group_hand_in(db, assignment, 41)

    assert refused.value.status_code == 403
    assert "Ask your teacher" in refused.value.detail


async def test_second_member_cannot_hand_in_after_the_group_has(db, org, admin_user, course, user_role, assignment):
    klass = await class_with_students(db, org, admin_user, course, user_role, [41, 42])
    await project_groups.create_group(db, admin_user.id, klass.class_uuid, "Pair", [41, 42])
    assignment.group_mode = True
    db.add(assignment)
    await db.commit()

    first = await project_groups.claim_group_hand_in(db, assignment, 41)
    with pytest.raises(HTTPException) as refused:
        await project_groups.claim_group_hand_in(db, assignment, 42)

    assert first.submitted_by == 41 and refused.value.status_code == 409
    assert len((await db.execute(select(GroupSubmission))).scalars().all()) == 1


async def test_concurrent_group_submit_makes_one(db, org, admin_user, course, user_role, assignment):
    klass = await class_with_students(db, org, admin_user, course, user_role, [41, 42])
    group = await project_groups.create_group(db, admin_user.id, klass.class_uuid, "Pair", [41, 42])
    assignment.group_mode = True
    db.add(assignment)
    await db.commit()
    await project_groups.claim_group_hand_in(db, assignment, 41)

    db.add(GroupSubmission(assignment_id=assignment.id, group_id=group.id, submitted_by=42, member_ids=[41, 42]))
    with pytest.raises(IntegrityError):
        await db.commit()
    await db.rollback()


async def test_an_ordinary_assignment_is_untouched(db, org, admin_user, course, user_role, assignment):
    await class_with_students(db, org, admin_user, course, user_role, [41])

    claim = await project_groups.claim_group_hand_in(db, assignment, 41)

    assert claim is None


# ── grades ───────────────────────────────────────────────────────────────


async def test_every_member_gets_the_group_grade_in_one_step(db, org, admin_user, course, user_role, assignment):
    klass = await class_with_students(db, org, admin_user, course, user_role, [41, 42, 43])
    await project_groups.create_group(db, admin_user.id, klass.class_uuid, "Trio", [41, 42, 43])
    assignment.group_mode = True
    db.add(assignment)
    await db.commit()
    claim = await project_groups.claim_group_hand_in(db, assignment, 41)
    handed_in = AssignmentUserSubmission(
        user_id=41, assignment_id=assignment.id, grade=85, assignmentusersubmission_uuid="aus_group",
        submission_status=AssignmentUserSubmissionStatus.GRADED, group_submission_id=claim.id,
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    )
    db.add(handed_in)
    await db.commit()

    await project_groups.share_group_grade(db, handed_in)

    rows = (await db.execute(select(AssignmentUserSubmission).where(AssignmentUserSubmission.assignment_id == assignment.id))).scalars().all()
    assert sorted((r.user_id, r.grade, r.submission_status.value) for r in rows) == [
        (41, 85, "GRADED"), (42, 85, "GRADED"), (43, 85, "GRADED"),
    ]


async def test_a_teachers_change_to_one_member_does_not_touch_the_others(db, org, admin_user, course, user_role, assignment):
    klass = await class_with_students(db, org, admin_user, course, user_role, [41, 42, 43])
    await project_groups.create_group(db, admin_user.id, klass.class_uuid, "Trio", [41, 42, 43])
    assignment.group_mode = True
    db.add(assignment)
    await db.commit()
    claim = await project_groups.claim_group_hand_in(db, assignment, 41)
    stamp = str(datetime.now())
    db.add(AssignmentUserSubmission(
        user_id=41, assignment_id=assignment.id, grade=85, assignmentusersubmission_uuid="aus_group",
        submission_status=AssignmentUserSubmissionStatus.GRADED, group_submission_id=claim.id, creation_date=stamp, update_date=stamp,
    ))
    await db.commit()
    submitter = (await db.execute(select(AssignmentUserSubmission).where(AssignmentUserSubmission.user_id == 41))).scalars().first()
    await project_groups.share_group_grade(db, submitter)
    member = (await db.execute(select(AssignmentUserSubmission).where(AssignmentUserSubmission.user_id == 42))).scalars().first()

    member.grade = 60
    db.add(member)
    await db.commit()
    await project_groups.share_group_grade(db, member)

    grades = {r.user_id: r.grade for r in (await db.execute(select(AssignmentUserSubmission))).scalars().all()}
    assert grades == {41: 85, 42: 60, 43: 85}


async def test_moved_member_keeps_grade(db, org, admin_user, course, user_role, assignment):
    klass = await class_with_students(db, org, admin_user, course, user_role, [41, 42, 43])
    await project_groups.create_group(db, admin_user.id, klass.class_uuid, "Pair", [41, 42])
    other = await project_groups.create_group(db, admin_user.id, klass.class_uuid, "Solo", [43])
    assignment.group_mode = True
    db.add(assignment)
    await db.commit()
    claim = await project_groups.claim_group_hand_in(db, assignment, 41)
    stamp = str(datetime.now())
    db.add(AssignmentUserSubmission(
        user_id=41, assignment_id=assignment.id, grade=85, assignmentusersubmission_uuid="aus_group",
        submission_status=AssignmentUserSubmissionStatus.GRADED, group_submission_id=claim.id, creation_date=stamp, update_date=stamp,
    ))
    await db.commit()

    await project_groups.set_members(db, admin_user.id, other.group_uuid, [43, 42])
    submitter = (await db.execute(select(AssignmentUserSubmission).where(AssignmentUserSubmission.user_id == 41))).scalars().first()
    await project_groups.share_group_grade(db, submitter)

    moved = (await db.execute(select(AssignmentUserSubmission).where(AssignmentUserSubmission.user_id == 42))).scalars().first()
    assert moved.grade == 85 and moved.submission_status == AssignmentUserSubmissionStatus.GRADED


# ── privacy ──────────────────────────────────────────────────────────────


async def test_group_work_is_private(db, org, admin_user, course, user_role, assignment):
    klass = await class_with_students(db, org, admin_user, course, user_role, [41, 42, 43])
    await project_groups.create_group(db, admin_user.id, klass.class_uuid, "Pair", [41, 42])
    await project_groups.create_group(db, admin_user.id, klass.class_uuid, "Solo", [43])
    assignment.group_mode = True
    db.add(assignment)
    await db.commit()

    as_student = await project_groups.groups_of_class(db, 41, klass.class_uuid)
    as_staff = await project_groups.groups_of_class(db, admin_user.id, klass.class_uuid)

    assert [g["name"] for g in as_student] == ["Pair"]
    assert sorted(g["name"] for g in as_staff) == ["No group yet", "Pair", "Solo"]


async def test_a_learner_in_no_group_cannot_read_group_work(db, org, admin_user, course, user_role, assignment):
    await class_with_students(db, org, admin_user, course, user_role, [41])
    assignment.group_mode = True
    db.add(assignment)
    await db.commit()

    with pytest.raises(HTTPException) as refused:
        await project_groups.read_group_work(db, 41, assignment.assignment_uuid)

    assert refused.value.status_code == 403


async def test_a_student_cannot_manage_groups(db, org, admin_user, course, user_role):
    klass = await class_with_students(db, org, admin_user, course, user_role, [41, 42])

    with pytest.raises(HTTPException) as refused:
        await project_groups.create_group(db, 41, klass.class_uuid, "Mine", [41, 42])

    assert refused.value.status_code == 403
