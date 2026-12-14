"""The teacher's grading queue: hand-ins still waiting for a grade, and a retry.

A hand-in waits here when nobody has graded it yet: the AI could not run, was
out of budget, or the assignment is in suggest mode. A teacher sees only the
courses they may edit, and retrying only re-queues work; it never grades.
"""

from fastapi import HTTPException, Request
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.courses.assignment_ai_grades import AssignmentAIGrade
from src.db.courses.assignments import (
    AIGradingModeEnum,
    Assignment,
    AssignmentTask,
    AssignmentTaskTypeEnum,
    AssignmentUserSubmission,
    AssignmentUserSubmissionStatus,
)
from src.db.courses.courses import Course
from src.db.users import User
from src.security.org_auth import require_org_membership
from src.security.rbac.rbac import authorization_verify_based_on_roles

_WAITING = (AssignmentUserSubmissionStatus.SUBMITTED, AssignmentUserSubmissionStatus.LATE)


async def _may_edit(request: Request, db: AsyncSession, user_id: int, course_uuid: str) -> bool:
    return bool(await authorization_verify_based_on_roles(request, user_id, "update", course_uuid, db))


async def waiting_hand_ins(request: Request, db: AsyncSession, user_id: int, org_id: int) -> list[dict]:
    """Hand-ins in ``org_id`` that still need a grade, in courses the user may edit."""
    await require_org_membership(user_id, org_id, db)
    rows = (await db.execute(
        select(AssignmentUserSubmission, Assignment, Course, User)
        .join(Assignment, Assignment.id == AssignmentUserSubmission.assignment_id)
        .join(Course, Course.id == Assignment.course_id)
        .join(User, User.id == AssignmentUserSubmission.user_id)
        .where(
            Assignment.org_id == org_id,
            Assignment.ungraded == False,  # noqa: E712
            AssignmentUserSubmission.submission_status.in_(_WAITING),
        )
        .order_by(AssignmentUserSubmission.update_date)
    )).all()
    allowed: dict[str, bool] = {}
    queue = []
    for hand_in, assignment, course, learner in rows:
        if course.course_uuid not in allowed:
            allowed[course.course_uuid] = await _may_edit(request, db, user_id, course.course_uuid)
        if not allowed[course.course_uuid]:
            continue
        ai_row = (await db.execute(select(AssignmentAIGrade).where(
            AssignmentAIGrade.assignment_id == assignment.id, AssignmentAIGrade.user_id == learner.id
        ))).scalars().first()
        queue.append({
            "assignment_uuid": assignment.assignment_uuid,
            "assignment_title": assignment.title,
            "course_uuid": course.course_uuid,
            "user_id": learner.id,
            "learner": " ".join(p for p in (learner.first_name, learner.last_name) if p) or learner.username,
            "handed_in_at": hand_in.update_date,
            "ai_mode": (assignment.ai_grading_mode or AIGradingModeEnum.SUGGEST).value,
            "ai_status": ai_row.status if ai_row else None,
            "ai_error": ai_row.error if ai_row else None,
        })
    return queue


async def retry_hand_in(request: Request, db: AsyncSession, user_id: int, assignment_uuid: str, learner_id: int) -> None:
    """Put one waiting hand-in back on the grading queue."""
    from src.services.jobs.queue import enqueue

    assignment = (await db.execute(select(Assignment).where(Assignment.assignment_uuid == assignment_uuid))).scalars().first()
    course = await db.get(Course, assignment.course_id) if assignment else None
    if assignment is None or course is None or not await _may_edit(request, db, user_id, course.course_uuid):
        raise HTTPException(status_code=404, detail="Hand-in not found")
    hand_in = (await db.execute(select(AssignmentUserSubmission).where(
        AssignmentUserSubmission.assignment_id == assignment.id, AssignmentUserSubmission.user_id == learner_id
    ))).scalars().first()
    if hand_in is None or hand_in.submission_status not in _WAITING:
        raise HTTPException(status_code=400, detail="This hand-in is not waiting for a grade")
    if assignment.ai_grading_mode == AIGradingModeEnum.OFF or assignment.ungraded:
        raise HTTPException(status_code=400, detail="Automatic grading is off for this assignment")
    has_repository = (await db.execute(select(AssignmentTask.id).where(
        AssignmentTask.assignment_id == assignment.id, AssignmentTask.assignment_type == AssignmentTaskTypeEnum.REPOSITORY
    ).limit(1))).first() is not None
    await enqueue(
        db, "repository_grading" if has_repository else "ai_grading",
        {"assignment_id": int(assignment.id), "user_id": learner_id},
    )
