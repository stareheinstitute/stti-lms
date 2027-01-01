"""Required exercises for one learner: what is locked, why, and the course result.

The rules live in ``progress_gate`` (who blocks whom), ``course_result`` (the
weighted result) and ``requirements`` (which activities are required). This
module reads the learner's hand-ins and overrides and applies the locks to the
two read paths that already hold back drip content: the course tree and a
single activity, which also covers media, files and trail progress. Editors and
administrators are never blocked; the callers let them through first.

"Handed in" means a hand-in row that is submitted or graded. A group's hand-in
counts for every member it was made for, and a repository hand-in whose link
could not be read does not count.
"""

from typing import Optional

from sqlmodel import func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.courses.assignments import (
    Assignment,
    AssignmentTask,
    AssignmentTaskSubmission,
    AssignmentTaskTypeEnum,
    AssignmentUserSubmission,
    AssignmentUserSubmissionStatus,
)
from src.db.courses.drip import DripLockReason
from src.db.courses.gate_overrides import GateOverride
from src.db.project_groups import GroupSubmission
from src.db.users import AnonymousUser
from src.security.auth import resolve_acting_user_id
from src.services.ai.grading.queue import PROBLEM_KEY
from src.services.ai.grading.repository import RepositoryProblem, parse_github_link
from src.services.rules.scoring import percent_of
from src.services.courses.course_result import ProjectScore, course_result
from src.services.courses.progress_gate import GateItem, blockers_by_activity
from src.services.courses.requirements import ActivityRequirement, course_requirements

_HANDED_IN = (
    AssignmentUserSubmissionStatus.SUBMITTED,
    AssignmentUserSubmissionStatus.LATE,
    AssignmentUserSubmissionStatus.GRADED,
)


async def _unreadable_repository_assignments(db: AsyncSession, user_id: int, assignment_ids: list[int]) -> set[int]:
    """Assignments whose repository answer is missing, invalid or was found unreadable."""
    if not assignment_ids:
        return set()
    rows = (await db.execute(
        select(AssignmentTask.assignment_id, AssignmentTaskSubmission.task_submission)
        .join(AssignmentTaskSubmission, AssignmentTaskSubmission.assignment_task_id == AssignmentTask.id, isouter=True)
        .where(
            AssignmentTask.assignment_id.in_(assignment_ids),
            AssignmentTask.assignment_type == AssignmentTaskTypeEnum.REPOSITORY,
            (AssignmentTaskSubmission.user_id == user_id) | (AssignmentTaskSubmission.user_id.is_(None)),
        )
    )).all()
    bad = set()
    for assignment_id, answer in rows:
        answer = answer if isinstance(answer, dict) else {}
        link = answer.get("repository_url")
        if answer.get(PROBLEM_KEY) or not isinstance(link, str) or isinstance(parse_github_link(link), RepositoryProblem):
            bad.add(assignment_id)
    return bad


async def handed_in_activity_ids(db: AsyncSession, user_id: int, items: list[ActivityRequirement]) -> set[int]:
    by_assignment = {i.assignment_id: i.activity_id for i in items if i.assignment_id is not None}
    if not by_assignment:
        return set()
    own = set((await db.execute(
        select(AssignmentUserSubmission.assignment_id).where(
            AssignmentUserSubmission.user_id == user_id,
            AssignmentUserSubmission.assignment_id.in_(list(by_assignment)),
            AssignmentUserSubmission.submission_status.in_(_HANDED_IN),
        )
    )).scalars().all())
    for claim in (await db.execute(select(GroupSubmission).where(GroupSubmission.assignment_id.in_(list(by_assignment))))).scalars().all():
        if user_id in (claim.member_ids or []):
            own.add(claim.assignment_id)
    own -= await _unreadable_repository_assignments(db, user_id, list(own))
    return {by_assignment[a] for a in own}


async def _overridden_ids(db: AsyncSession, course_id: int, user_id: int) -> set[int]:
    rows = await db.execute(select(GateOverride.activity_id).where(GateOverride.course_id == course_id, GateOverride.user_id == user_id))
    return set(rows.scalars().all())


async def blockers_for(db: AsyncSession, course_id: int, user_id: int) -> dict[int, GateItem]:
    """activity id -> the required exercise locking it, for this learner."""
    items = await course_requirements(db, course_id)
    if not any(i.required for i in items):
        return {}
    ordered = [GateItem(i.activity_id, i.activity_uuid, i.name, i.required) for i in items]
    return blockers_by_activity(
        ordered, await handed_in_activity_ids(db, user_id, items), await _overridden_ids(db, course_id, user_id)
    )


def _reader_id(current_user) -> Optional[int]:
    return None if isinstance(current_user, AnonymousUser) else resolve_acting_user_id(current_user)


async def lock_activity_if_blocked(activity_read, course, current_user, db: AsyncSession) -> bool:
    """Single-activity read. Marks ``activity_read`` locked and returns True when
    unfinished required work comes before it."""
    user_id = _reader_id(current_user)
    if user_id is None:
        return False
    blocker = (await blockers_for(db, course.id, user_id)).get(activity_read.id)
    if blocker is None:
        return False
    _mark(activity_read, blocker)
    return True


def _mark(activity_read, blocker: GateItem) -> None:
    activity_read.is_locked = True
    activity_read.drip_reason = DripLockReason.REQUIRED_WORK.value
    activity_read.required_work_uuid = blocker.activity_uuid
    activity_read.required_work_name = blocker.name
    activity_read.content = {}
    activity_read.details = None


async def apply_required_work_to_chapters(chapters: list, course, current_user, db: AsyncSession) -> None:
    """Course tree read: lock every activity that follows unfinished required work."""
    user_id = _reader_id(current_user)
    if user_id is None or not chapters:
        return
    blockers = await blockers_for(db, course.id, user_id)
    for chapter in chapters:
        for activity in chapter.activities:
            if activity.id in blockers:
                _mark(activity, blockers[activity.id])


async def course_results_for(db: AsyncSession, course_id: int, user_ids: list[int]) -> dict[int, Optional[float]]:
    """Each learner's course result from required mini projects, in a fixed number of queries
    however many learners are asked for; quizzes never count."""
    projects = [i for i in await course_requirements(db, course_id) if i.required and i.kind == "project"]
    if not projects or not user_ids:
        return {user_id: None for user_id in user_ids}
    assignment_ids = [p.assignment_id for p in projects]
    assignments = {a.id: a for a in (await db.execute(select(Assignment).where(Assignment.id.in_(assignment_ids)))).scalars().all()}
    maximum = {aid: int(total or 0) for aid, total in (await db.execute(
        select(AssignmentTask.assignment_id, func.coalesce(func.sum(AssignmentTask.max_grade_value), 0))
        .where(AssignmentTask.assignment_id.in_(assignment_ids)).group_by(AssignmentTask.assignment_id)
    )).all()}
    graded = {(row.user_id, row.assignment_id): row for row in (await db.execute(
        select(AssignmentUserSubmission).where(
            AssignmentUserSubmission.assignment_id.in_(assignment_ids), AssignmentUserSubmission.user_id.in_(user_ids),
            AssignmentUserSubmission.submission_status == AssignmentUserSubmissionStatus.GRADED,
        )
    )).scalars().all()}
    results: dict[int, Optional[float]] = {}
    for user_id in user_ids:
        scores = []
        for project in projects:
            row, top = graded.get((user_id, project.assignment_id)), maximum.get(project.assignment_id, 0)
            counts = row is not None and not assignments[project.assignment_id].ungraded
            scores.append(ProjectScore(weight=project.weight, percent=percent_of(row.grade, top) if counts else None))
        results[user_id] = course_result(scores)
    return results


async def course_result_for(db: AsyncSession, course_id: int, user_id: int) -> Optional[float]:
    """The learner's course result from required mini projects; quizzes never count."""
    return (await course_results_for(db, course_id, [user_id]))[user_id]


async def learner_results(db: AsyncSession, course_id: int) -> list[dict]:
    """One row per enrolled learner for the staff gradebook: required work handed in,
    what is still locked, exercises staff released them from, and the course result.

    Reads each learner with the same functions the learner's own screen uses, so
    the two can never disagree. That is a few queries per learner, fine for a
    class; page it before using it on a course with thousands of learners.
    """
    from src.db.trail_runs import TrailRun
    from src.db.users import User

    items = await course_requirements(db, course_id)
    required = [i for i in items if i.required]
    learner_ids = sorted(set((await db.execute(select(TrailRun.user_id).where(TrailRun.course_id == course_id))).scalars().all()))
    rows = []
    for user_id in learner_ids:
        user = await db.get(User, user_id)
        if user is None:
            continue
        handed_in = await handed_in_activity_ids(db, user_id, items)
        released = await _overridden_ids(db, course_id, user_id)
        rows.append({
            "user_id": user_id,
            "name": f"{user.first_name} {user.last_name}".strip() or user.username,
            "required_total": len(required),
            "required_handed_in": sum(1 for i in required if i.activity_id in handed_in),
            "locked": len(await blockers_for(db, course_id, user_id)),
            "released_activity_uuids": [i.activity_uuid for i in required if i.activity_id in released],
            "course_result": await course_result_for(db, course_id, user_id),
        })
    return rows
