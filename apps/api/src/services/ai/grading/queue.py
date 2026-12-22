"""Grades repository hand-ins in the background, one learner at a time.

Why a job and not the request: reading a repository calls GitHub and grading
calls a model, and both can be slow, rate limited or down. The learner's
hand-in must succeed regardless, and a grade must never be lost to a bad hour.

One run of ``run_repository_grading`` does, in order:

1. Read each repository task's link once and store what was read (pinned to a
   commit) inside the task submission, so retries grade the same files.
2. Check the shared daily model budget has room (each model call is counted
   when it is made, see ``quota.charge_free_call``). Out of budget means
   the job is put back for the next UTC day, not failed.
3. Hand the submission to the normal AI grader. In SUGGEST mode this stops
   after step 1: a teacher asks for the grade.

Anything that cannot finish is retried up to ``MAX_ATTEMPTS`` times, five
minutes apart; after that the submission is left for a teacher and the course
graders are told. A grade a teacher already gave is never touched.

The job is safe to run twice: the snapshot is only written when absent and the
grader refuses to overwrite a finished grade.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm.attributes import flag_modified
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.courses.assignments import AssignmentTaskTypeEnum
from src.db.courses.assignment_ai_grades import AIGradeStatusEnum
from src.services.ai.grading.repository import (
    SNAPSHOT_KEY,
    RepositoryMaterial,
    RepositoryProblem,
    fetch_repository,
    snapshot_of,
)
from src.services.ai.quota import DailyQuota, DatabaseCounterStore, daily_limit_from_environment

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_DELAY = timedelta(minutes=5)
PROBLEM_KEY = "repository_problem"
JOB_KIND = "repository_grading"


def _github_token() -> Optional[str]:
    import os

    return os.environ.get("STTIHUB_GITHUB_TOKEN") or None


async def _requeue(db: AsyncSession, payload: dict, run_after: datetime, *, attempt: int) -> None:
    from src.services.jobs.queue import enqueue

    await enqueue(db, JOB_KIND, {**payload, "attempt": attempt}, run_after=run_after)


async def _park(db: AsyncSession, ctx, reason: str) -> None:
    """Leave the submission for a teacher and say so."""
    from src.services.notifications.emit import emit_admin

    await emit_admin(
        db, "grading_needs_review", org_id=int(ctx.org.id),
        title=ctx.assignment.title, course_uuid=ctx.course.course_uuid, reason=reason,
    )


async def _read_repository_tasks(db: AsyncSession, ctx, user_id: int) -> Optional[RepositoryProblem]:
    """Store a snapshot for each repository task that lacks one. Returns the
    first problem met (a deferral or a link that cannot be graded)."""
    from src.services.courses.activities.assignment_ai_grading import _task_submissions

    submissions = await _task_submissions(db, ctx.tasks, user_id)
    for task in ctx.tasks:
        if task.assignment_type != AssignmentTaskTypeEnum.REPOSITORY:
            continue
        stored = submissions.get(task.id)
        data = dict(stored.task_submission) if stored is not None and isinstance(stored.task_submission, dict) else {}
        if stored is None or isinstance(data.get(SNAPSHOT_KEY), dict):
            continue
        result = await fetch_repository(
            str(data.get("repository_url") or ""), token=_github_token(), pinned_commit=data.get("pinned_commit")
        )
        if isinstance(result, RepositoryProblem):
            if result.kind != "deferred":
                data[PROBLEM_KEY] = result.message
                stored.task_submission = data
                flag_modified(stored, "task_submission")
                db.add(stored)
                await db.commit()
            return result
        data[SNAPSHOT_KEY] = snapshot_of(result)
        data["pinned_commit"] = result.commit_sha
        data.pop(PROBLEM_KEY, None)
        stored.task_submission = data
        flag_modified(stored, "task_submission")
        db.add(stored)
        await db.commit()
    return None


async def run_repository_grading(db: AsyncSession, payload: dict) -> None:
    from src.services.courses.activities.assignment_ai_grading import (
        _HANDED_IN, _load_ctx, _user_submission, run_auto_ai_grading,
    )
    from src.db.courses.assignments import AIGradingModeEnum

    attempt = int(payload.get("attempt", 1))
    assignment_id, user_id = int(payload["assignment_id"]), int(payload["user_id"])
    ctx = await _load_ctx(db, assignment_id=assignment_id)
    user_sub = await _user_submission(db, assignment_id, user_id)
    if user_sub.submission_status not in _HANDED_IN:
        return  # a teacher got there first, or it was reopened

    problem = await _read_repository_tasks(db, ctx, user_id)
    if problem is not None and problem.kind == "deferred":
        await _requeue(db, payload, problem.retry_at or datetime.now(timezone.utc) + RETRY_DELAY, attempt=attempt)
        return
    if problem is not None:
        await _park(db, ctx, problem.message)
        return
    if ctx.assignment.ai_grading_mode != AIGradingModeEnum.AUTO or ctx.assignment.ungraded:
        return

    quota = DailyQuota(DatabaseCounterStore(db), daily_limit_from_environment())
    if not await quota.has_room():
        await _requeue(db, payload, quota.next_reset(), attempt=attempt)
        return

    row = await run_auto_ai_grading(assignment_id, user_id, db)
    if row is not None and row.status in (AIGradeStatusEnum.APPLIED.value, AIGradeStatusEnum.DRAFT.value):
        return
    if attempt >= MAX_ATTEMPTS:
        await _park(db, ctx, "The automatic grader could not grade this hand-in.")
        return
    await _requeue(db, payload, datetime.now(timezone.utc) + RETRY_DELAY, attempt=attempt + 1)
