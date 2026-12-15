"""What a course asks of its learners: required exercises, checkpoints, the final project.

Authors set flags in an activity's ``details``:

- ``required``: the learner must hand this assignment in before anything after it
  opens (``required_work``). Assignments only.
- ``weight`` (1 to 100): how much a required mini project counts in the course result.
- ``is_checkpoint`` and ``is_final``: marks graduation rules can require.

An activity's kind is derived and never stored: an assignment made only of quiz
tasks is a quiz (practice, never counted in the result); any other assignment is a
mini project; everything else is ``other``. Only published activities count, so a
draft never blocks anyone and a flag removed later changes nothing about past work.
"""

from dataclasses import dataclass
from typing import Optional

from fastapi import HTTPException
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.courses.activities import Activity, ActivityTypeEnum
from src.db.courses.assignments import Assignment, AssignmentTask, AssignmentTaskTypeEnum
from src.db.courses.chapter_activities import ChapterActivity
from src.db.courses.course_chapters import CourseChapter

DEFAULT_WEIGHT = 10
MAX_WEIGHT = 100
FLAG_KEYS = ("required", "weight", "is_checkpoint", "is_final")


@dataclass(frozen=True)
class ActivityRequirement:
    activity_id: int
    activity_uuid: str
    name: str
    kind: str  # "quiz" | "project" | "other"
    assignment_id: Optional[int]
    required: bool
    weight: int
    is_checkpoint: bool
    is_final: bool


def clean_requirement_details(details: Optional[dict], activity_type) -> Optional[dict]:
    """``details`` with the requirement flags checked. ``required`` and ``weight``
    belong to assignments only; a weight outside 1 to 100 is refused."""
    if not isinstance(details, dict):
        return details
    cleaned = dict(details)
    is_assignment = activity_type == ActivityTypeEnum.TYPE_ASSIGNMENT
    if cleaned.get("required") and not is_assignment:
        raise HTTPException(status_code=422, detail="Only assignments can be required")
    if "weight" in cleaned and cleaned["weight"] is not None:
        weight = cleaned["weight"]
        if isinstance(weight, bool) or not isinstance(weight, int) or not 1 <= weight <= MAX_WEIGHT:
            raise HTTPException(status_code=422, detail=f"The weight must be a whole number from 1 to {MAX_WEIGHT}")
    for flag in ("required", "is_checkpoint", "is_final"):
        if flag in cleaned:
            cleaned[flag] = bool(cleaned[flag])
    return cleaned


def kind_of(task_types: list) -> str:
    """"quiz" for an assignment of quiz tasks only, "project" for any other assignment."""
    if task_types and all(t == AssignmentTaskTypeEnum.QUIZ for t in task_types):
        return "quiz"
    return "project"


async def course_requirements(db: AsyncSession, course_id: int) -> list[ActivityRequirement]:
    """Every published activity of the course in course order, with its flags and kind."""
    rows = (await db.execute(
        select(Activity.id, Activity.activity_uuid, Activity.name, Activity.activity_type, Activity.details)
        .join(ChapterActivity, ChapterActivity.activity_id == Activity.id)  # type: ignore[arg-type]
        .join(CourseChapter, CourseChapter.chapter_id == ChapterActivity.chapter_id)  # type: ignore[arg-type]
        .where(Activity.course_id == course_id, CourseChapter.course_id == course_id, Activity.published == True)  # noqa: E712
        .order_by(CourseChapter.order, ChapterActivity.order)  # type: ignore[arg-type]
    )).all()
    assignments = {a.activity_id: a for a in (await db.execute(select(Assignment).where(Assignment.course_id == course_id))).scalars().all()}
    task_types: dict[int, list] = {}
    for assignment_id, task_type in (await db.execute(
        select(AssignmentTask.assignment_id, AssignmentTask.assignment_type).where(AssignmentTask.course_id == course_id)
    )).all():
        task_types.setdefault(assignment_id, []).append(task_type)
    seen: set[int] = set()
    items = []
    for activity_id, uuid, name, activity_type, details in rows:
        if activity_id in seen:
            continue
        seen.add(activity_id)
        details = details if isinstance(details, dict) else {}
        assignment = assignments.get(activity_id)
        kind = kind_of(task_types.get(assignment.id, [])) if assignment is not None else "other"
        items.append(ActivityRequirement(
            activity_id=activity_id, activity_uuid=uuid, name=name or "", kind=kind,
            assignment_id=assignment.id if assignment is not None else None,
            required=bool(details.get("required")) and assignment is not None,
            weight=int(details.get("weight") or DEFAULT_WEIGHT),
            is_checkpoint=bool(details.get("is_checkpoint")), is_final=bool(details.get("is_final")),
        ))
    return items


def required_items(items: list[ActivityRequirement]) -> list[ActivityRequirement]:
    """The published activities a learner must hand in, in course order."""
    return [i for i in items if i.required]


def graduation_marks(items: list[ActivityRequirement], rules: dict) -> dict:
    """Checkpoints, quizzes and the final project of the course, and what staff should know.

    A requirement the course cannot satisfy (the rules ask for checkpoints but
    none is marked) counts as met and appears in ``warnings``, so nobody is
    kept from graduating by a setting that has nothing to apply to.
    """
    checkpoints = [i for i in items if i.is_checkpoint]
    finals = [i for i in items if i.is_final]
    quizzes = [i for i in items if i.kind == "quiz"]
    warnings = []
    for rule, found, label in (
        ("require_checkpoints", checkpoints, "checkpoints"),
        ("require_final", finals, "a final project"),
        ("require_quizzes", quizzes, "quizzes"),
    ):
        if rules.get(rule) and not found:
            warnings.append(f"The graduation rules require {label}, but this course has none marked.")
    return {"checkpoints": checkpoints, "finals": finals, "quizzes": quizzes, "warnings": warnings}
