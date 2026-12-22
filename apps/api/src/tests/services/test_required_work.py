"""Required exercises, checkpoints and the course result
(requirements.py, progress_gate.py, course_result.py, required_work.py)."""

from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlmodel import select

from src.db.courses.activities import Activity, ActivitySubTypeEnum, ActivityTypeEnum
from src.db.courses.assignments import (
    Assignment, AssignmentTask, AssignmentTaskSubmission, AssignmentTaskTypeEnum, AssignmentUserSubmission,
    AssignmentUserSubmissionStatus, GradingTypeEnum,
)
from src.db.courses.chapter_activities import ChapterActivity
from src.db.courses.gate_overrides import GateOverride
from src.db.project_groups import GroupSubmission
from src.services.courses import required_work as work
from src.services.courses.activities.access import apply_activity_lock
from src.services.courses.course_result import ProjectScore, course_result
from src.services.courses.requirements import clean_requirement_details, course_requirements, graduation_marks

pytestmark = pytest.mark.asyncio

_ids = iter(range(100, 10_000))


async def add_activity(db, org, course, chapter, name, order, *, assignment_tasks=None, details=None, published=True):
    """An activity in the test chapter; with ``assignment_tasks`` it is an assignment of those task types."""
    activity_id = next(_ids)
    db.add(Activity(
        id=activity_id, name=name, activity_type=ActivityTypeEnum.TYPE_ASSIGNMENT if assignment_tasks else ActivityTypeEnum.TYPE_DYNAMIC,
        activity_sub_type=ActivitySubTypeEnum.SUBTYPE_DYNAMIC_PAGE, content={}, published=published, details=details or {},
        org_id=org.id, course_id=course.id, activity_uuid=f"activity_{activity_id}",
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(ChapterActivity(
        order=order, chapter_id=chapter.id, activity_id=activity_id, course_id=course.id, org_id=org.id,
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    assignment_id = None
    if assignment_tasks:
        assignment_id = next(_ids)
        db.add(Assignment(
            id=assignment_id, title=name, description="", published=True, grading_type=GradingTypeEnum.NUMERIC,
            org_id=org.id, course_id=course.id, chapter_id=chapter.id, activity_id=activity_id,
            assignment_uuid=f"assignment_{assignment_id}", creation_date=str(datetime.now()), update_date=str(datetime.now()),
        ))
        await db.commit()
        for kind in assignment_tasks:
            task_id = next(_ids)
            db.add(AssignmentTask(
                id=task_id, title="t", description="", hint="", assignment_type=kind, contents={}, max_grade_value=100,
                assignment_id=assignment_id, org_id=org.id, course_id=course.id, chapter_id=chapter.id, activity_id=activity_id,
                assignment_task_uuid=f"task_{task_id}", creation_date=str(datetime.now()), update_date=str(datetime.now()),
            ))
        await db.commit()
    return SimpleNamespace(id=activity_id, assignment_id=assignment_id, uuid=f"activity_{activity_id}")


async def hand_in(db, assignment_id, user_id, status=AssignmentUserSubmissionStatus.SUBMITTED, grade=0):
    db.add(AssignmentUserSubmission(
        user_id=user_id, assignment_id=assignment_id, grade=grade, assignmentusersubmission_uuid=f"aus_{next(_ids)}",
        submission_status=status, creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()


QUIZ, FILE = [AssignmentTaskTypeEnum.QUIZ], [AssignmentTaskTypeEnum.FILE_SUBMISSION]
REQUIRED = {"required": True}


async def test_required_quiz_blocks_what_follows(db, org, course, chapter, regular_user):
    before = await add_activity(db, org, course, chapter, "Intro", 1)
    quiz = await add_activity(db, org, course, chapter, "Quiz 1", 2, assignment_tasks=QUIZ, details=REQUIRED)
    after = await add_activity(db, org, course, chapter, "Next lesson", 3)

    blocked = await work.blockers_for(db, course.id, regular_user.id)

    assert set(blocked) == {after.id}
    assert blocked[after.id].name == "Quiz 1" and before.id not in blocked and quiz.id not in blocked


async def test_quiz_unlocks_but_never_counts(db, org, course, chapter, regular_user):
    quiz = await add_activity(db, org, course, chapter, "Quiz 1", 1, assignment_tasks=QUIZ, details=REQUIRED)
    await add_activity(db, org, course, chapter, "Next lesson", 2)
    await hand_in(db, quiz.assignment_id, regular_user.id, AssignmentUserSubmissionStatus.GRADED, grade=10)

    assert await work.blockers_for(db, course.id, regular_user.id) == {}
    assert await work.course_result_for(db, course.id, regular_user.id) is None


async def test_required_project_blocks_what_follows(db, org, course, chapter, regular_user):
    await add_activity(db, org, course, chapter, "HTML project", 1, assignment_tasks=FILE, details=REQUIRED)
    after = await add_activity(db, org, course, chapter, "Next lesson", 2)

    blocked = await work.blockers_for(db, course.id, regular_user.id)

    assert list(blocked) == [after.id] and blocked[after.id].name == "HTML project"


async def test_project_grade_counts_toward_course_result(db, org, course, chapter, regular_user):
    project = await add_activity(db, org, course, chapter, "HTML project", 1, assignment_tasks=FILE, details={**REQUIRED, "weight": 40})
    await hand_in(db, project.assignment_id, regular_user.id, AssignmentUserSubmissionStatus.GRADED, grade=80)

    assert await work.course_result_for(db, course.id, regular_user.id) == 80.0


async def test_ungraded_project_does_not_lower_result(db, org, course, chapter, regular_user):
    graded = await add_activity(db, org, course, chapter, "Project A", 1, assignment_tasks=FILE, details={**REQUIRED, "weight": 10})
    waiting = await add_activity(db, org, course, chapter, "Project B", 2, assignment_tasks=FILE, details={**REQUIRED, "weight": 90})
    await hand_in(db, graded.assignment_id, regular_user.id, AssignmentUserSubmissionStatus.GRADED, grade=70)
    await hand_in(db, waiting.assignment_id, regular_user.id, AssignmentUserSubmissionStatus.SUBMITTED)

    assert await work.course_result_for(db, course.id, regular_user.id) == 70.0


async def test_no_graded_project_gives_no_result(db, org, course, chapter, regular_user):
    await add_activity(db, org, course, chapter, "Project A", 1, assignment_tasks=FILE, details=REQUIRED)

    assert await work.course_result_for(db, course.id, regular_user.id) is None
    assert course_result([ProjectScore(weight=10, percent=None)]) is None
    assert course_result([ProjectScore(weight=10, percent=100.0), ProjectScore(weight=30, percent=60.0)]) == 70.0


async def test_unpublished_required_item_does_not_block(db, org, course, chapter, regular_user):
    await add_activity(db, org, course, chapter, "Draft quiz", 1, assignment_tasks=QUIZ, details=REQUIRED, published=False)
    await add_activity(db, org, course, chapter, "Next lesson", 2)

    assert await work.blockers_for(db, course.id, regular_user.id) == {}


async def test_group_submission_unlocks_members(db, org, course, chapter, regular_user, admin_user):
    project = await add_activity(db, org, course, chapter, "Group project", 1, assignment_tasks=FILE, details=REQUIRED)
    after = await add_activity(db, org, course, chapter, "Next lesson", 2)
    db.add(GroupSubmission(assignment_id=project.assignment_id, group_id=1, submitted_by=admin_user.id, member_ids=[admin_user.id, regular_user.id]))
    await db.commit()

    assert await work.blockers_for(db, course.id, regular_user.id) == {}
    assert after.id

async def test_invalid_repository_link_does_not_unlock(db, org, course, chapter, regular_user):
    project = await add_activity(db, org, course, chapter, "Repo project", 1, assignment_tasks=[AssignmentTaskTypeEnum.REPOSITORY], details=REQUIRED)
    after = await add_activity(db, org, course, chapter, "Next lesson", 2)
    task_id = (await db.execute(select(AssignmentTask.id).where(AssignmentTask.assignment_id == project.assignment_id))).scalars().first()
    await hand_in(db, project.assignment_id, regular_user.id)
    db.add(AssignmentTaskSubmission(
        assignment_task_id=task_id, user_id=regular_user.id, task_submission={"repository_url": "https://github.com/a/b", "repository_problem": "We could not find that repository."},
        assignment_task_submission_uuid="ats_1", grade=0, task_submission_grade_feedback="", manually_graded=False, assignment_type=AssignmentTaskTypeEnum.REPOSITORY, activity_id=project.id, course_id=course.id, chapter_id=chapter.id, creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()

    assert after.id in await work.blockers_for(db, course.id, regular_user.id)


async def test_override_unlocks_one_student_only(db, org, course, chapter, regular_user, admin_user):
    quiz = await add_activity(db, org, course, chapter, "Quiz 1", 1, assignment_tasks=QUIZ, details=REQUIRED)
    after = await add_activity(db, org, course, chapter, "Next lesson", 2)
    db.add(GateOverride(course_id=course.id, user_id=regular_user.id, activity_id=quiz.id, reason="Missed through illness", granted_by=admin_user.id))
    await db.commit()

    assert await work.blockers_for(db, course.id, regular_user.id) == {}
    assert after.id in await work.blockers_for(db, course.id, admin_user.id)


async def test_override_is_per_student(db, org, course, chapter, regular_user, admin_user):
    quiz = await add_activity(db, org, course, chapter, "Quiz 1", 1, assignment_tasks=QUIZ, details=REQUIRED)
    after = await add_activity(db, org, course, chapter, "Next lesson", 2)
    db.add(GateOverride(course_id=course.id, user_id=admin_user.id, activity_id=quiz.id, reason="Staff", granted_by=admin_user.id))
    await db.commit()

    assert after.id in await work.blockers_for(db, course.id, regular_user.id)


async def test_editors_are_never_blocked(db, org, course, chapter, admin_user, regular_user):
    await add_activity(db, org, course, chapter, "Quiz 1", 1, assignment_tasks=QUIZ, details=REQUIRED)
    after = await add_activity(db, org, course, chapter, "Next lesson", 2)
    read = SimpleNamespace(id=after.id, content={"a": 1}, details={"b": 2}, is_locked=False, drip_reason=None)

    await apply_activity_lock(read, SimpleNamespace(id=after.id, lock_type="public", activity_uuid=after.uuid), course, admin_user, db, parent_chapter=chapter)

    assert read.is_locked is False and read.content == {"a": 1}


async def test_removing_required_unblocks_and_keeps_work(db, org, course, chapter, regular_user):
    quiz = await add_activity(db, org, course, chapter, "Quiz 1", 1, assignment_tasks=QUIZ, details=REQUIRED)
    after = await add_activity(db, org, course, chapter, "Next lesson", 2)
    await hand_in(db, quiz.assignment_id, regular_user.id, AssignmentUserSubmissionStatus.GRADED, grade=55)
    activity = await db.get(Activity, quiz.id)
    activity.details = {"required": False}
    db.add(activity)
    await db.commit()

    assert await work.blockers_for(db, course.id, regular_user.id) == {}
    from sqlmodel import select
    rows = (await db.execute(select(AssignmentUserSubmission))).scalars().all()
    assert [r.grade for r in rows] == [55] and after.id


async def test_locked_activity_content_is_refused(db, org, course, chapter, regular_user):
    await add_activity(db, org, course, chapter, "Quiz 1", 1, assignment_tasks=QUIZ, details=REQUIRED)
    after = await add_activity(db, org, course, chapter, "Next lesson", 2)
    read = SimpleNamespace(id=after.id, content={"secret": 1}, details={"b": 2}, is_locked=False, drip_reason=None, required_work_uuid=None, required_work_name=None)

    await apply_activity_lock(read, SimpleNamespace(id=after.id, lock_type="public", activity_uuid=after.uuid), course, regular_user, db, parent_chapter=chapter)

    assert read.is_locked and read.content == {} and read.details is None
    assert read.drip_reason == "required_work" and read.required_work_name == "Quiz 1"


# ── 05.06 checkpoints, quizzes and the final project ─────────────────────


async def test_unpublished_items_do_not_block_or_count(db, org, course, chapter):
    await add_activity(db, org, course, chapter, "Draft final", 1, assignment_tasks=FILE, details={"is_final": True}, published=False)

    marks = graduation_marks(await course_requirements(db, course.id), {"require_final": True})

    assert marks["finals"] == []


async def test_empty_requirement_warns(db, org, course, chapter):
    await add_activity(db, org, course, chapter, "Lesson", 1)

    marks = graduation_marks(await course_requirements(db, course.id), {"require_checkpoints": True, "require_final": False})

    assert marks["warnings"] == ["The graduation rules require checkpoints, but this course has none marked."]


async def test_unflagging_keeps_history(db, org, course, chapter, regular_user):
    project = await add_activity(db, org, course, chapter, "Final", 1, assignment_tasks=FILE, details={"is_final": True})
    await hand_in(db, project.assignment_id, regular_user.id, AssignmentUserSubmissionStatus.GRADED, grade=90)
    activity = await db.get(Activity, project.id)
    activity.details = {}
    db.add(activity)
    await db.commit()

    marks = graduation_marks(await course_requirements(db, course.id), {"require_final": True})
    from sqlmodel import select
    rows = (await db.execute(select(AssignmentUserSubmission))).scalars().all()

    assert marks["finals"] == [] and [r.grade for r in rows] == [90]


async def test_quiz_kind_is_derived_not_stored(db, org, course, chapter):
    await add_activity(db, org, course, chapter, "Quiz", 1, assignment_tasks=QUIZ)
    await add_activity(db, org, course, chapter, "Mixed", 2, assignment_tasks=QUIZ + FILE)

    kinds = [i.kind for i in await course_requirements(db, course.id)]

    assert kinds == ["quiz", "project"]


async def test_only_assignments_can_be_required_and_weights_are_bounded():
    with pytest.raises(HTTPException):
        clean_requirement_details({"required": True}, ActivityTypeEnum.TYPE_DYNAMIC)
    with pytest.raises(HTTPException):
        clean_requirement_details({"weight": 101}, ActivityTypeEnum.TYPE_ASSIGNMENT)
    assert clean_requirement_details({"required": True, "weight": 20}, ActivityTypeEnum.TYPE_ASSIGNMENT) == {"required": True, "weight": 20}


async def test_staff_gradebook_lists_each_enrolled_learner_with_their_result(db, org, course, chapter, regular_user, admin_user):
    from src.db.trail_runs import TrailRun
    from src.db.trails import Trail

    project = await add_activity(db, org, course, chapter, "HTML project", 1, assignment_tasks=FILE, details={**REQUIRED, "weight": 40})
    await add_activity(db, org, course, chapter, "Next lesson", 2)
    await hand_in(db, project.assignment_id, regular_user.id, AssignmentUserSubmissionStatus.GRADED, grade=80)
    trail = Trail(org_id=org.id, user_id=regular_user.id, trail_uuid="trail_gradebook")
    db.add(trail)
    await db.commit()
    await db.refresh(trail)
    db.add(TrailRun(trail_id=trail.id, course_id=course.id, org_id=org.id, user_id=regular_user.id,
                    creation_date=str(datetime.now()), update_date=str(datetime.now())))
    await db.commit()

    rows = await work.learner_results(db, course.id)

    assert len(rows) == 1
    assert rows[0]["user_id"] == regular_user.id
    assert rows[0]["required_total"] == 1 and rows[0]["required_handed_in"] == 1
    assert rows[0]["locked"] == 0
    assert rows[0]["course_result"] == 80.0
