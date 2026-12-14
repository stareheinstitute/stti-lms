"""Project groups: who works together, and the hand-in they share.

Staff of a class make groups by hand or let ``allocate_randomly`` split the
students who have none yet. Group sizes come from the class's ``groups`` rules.
For an assignment with ``group_mode`` on, a learner must be in a group to hand
in, one member hands in for everyone, and grading the group's hand-in gives
every member who was in the group at that moment the same grade, in one commit.
A teacher can then change one member's grade without touching the others.

Privacy: students see only their own group and its work. Staff of the class see
every group.
"""

import random
from typing import Optional
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import ClassEnrollment, TeachingClass
from src.db.courses.assignments import Assignment, AssignmentUserSubmission, AssignmentUserSubmissionStatus
from src.db.project_groups import GroupSubmission, ProjectGroup, ProjectGroupMember
from src.db.users import User
from src.services.classes import access
from src.services.rules.store import effective_for_class


def plan_allocation(user_ids: list[int], min_size: int, max_size: int, rng: Optional[random.Random] = None) -> list[list[int]]:
    """Split ``user_ids`` into the fewest groups whose sizes all lie in
    ``[min_size, max_size]``, as even as possible. Raises ``ValueError`` with an
    explanation when no split exists (for example 7 students with sizes 4 to 6)."""
    count = len(user_ids)
    if count == 0:
        return []
    fewest = -(-count // max_size)
    most = count // min_size
    if fewest > most:
        raise ValueError(
            f"{count} students cannot be split into groups of {min_size} to {max_size}. "
            "Change the group sizes in the class rules or make some groups by hand."
        )
    shuffled = list(user_ids)
    (rng or random.Random()).shuffle(shuffled)
    base, extra = divmod(count, fewest)
    groups, start = [], 0
    for index in range(fewest):
        size = base + (1 if index < extra else 0)
        groups.append(shuffled[start:start + size])
        start += size
    return groups


async def _active_student_ids(db: AsyncSession, klass: TeachingClass) -> list[int]:
    rows = await db.execute(select(ClassEnrollment.user_id).where(ClassEnrollment.class_id == klass.id, ClassEnrollment.status == "active"))
    return list(rows.scalars().all())


async def _grouped_ids(db: AsyncSession, class_id: int) -> set[int]:
    rows = await db.execute(select(ProjectGroupMember.user_id).where(ProjectGroupMember.class_id == class_id))
    return set(rows.scalars().all())


async def _sizes(db: AsyncSession, klass: TeachingClass) -> tuple[int, int]:
    rules = (await effective_for_class(db, klass))["groups"]
    return rules["min_size"], rules["max_size"]


async def create_group(db: AsyncSession, actor_id: int, class_uuid: str, name: str, user_ids: list[int]) -> ProjectGroup:
    klass = await access.require_class_staff(db, actor_id, class_uuid)
    if not name.strip():
        raise HTTPException(status_code=422, detail="Give the group a name")
    _, largest = await _sizes(db, klass)
    if len(set(user_ids)) > largest:
        raise HTTPException(status_code=422, detail=f"A group can have at most {largest} members")
    students = set(await _active_student_ids(db, klass))
    if not set(user_ids) <= students:
        raise HTTPException(status_code=422, detail="Only students of this class can be put in a group")
    group = ProjectGroup(org_id=klass.org_id, class_id=klass.id, group_uuid=f"group_{uuid4()}", name=name.strip()[:120])
    db.add(group)
    await db.flush()
    await _place(db, group, set(user_ids))
    await db.commit()
    await db.refresh(group)
    return group


async def _place(db: AsyncSession, group: ProjectGroup, user_ids: set[int]) -> None:
    """Make ``user_ids`` the members of ``group``, taking them out of any other group of the class."""
    await db.execute(delete(ProjectGroupMember).where(ProjectGroupMember.class_id == group.class_id, ProjectGroupMember.user_id.in_(user_ids)))
    await db.execute(delete(ProjectGroupMember).where(ProjectGroupMember.group_id == group.id))
    for user_id in user_ids:
        db.add(ProjectGroupMember(group_id=group.id, user_id=user_id, class_id=group.class_id))


async def set_members(db: AsyncSession, actor_id: int, group_uuid: str, user_ids: list[int]) -> ProjectGroup:
    group = (await db.execute(select(ProjectGroup).where(ProjectGroup.group_uuid == group_uuid))).scalars().first()
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    klass = await access.require_class_staff(db, actor_id, (await db.get(TeachingClass, group.class_id)).class_uuid)
    _, largest = await _sizes(db, klass)
    if len(set(user_ids)) > largest:
        raise HTTPException(status_code=422, detail=f"A group can have at most {largest} members")
    if not set(user_ids) <= set(await _active_student_ids(db, klass)):
        raise HTTPException(status_code=422, detail="Only students of this class can be put in a group")
    await _place(db, group, set(user_ids))
    await db.commit()
    return group


async def allocate_randomly(db: AsyncSession, actor_id: int, class_uuid: str, rng: Optional[random.Random] = None) -> list[ProjectGroup]:
    """Put every student who has no group into new groups, sized by the class rules."""
    klass = await access.require_class_staff(db, actor_id, class_uuid)
    smallest, largest = await _sizes(db, klass)
    waiting = [uid for uid in await _active_student_ids(db, klass) if uid not in await _grouped_ids(db, klass.id)]
    try:
        plan = plan_allocation(waiting, smallest, largest, rng)
    except ValueError as explanation:
        raise HTTPException(status_code=422, detail=str(explanation))
    existing = len((await db.execute(select(ProjectGroup.id).where(ProjectGroup.class_id == klass.id))).scalars().all())
    made = []
    for offset, members in enumerate(plan, start=1):
        group = ProjectGroup(org_id=klass.org_id, class_id=klass.id, group_uuid=f"group_{uuid4()}", name=f"Group {existing + offset}")
        db.add(group)
        await db.flush()
        await _place(db, group, set(members))
        made.append(group)
    await db.commit()
    return made


async def _members_of(db: AsyncSession, group_id: int) -> list[dict]:
    rows = await db.execute(
        select(User.id, User.first_name, User.last_name, User.username)
        .join(ProjectGroupMember, ProjectGroupMember.user_id == User.id)
        .where(ProjectGroupMember.group_id == group_id)
        .order_by(User.first_name)
    )
    return [{"user_id": uid, "name": " ".join(p for p in (first, last) if p) or username} for uid, first, last, username in rows.all()]


async def groups_of_class(db: AsyncSession, user_id: int, class_uuid: str) -> list[dict]:
    """Staff: every group of the class. A student: only the group they are in."""
    klass, is_staff = await access.require_class_member(db, user_id, class_uuid)
    query = select(ProjectGroup).where(ProjectGroup.class_id == klass.id).order_by(ProjectGroup.name)
    if not is_staff:
        query = query.join(ProjectGroupMember, ProjectGroupMember.group_id == ProjectGroup.id).where(ProjectGroupMember.user_id == user_id)
    groups = (await db.execute(query)).scalars().all()
    shown = [{"group_uuid": g.group_uuid, "name": g.name, "members": await _members_of(db, g.id)} for g in groups]
    if is_staff:
        grouped = await _grouped_ids(db, klass.id)
        shown.append({"group_uuid": None, "name": "No group yet", "members": [
            m for m in (await _names(db, [u for u in await _active_student_ids(db, klass) if u not in grouped]))
        ]})
    return shown


async def _names(db: AsyncSession, user_ids: list[int]) -> list[dict]:
    if not user_ids:
        return []
    rows = await db.execute(select(User.id, User.first_name, User.last_name, User.username).where(User.id.in_(user_ids)))
    return [{"user_id": uid, "name": " ".join(p for p in (first, last) if p) or username} for uid, first, last, username in rows.all()]


async def group_of_learner(db: AsyncSession, user_id: int, assignment: Assignment) -> Optional[ProjectGroup]:
    """The group the learner works in for this assignment's course, if any."""
    found = await db.execute(
        select(ProjectGroup)
        .join(ProjectGroupMember, ProjectGroupMember.group_id == ProjectGroup.id)
        .join(TeachingClass, TeachingClass.id == ProjectGroup.class_id)
        .where(ProjectGroupMember.user_id == user_id, TeachingClass.course_id == assignment.course_id)
    )
    return found.scalars().first()


async def claim_group_hand_in(db: AsyncSession, assignment: Assignment, user_id: int) -> Optional[GroupSubmission]:
    """Called when a learner hands in. ``None`` for an ordinary assignment.

    For a group assignment: refuses a learner with no group, and refuses a second
    member once the group has handed in. The unique (assignment, group) row is
    what makes two simultaneous hand-ins produce one.
    """
    if not assignment.group_mode:
        return None
    group = await group_of_learner(db, user_id, assignment)
    if group is None:
        raise HTTPException(status_code=403, detail="This is group work. Ask your teacher to put you in a group.")
    claim = await _claim_of(db, assignment.id, group.id)
    if claim is None:
        member_ids = [m["user_id"] for m in await _members_of(db, group.id)]
        db.add(GroupSubmission(assignment_id=assignment.id, group_id=group.id, submitted_by=user_id, member_ids=member_ids))
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            claim = await _claim_of(db, assignment.id, group.id)
        else:
            claim = await _claim_of(db, assignment.id, group.id)
    await db.refresh(assignment)
    if claim.submitted_by != user_id:
        raise HTTPException(status_code=409, detail="Your group has already handed this in.")
    return claim


async def _claim_of(db: AsyncSession, assignment_id: int, group_id: int) -> Optional[GroupSubmission]:
    query = select(GroupSubmission).where(GroupSubmission.assignment_id == assignment_id, GroupSubmission.group_id == group_id)
    return (await db.execute(query)).scalars().first()


async def share_group_grade(db: AsyncSession, graded: AssignmentUserSubmission) -> None:
    """After the group's own hand-in is graded, give every member the same result.

    Does nothing for an ordinary hand-in, or for a member's row (a teacher's
    change to one member must stand). All members are written in one commit.
    """
    if graded.group_submission_id is None:
        return
    claim = await db.get(GroupSubmission, graded.group_submission_id)
    if claim is None or claim.submitted_by != graded.user_id:
        return
    now = graded.update_date
    for member_id in claim.member_ids:
        if member_id == graded.user_id:
            continue
        row = (await db.execute(select(AssignmentUserSubmission).where(
            AssignmentUserSubmission.assignment_id == graded.assignment_id, AssignmentUserSubmission.user_id == member_id
        ))).scalars().first()
        if row is None:
            row = AssignmentUserSubmission(
                user_id=member_id, assignment_id=graded.assignment_id, grade=0,
                assignmentusersubmission_uuid=f"assignmentusersubmission_{uuid4()}", creation_date=now, update_date=now,
            )
        row.grade = graded.grade
        row.overall_feedback = graded.overall_feedback
        row.submission_status = graded.submission_status
        row.group_submission_id = claim.id
        row.update_date = now
        db.add(row)
    await db.commit()
    await db.refresh(graded)


async def read_group_work(db: AsyncSession, user_id: int, assignment_uuid: str) -> dict:
    """The learner's group, its hand-in and their own result. A learner outside
    any group (or in another one) gets 403; nobody reads another group's work."""
    assignment = (await db.execute(select(Assignment).where(Assignment.assignment_uuid == assignment_uuid))).scalars().first()
    if assignment is None or not assignment.group_mode:
        raise HTTPException(status_code=404, detail="Assignment not found")
    group = await group_of_learner(db, user_id, assignment)
    if group is None:
        raise HTTPException(status_code=403, detail="This is group work. Ask your teacher to put you in a group.")
    claim = await _claim_of(db, assignment.id, group.id)
    mine = (await db.execute(select(AssignmentUserSubmission).where(
        AssignmentUserSubmission.assignment_id == assignment.id, AssignmentUserSubmission.user_id == user_id
    ))).scalars().first()
    return {
        "group": {"group_uuid": group.group_uuid, "name": group.name, "members": await _members_of(db, group.id)},
        "handed_in_by": claim.submitted_by if claim else None,
        "my_status": mine.submission_status.value if mine else AssignmentUserSubmissionStatus.PENDING.value,
        "my_grade": mine.grade if mine and mine.submission_status == AssignmentUserSubmissionStatus.GRADED else None,
    }
