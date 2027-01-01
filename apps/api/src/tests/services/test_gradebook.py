"""The class gradebook, the student progress page and the CSV export
(src/services/classes/gradebook.py, src/services/rules/scoring.py)."""

from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from src.db.classes import ClassStaff
from src.db.courses.activities import Activity, ActivitySubTypeEnum, ActivityTypeEnum
from src.db.courses.assignments import (
    Assignment, AssignmentTask, AssignmentTaskTypeEnum, AssignmentUserSubmission,
    AssignmentUserSubmissionStatus as Status, GradingTypeEnum,
)
from src.db.courses.chapter_activities import ChapterActivity
from src.db.courses.peer_reviews import AssignmentPeerReview, AssignmentPeerReviewSettings
from src.db.user_organizations import UserOrganization
from src.db.users import User
from src.services.classes import classes, gradebook
from src.services.classes.enrollment import enroll
from src.services.rules.scoring import percent_of

pytestmark = pytest.mark.asyncio

_ids = iter(range(500, 20_000))


async def add_student(db, org, user_role, user_id, first_name="Student", last_name="Test"):
    db.add(User(
        id=user_id, username=f"student{user_id}", first_name=first_name, last_name=last_name,
        email=f"student{user_id}@test.com", password="x", user_uuid=f"user_s{user_id}",
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(UserOrganization(user_id=user_id, org_id=org.id, role_id=user_role.id, creation_date=str(datetime.now()), update_date=str(datetime.now())))
    await db.commit()


async def add_project(db, org, course, chapter, name, order, *, maximum=100, ungraded=False, required=True, weight=10):
    """A mini project marked out of ``maximum`` points."""
    activity_id, assignment_id, task_id = next(_ids), next(_ids), next(_ids)
    db.add(Activity(
        id=activity_id, name=name, activity_type=ActivityTypeEnum.TYPE_ASSIGNMENT, activity_sub_type=ActivitySubTypeEnum.SUBTYPE_DYNAMIC_PAGE,
        content={}, published=True, details={"required": required, "weight": weight}, org_id=org.id, course_id=course.id,
        activity_uuid=f"activity_{activity_id}", creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(ChapterActivity(order=order, chapter_id=chapter.id, activity_id=activity_id, course_id=course.id, org_id=org.id, creation_date=str(datetime.now()), update_date=str(datetime.now())))
    db.add(Assignment(
        id=assignment_id, title=name, description="", published=True, grading_type=GradingTypeEnum.NUMERIC, ungraded=ungraded,
        org_id=org.id, course_id=course.id, chapter_id=chapter.id, activity_id=activity_id,
        assignment_uuid=f"assignment_{assignment_id}", creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(AssignmentTask(
        id=task_id, title="t", description="", hint="", assignment_type=AssignmentTaskTypeEnum.FILE_SUBMISSION, contents={}, max_grade_value=maximum,
        assignment_id=assignment_id, org_id=org.id, course_id=course.id, chapter_id=chapter.id, activity_id=activity_id,
        assignment_task_uuid=f"task_{task_id}", creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    return SimpleNamespace(activity_uuid=f"activity_{activity_id}", assignment_id=assignment_id)


async def hand_in(db, assignment_id, user_id, status, grade):
    db.add(AssignmentUserSubmission(
        user_id=user_id, assignment_id=assignment_id, grade=grade, assignmentusersubmission_uuid=f"aus_{next(_ids)}",
        submission_status=status, creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()


async def running_class(db, admin_user, org, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "Evening", course_uuid=course.course_uuid)
    await classes.set_status(db, admin_user.id, klass.class_uuid, "open")
    await classes.set_status(db, admin_user.id, klass.class_uuid, "running")
    return klass


# ── one conversion to a percentage ───────────────────────────────────────


async def test_scales_normalise_consistently(db, org, admin_user, user_role, course, chapter):
    twenty = await add_project(db, org, course, chapter, "Out of twenty", 1, maximum=20)
    hundred = await add_project(db, org, course, chapter, "Out of a hundred", 2, maximum=100)
    klass = await running_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")
    await hand_in(db, twenty.assignment_id, 41, Status.GRADED, 15)
    await hand_in(db, hundred.assignment_id, 41, Status.GRADED, 75)

    book = await gradebook.class_gradebook(db, admin_user.id, klass.class_uuid)

    cells = book["students"][0]["cells"]
    assert cells[twenty.activity_uuid]["percent"] == 75.0
    assert cells[hundred.activity_uuid]["percent"] == 75.0
    assert book["students"][0]["overall"] == 75.0
    assert percent_of(15, 20) == percent_of(75, 100) == 75.0
    assert percent_of(120, 100) == 100.0
    assert percent_of(5, 0) is None


# ── what a student may see ───────────────────────────────────────────────


async def test_unreleased_grades_hidden_from_student(db, org, admin_user, user_role, course, chapter):
    project = await add_project(db, org, course, chapter, "Report", 1)
    klass = await running_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")
    # Handed in with a draft grade on the row, but nobody has graded it.
    await hand_in(db, project.assignment_id, 41, Status.SUBMITTED, 80)

    mine = await gradebook.student_progress(db, 41, 41, org.id)
    staff_view = await gradebook.class_gradebook(db, admin_user.id, klass.class_uuid)

    cell = mine["classes"][0]["cells"][project.activity_uuid]
    assert cell == {"state": "awaiting_grading", "percent": None, "late": False}
    assert mine["classes"][0]["overall"] is None
    assert staff_view["students"][0]["cells"][project.activity_uuid]["state"] == "awaiting_grading"
    assert staff_view["students"][0]["awaiting_grading"] == 1


async def test_empty_progress_shows_no_score(db, org, admin_user, user_role, course, chapter):
    project = await add_project(db, org, course, chapter, "Report", 1)
    klass = await running_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")

    mine = await gradebook.student_progress(db, 41, 41, org.id)

    progress = mine["classes"][0]
    assert progress["overall"] is None
    assert progress["cells"][project.activity_uuid] == {"state": "not_handed_in", "percent": None, "late": False}
    assert progress["mastery"] == []


async def test_formative_work_is_shown_without_a_score_and_never_counted(db, org, admin_user, user_role, course, chapter):
    practice = await add_project(db, org, course, chapter, "Practice", 1, ungraded=True)
    graded = await add_project(db, org, course, chapter, "Graded", 2)
    klass = await running_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")
    await hand_in(db, practice.assignment_id, 41, Status.SUBMITTED, 0)
    await hand_in(db, graded.assignment_id, 41, Status.GRADED, 60)

    progress = (await gradebook.student_progress(db, 41, 41, org.id))["classes"][0]

    assert progress["cells"][practice.activity_uuid]["state"] == "formative"
    assert progress["overall"] == 60.0


async def test_a_student_cannot_read_another_students_progress(db, org, admin_user, user_role, course, chapter):
    await add_project(db, org, course, chapter, "Report", 1)
    klass = await running_class(db, admin_user, org, course)
    for student_id in (41, 42):
        await add_student(db, org, user_role, student_id)
        await enroll(db, klass, student_id, "staff")

    with pytest.raises(HTTPException) as refused:
        await gradebook.student_progress(db, 41, 42, org.id)

    assert refused.value.status_code == 403


async def test_a_teacher_of_another_class_cannot_open_the_gradebook(db, org, admin_user, user_role, course, chapter):
    await add_project(db, org, course, chapter, "Report", 1)
    klass = await running_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)

    with pytest.raises(HTTPException) as refused:
        await gradebook.class_gradebook(db, 41, klass.class_uuid)

    assert refused.value.status_code == 403


# ── the export ───────────────────────────────────────────────────────────


async def test_gradebook_csv_neutralises_formulas(db, org, admin_user, user_role, course, chapter):
    project = await add_project(db, org, course, chapter, "=Report", 1)
    klass = await running_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41, first_name="=HYPERLINK(\"http://evil\")", last_name="Smith")
    await enroll(db, klass, 41, "staff")
    await hand_in(db, project.assignment_id, 41, Status.GRADED, 90)

    lines = [chunk async for chunk in gradebook.gradebook_csv(db, admin_user.id, klass.class_uuid)]

    assert lines[0].startswith("Name,Username,Overall %,'=Report")
    assert lines[1].startswith("\"'=HYPERLINK(")
    assert lines[1].rstrip().endswith("90.0,90.0")


# ── mastery by criterion name ────────────────────────────────────────────


async def test_mastery_averages_peer_review_criteria_by_name(db, org, admin_user, user_role, course, chapter):
    first = await add_project(db, org, course, chapter, "First", 1)
    second = await add_project(db, org, course, chapter, "Second", 2)
    klass = await running_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")
    for project, level_points in ((first, 4), (second, 2)):
        await hand_in(db, project.assignment_id, 41, Status.GRADED, 50)
        db.add(AssignmentPeerReviewSettings(
            assignment_id=project.assignment_id, org_id=org.id, enabled=True, min_reviews_for_score=1, creation_date="2027-01-01", update_date="2027-01-01",
            rubric=[{"id": "c1", "title": "Clarity" if project is first else "clarity", "levels": [{"id": "low", "points": 0, "label": "Low"}, {"id": "top", "points": 4, "label": "Top"}, {"id": "mid", "points": level_points, "label": "Mid"}]}],
        ))
        db.add(AssignmentPeerReview(
            review_uuid=f"review_{next(_ids)}", assignment_id=project.assignment_id, org_id=org.id, reviewer_user_id=admin_user.id,
            reviewee_user_id=41, kind="peer", attempt_number=1, status="submitted", scores={"c1": "mid"},
            submitted_at="2027-01-01T10:00:00", creation_date="2027-01-01", update_date="2027-01-01",
        ))
    await db.commit()

    mastery = (await gradebook.student_progress(db, 41, 41, org.id))["classes"][0]["mastery"]

    assert mastery == [{"name": "Clarity", "percent": 75.0, "assignments": 2}]
