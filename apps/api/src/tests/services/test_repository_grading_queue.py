"""Repository hand-ins graded by the background job
(src/services/ai/grading/queue.py and the repository answer rules)."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlmodel import select

from src.db.courses.assignments import (
    AIGradingModeEnum,
    AssignmentTaskSubmission,
    AssignmentTaskTypeEnum,
    AssignmentUserSubmissionStatus,
)
from src.services.ai.grading import queue as job
from src.services.ai.grading.repository import RepositoryFile, RepositoryMaterial, RepositoryProblem
from src.services.courses.activities.assignments import _accept_repository_answer

pytestmark = pytest.mark.asyncio

LINK = "https://github.com/student/site"
NEXT_RESET = datetime(2030, 1, 2, tzinfo=timezone.utc)


def _material(sha="a" * 40):
    return RepositoryMaterial(
        owner="student", repo="site", commit_sha=sha, default_branch="main",
        files=[RepositoryFile("README.md", "# My site")],
    )


@pytest.fixture
async def repository_hand_in(db, assignment, assignment_task, user_submission, task_submission):
    assignment_task.assignment_type = AssignmentTaskTypeEnum.REPOSITORY
    assignment.ai_grading_mode = AIGradingModeEnum.AUTO
    task_submission.task_submission = {"repository_url": LINK}
    user_submission.submission_status = AssignmentUserSubmissionStatus.SUBMITTED
    db.add_all([assignment, assignment_task, task_submission, user_submission])
    await db.commit()
    return SimpleNamespace(assignment=assignment, task_submission=task_submission, user_submission=user_submission)


@pytest.fixture
def world(monkeypatch):
    """GitHub, the daily budget, the grader, the queue and notifications, faked."""
    w = SimpleNamespace(
        fetch=AsyncMock(return_value=_material()),
        requeue=AsyncMock(),
        park=AsyncMock(),
        grade=AsyncMock(return_value=SimpleNamespace(status="APPLIED")),
    )
    monkeypatch.setattr(job, "fetch_repository", w.fetch)
    monkeypatch.setattr(job, "_requeue", w.requeue)
    monkeypatch.setattr(job, "_park", w.park)
    monkeypatch.setattr(
        "src.services.courses.activities.assignment_ai_grading.run_auto_ai_grading", w.grade
    )
    return w


def _payload(hand_in, attempt=1):
    return {"assignment_id": hand_in.assignment.id, "user_id": hand_in.user_submission.user_id, "attempt": attempt}


async def test_repository_is_read_once_pinned_and_graded(db, repository_hand_in, world):
    await job.run_repository_grading(db, _payload(repository_hand_in))

    await db.refresh(repository_hand_in.task_submission)
    stored = repository_hand_in.task_submission.task_submission
    assert stored["pinned_commit"] == "a" * 40
    assert stored["repository_snapshot"]["files"] == [{"path": "README.md", "content": "# My site"}]
    world.grade.assert_awaited_once()
    world.requeue.assert_not_called()


async def test_a_retry_grades_the_same_files_without_reading_again(db, repository_hand_in, world):
    await job.run_repository_grading(db, _payload(repository_hand_in))
    await job.run_repository_grading(db, _payload(repository_hand_in, attempt=2))

    assert world.fetch.await_count == 1


async def test_rate_limited_github_puts_the_job_back_for_later(db, repository_hand_in, world):
    retry_at = datetime(2030, 1, 1, 12, 15, tzinfo=timezone.utc)
    world.fetch.return_value = RepositoryProblem("deferred", "wait", retry_at)

    await job.run_repository_grading(db, _payload(repository_hand_in))

    world.requeue.assert_awaited_once()
    assert world.requeue.await_args.args[2] == retry_at
    assert world.requeue.await_args.kwargs["attempt"] == 1
    world.grade.assert_not_called()


async def test_a_link_that_cannot_be_read_goes_to_a_teacher_with_the_reason_kept(db, repository_hand_in, world):
    world.fetch.return_value = RepositoryProblem("not_found", "We could not find that repository.")

    await job.run_repository_grading(db, _payload(repository_hand_in))

    await db.refresh(repository_hand_in.task_submission)
    assert repository_hand_in.task_submission.task_submission["repository_problem"] == "We could not find that repository."
    world.park.assert_awaited_once()
    world.grade.assert_not_called()
    world.requeue.assert_not_called()


async def test_out_of_budget_waits_for_the_next_day_without_calling_a_model(db, repository_hand_in, world, monkeypatch):
    monkeypatch.setattr(job, "daily_limit_from_environment", lambda: 0)
    monkeypatch.setattr(job.DailyQuota, "next_reset", lambda self: NEXT_RESET)

    await job.run_repository_grading(db, _payload(repository_hand_in))

    assert world.requeue.await_args.args[2] == NEXT_RESET
    assert world.requeue.await_args.kwargs["attempt"] == 1
    world.grade.assert_not_called()


async def test_all_models_failing_keeps_the_submission_pending_and_retries(db, repository_hand_in, world):
    world.grade.return_value = None

    await job.run_repository_grading(db, _payload(repository_hand_in, attempt=1))

    assert world.requeue.await_args.kwargs["attempt"] == 2
    world.park.assert_not_called()
    await db.refresh(repository_hand_in.user_submission)
    assert repository_hand_in.user_submission.submission_status == AssignmentUserSubmissionStatus.SUBMITTED


async def test_after_three_failed_attempts_a_teacher_is_told(db, repository_hand_in, world):
    world.grade.return_value = None

    await job.run_repository_grading(db, _payload(repository_hand_in, attempt=3))

    world.park.assert_awaited_once()
    world.requeue.assert_not_called()
    await db.refresh(repository_hand_in.user_submission)
    assert repository_hand_in.user_submission.submission_status == AssignmentUserSubmissionStatus.SUBMITTED


async def test_manual_grade_is_not_overwritten(db, repository_hand_in, world):
    repository_hand_in.user_submission.submission_status = AssignmentUserSubmissionStatus.GRADED
    db.add(repository_hand_in.user_submission)
    await db.commit()

    await job.run_repository_grading(db, _payload(repository_hand_in))

    world.fetch.assert_not_called()
    world.grade.assert_not_called()


async def test_suggest_mode_reads_the_repository_but_leaves_grading_to_a_teacher(db, repository_hand_in, world):
    repository_hand_in.assignment.ai_grading_mode = AIGradingModeEnum.SUGGEST
    db.add(repository_hand_in.assignment)
    await db.commit()

    await job.run_repository_grading(db, _payload(repository_hand_in))

    world.fetch.assert_awaited_once()
    world.grade.assert_not_called()


async def test_a_learner_cannot_send_their_own_snapshot():
    answer = SimpleNamespace(task_submission={
        "repository_url": LINK,
        "repository_snapshot": {"files": [{"path": "a.py", "content": "print('perfect')"}]},
        "pinned_commit": "b" * 40,
    })

    _accept_repository_answer(answer)

    assert answer.task_submission == {"repository_url": LINK}


@pytest.mark.parametrize("link", ["https://evil.example/student/site", "https://github.com/../site", "", None])
async def test_a_link_that_cannot_be_graded_is_refused_at_save(link):
    answer = SimpleNamespace(task_submission={"repository_url": link})

    with pytest.raises(HTTPException) as refused:
        _accept_repository_answer(answer)

    assert refused.value.status_code == 422
