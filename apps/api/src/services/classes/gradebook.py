"""The gradebook of a class and the progress page of a student.

One set of numbers, two audiences. Both read the same cells; the difference is
what a cell may reveal:

* **Staff** see every hand-in, including work that is handed in but not graded
  yet (``awaiting_grading``) and formative work that is never graded.
* **A student** sees a percentage only for work that has been graded. Anything
  else is shown by its state with no score, and is left out of totals.

Weighting. The overall score is the course result (``course_result``): the
weighted average of the *required* mini projects that are graded, with the
weights the course sets on each project (every project counts the same until
the course says otherwise). Quizzes and other optional work are practice; they
appear in the table but never in the overall score. With nothing graded the
overall score is ``None``, shown as "no score", never zero.

Percentages come from ``scoring.percent_of`` only, so a 15/20 and a 75/100
are the same 75.

Mastery. Rubric scoring by criterion exists where peer review carries a rubric.
A student's mastery of a criterion is the average, across assignments, of the
peer-review median for the criteria of that name (case-insensitive). It
replaces the old fixed three pillars: the criteria are whatever the teachers
wrote.
"""

from dataclasses import dataclass
from typing import AsyncIterator, Optional

from fastapi import HTTPException
from sqlmodel import col, func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import ClassEnrollment, ClassStaff, TeachingClass
from src.db.courses.assignments import (
    Assignment,
    AssignmentTask,
    AssignmentUserSubmission,
    AssignmentUserSubmissionStatus as Status,
)
from src.db.courses.courses import Course
from src.db.courses.peer_reviews import AssignmentPeerReview, AssignmentPeerReviewSettings
from src.db.users import User
from src.security.org_auth import is_org_admin, require_org_membership
from src.services.attendance.reports import csv_line
from src.services.classes import access, completion
from src.services.courses.activities.peer_review import _kept_received, peer_score
from src.services.courses.required_work import course_results_for
from src.services.courses.requirements import ActivityRequirement, course_requirements
from src.services.rules.scoring import percent_of

PAGE_SIZE = 50

NOT_HANDED_IN, AWAITING_GRADING, GRADED, FORMATIVE = "not_handed_in", "awaiting_grading", "graded", "formative"


@dataclass(frozen=True)
class Column:
    requirement: ActivityRequirement
    maximum: int
    ungraded: bool


def _state(row: Optional[AssignmentUserSubmission], column: Column) -> str:
    if row is None or row.submission_status in (Status.PENDING, Status.NOT_SUBMITTED):
        return NOT_HANDED_IN
    if column.ungraded:
        return FORMATIVE
    return GRADED if row.submission_status == Status.GRADED else AWAITING_GRADING


def _cell(row: Optional[AssignmentUserSubmission], column: Column) -> dict:
    """What the submission amounts to. The percentage exists only for graded work."""
    state = _state(row, column)
    percent = percent_of(row.grade, column.maximum) if state == GRADED else None
    return {
        "state": state,
        "percent": None if percent is None else round(percent, 1),
        "late": bool(row is not None and row.late_minutes),
    }


async def _columns(db: AsyncSession, course_id: int) -> list[Column]:
    """Every assignment of the course, in course order, with what it is marked out of."""
    items = [i for i in await course_requirements(db, course_id) if i.assignment_id is not None]
    if not items:
        return []
    ids = [i.assignment_id for i in items]
    ungraded = {a.id: bool(a.ungraded) for a in (await db.execute(select(Assignment).where(col(Assignment.id).in_(ids)))).scalars().all()}
    maximum = {aid: int(total or 0) for aid, total in (await db.execute(
        select(AssignmentTask.assignment_id, func.coalesce(func.sum(AssignmentTask.max_grade_value), 0))
        .where(col(AssignmentTask.assignment_id).in_(ids)).group_by(AssignmentTask.assignment_id)
    )).all()}
    return [Column(i, maximum.get(i.assignment_id, 0), ungraded.get(i.assignment_id, False)) for i in items]


async def _submissions(db: AsyncSession, columns: list[Column], user_ids: list[int]) -> dict[tuple[int, int], AssignmentUserSubmission]:
    if not columns or not user_ids:
        return {}
    rows = await db.execute(select(AssignmentUserSubmission).where(
        col(AssignmentUserSubmission.assignment_id).in_([c.requirement.assignment_id for c in columns]),
        col(AssignmentUserSubmission.user_id).in_(user_ids),
    ))
    return {(r.user_id, r.assignment_id): r for r in rows.scalars().all()}


def _column_view(column: Column) -> dict:
    r = column.requirement
    return {
        "activity_uuid": r.activity_uuid, "name": r.name, "kind": r.kind, "required": r.required,
        "weight": r.weight, "counts_toward_overall": r.required and r.kind == "project" and not column.ungraded,
        "formative": column.ungraded,
    }


def _display_name(user: User) -> str:
    return f"{user.first_name} {user.last_name}".strip() or user.username


async def _page_of_students(db: AsyncSession, klass: TeachingClass, offset: int, limit: int) -> tuple[list[tuple[ClassEnrollment, User]], int]:
    enrolled = ClassEnrollment.class_id == klass.id, col(ClassEnrollment.status).in_(completion.GRADUATING_STATUSES)
    total = (await db.execute(select(func.count(ClassEnrollment.id)).where(*enrolled))).scalar_one()
    page = (await db.execute(
        select(ClassEnrollment, User).join(User, User.id == ClassEnrollment.user_id).where(*enrolled)
        .order_by(User.last_name, User.first_name, User.id).offset(offset).limit(limit)
    )).all()
    return [(e, u) for e, u in page], total


async def _gradebook_rows(db: AsyncSession, klass: TeachingClass, columns: list[Column], page: list[tuple[ClassEnrollment, User]]) -> list[dict]:
    user_ids = [u.id for _, u in page]
    submissions = await _submissions(db, columns, user_ids)
    overall = await course_results_for(db, klass.course_id, user_ids)
    rows = []
    for _, user in page:
        cells = {c.requirement.activity_uuid: _cell(submissions.get((user.id, c.requirement.assignment_id)), c) for c in columns}
        rows.append({
            "user_id": user.id, "name": _display_name(user), "username": user.username,
            "overall": overall[user.id], "cells": cells,
            "awaiting_grading": sum(1 for cell in cells.values() if cell["state"] == AWAITING_GRADING),
        })
    return rows


async def class_gradebook(db: AsyncSession, actor_id: int, class_uuid: str, offset: int = 0, limit: int = PAGE_SIZE) -> dict:
    """The class's students against its assignments, one page of students at a time (class staff).

    Classes of a path have no single course to weigh, so they return ``applies: False``.
    """
    klass = await access.require_class_staff(db, actor_id, class_uuid)
    if klass.course_id is None:
        return {"applies": False, "columns": [], "students": [], "total": 0}
    limit = max(1, min(limit, PAGE_SIZE))
    columns = await _columns(db, klass.course_id)
    page, total = await _page_of_students(db, klass, max(0, offset), limit)
    return {
        "applies": True, "columns": [_column_view(c) for c in columns],
        "students": await _gradebook_rows(db, klass, columns, page), "total": total,
    }


def _csv_percent(cell: dict) -> str:
    if cell["state"] == GRADED:
        return "" if cell["percent"] is None else f"{cell['percent']:.1f}"
    return {AWAITING_GRADING: "awaiting grading", FORMATIVE: "not graded", NOT_HANDED_IN: ""}[cell["state"]]


async def gradebook_csv(db: AsyncSession, actor_id: int, class_uuid: str) -> AsyncIterator[str]:
    """The gradebook as CSV, a page of students at a time. Names are neutralised so a
    spreadsheet shows them instead of running them. A blank cell means no score."""
    klass = await access.require_class_staff(db, actor_id, class_uuid)
    if klass.course_id is None:
        raise HTTPException(status_code=409, detail="This class follows a path and has no single gradebook")
    columns = await _columns(db, klass.course_id)
    yield csv_line(["Name", "Username", "Overall %", *[c.requirement.name for c in columns]])
    offset = 0
    while True:
        page, _ = await _page_of_students(db, klass, offset, PAGE_SIZE)
        if not page:
            return
        for row in await _gradebook_rows(db, klass, columns, page):
            overall = "" if row["overall"] is None else f"{row['overall']:.1f}"
            yield csv_line([row["name"], row["username"], overall, *[_csv_percent(row["cells"][c.requirement.activity_uuid]) for c in columns]])
        offset += PAGE_SIZE


async def _mastery(db: AsyncSession, user_id: int, columns: list[Column], submissions: dict[tuple[int, int], AssignmentUserSubmission]) -> list[dict]:
    """Average peer-review result per rubric criterion name across the student's assignments."""
    mine = {c.requirement.assignment_id: submissions[(user_id, c.requirement.assignment_id)]
            for c in columns if (user_id, c.requirement.assignment_id) in submissions}
    if not mine:
        return []
    settings = {s.assignment_id: s for s in (await db.execute(select(AssignmentPeerReviewSettings).where(
        col(AssignmentPeerReviewSettings.assignment_id).in_(list(mine)), AssignmentPeerReviewSettings.enabled.is_(True)
    ))).scalars().all()}
    if not settings:
        return []
    reviews = (await db.execute(select(AssignmentPeerReview).where(
        col(AssignmentPeerReview.assignment_id).in_(list(settings)), AssignmentPeerReview.reviewee_user_id == user_id
    ))).scalars().all()
    by_name: dict[str, dict] = {}
    for assignment_id, setting in settings.items():
        kept = _kept_received([r for r in reviews if r.assignment_id == assignment_id], user_id, mine[assignment_id].attempt_number)
        result = peer_score(kept, setting.rubric, setting.min_reviews_for_score)
        titles = {c["id"]: str(c.get("title", "")).strip() for c in setting.rubric}
        for scored in (result or {}).get("criteria", []):
            title = titles.get(scored["criterion_id"])
            percent = percent_of(scored["median"], scored["max_points"])
            if title and percent is not None:
                entry = by_name.setdefault(title.casefold(), {"name": title, "percents": []})
                entry["percents"].append(percent)
    return sorted(
        ({"name": e["name"], "percent": round(sum(e["percents"]) / len(e["percents"]), 1), "assignments": len(e["percents"])} for e in by_name.values()),
        key=lambda m: m["name"].casefold(),
    )


async def _progress_in_class(db: AsyncSession, klass: TeachingClass, user_id: int, course: Course) -> dict:
    columns = await _columns(db, klass.course_id)
    submissions = await _submissions(db, columns, [user_id])
    return {
        "class_uuid": klass.class_uuid, "class_name": klass.name, "course_name": course.name,
        "columns": [_column_view(c) for c in columns],
        "cells": {c.requirement.activity_uuid: _cell(submissions.get((user_id, c.requirement.assignment_id)), c) for c in columns},
        "overall": (await course_results_for(db, klass.course_id, [user_id]))[user_id],
        "mastery": await _mastery(db, user_id, columns, submissions),
    }


async def _classes_visible(db: AsyncSession, actor_id: int, student_id: int, org_id: int) -> list[TeachingClass]:
    """The student's classes in the org that the actor may see the student's progress in."""
    await require_org_membership(actor_id, org_id, db)
    mine = select(TeachingClass).join(ClassEnrollment, ClassEnrollment.class_id == TeachingClass.id).where(
        TeachingClass.org_id == org_id, TeachingClass.course_id.is_not(None), ClassEnrollment.user_id == student_id,
        col(ClassEnrollment.status).in_(completion.GRADUATING_STATUSES),
    )
    if actor_id != student_id and not await is_org_admin(actor_id, org_id, db):
        mine = mine.join(ClassStaff, ClassStaff.class_id == TeachingClass.id).where(ClassStaff.user_id == actor_id)
    classes = list((await db.execute(mine.order_by(TeachingClass.id))).scalars().all())
    if actor_id != student_id and not classes:
        raise HTTPException(status_code=403, detail="You do not teach a class this student is in")
    return classes


async def student_progress(db: AsyncSession, actor_id: int, student_id: int, org_id: int) -> dict:
    """A student's standing in each class of the org: their own progress page.

    The student sees only graded scores. A teacher sees the student's classes that
    the teacher runs, an administrator all of them; anyone else gets 403.
    """
    classes = await _classes_visible(db, actor_id, student_id, org_id)
    courses = {c.id: c for c in (await db.execute(select(Course).where(col(Course.id).in_([k.course_id for k in classes] or [0])))).scalars().all()}
    return {"classes": [await _progress_in_class(db, k, student_id, courses[k.course_id]) for k in classes]}
