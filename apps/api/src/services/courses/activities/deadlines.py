"""Deadlines for one learner: their late-work rules, their extension, the verdict.

``enforce_deadline`` is the single gate every learner write goes through
(file upload, saving an answer, handing in, retrying). It refuses a hand-in
that is too late for the learner's rules and otherwise reports how late it is,
so the hand-in can record its penalty. Teachers are never gated.
"""

from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.assignment_extensions import AssignmentExtension
from src.db.classes import ClassEnrollment, TeachingClass
from src.db.courses.assignments import Assignment
from src.services.courses.activities.lateness import (
    LateRules, Lateness, deadline_of, deadline_state, lateness, legacy_deadline, validate_extension,
)


async def late_rules_for(db: AsyncSession, assignment: Assignment, user_id: int) -> LateRules:
    """The late-work rules in force for this learner on this assignment: the ones
    their class enrollment was made under, else the platform defaults."""
    enrollment = (await db.execute(
        select(ClassEnrollment.rules_snapshot)
        .join(TeachingClass, TeachingClass.id == ClassEnrollment.class_id)
        .where(
            ClassEnrollment.user_id == user_id, ClassEnrollment.status == "active",
            TeachingClass.course_id == assignment.course_id,
        )
        .order_by(ClassEnrollment.joined_at.desc())
    )).first()
    return LateRules.from_snapshot((enrollment[0] or {}).get("late_work") if enrollment else None)


async def extension_for(db: AsyncSession, assignment_id: int, user_id: int) -> Optional[datetime]:
    row = (await db.execute(select(AssignmentExtension.extended_until).where(
        AssignmentExtension.assignment_id == assignment_id, AssignmentExtension.user_id == user_id
    ))).first()
    if row is None:
        return None
    until = row[0]
    return until if until.tzinfo else until.replace(tzinfo=timezone.utc)


async def enforce_deadline(db: AsyncSession, assignment: Assignment, user_id: int, now: Optional[datetime] = None) -> Lateness:
    """403 when the learner is too late, else how late they are (possibly not at all)."""
    verdict = lateness(
        now or datetime.now(timezone.utc), deadline_of(assignment),
        await late_rules_for(db, assignment, user_id), await extension_for(db, assignment.id, user_id),
    )
    if verdict.refused:
        raise HTTPException(status_code=403, detail="Assignment deadline has passed")
    return verdict


async def deadline_status(db: AsyncSession, assignment: Assignment, user_id: int, now: Optional[datetime] = None) -> dict:
    """The learner's own deadline verdict (see ``lateness.deadline_state``)."""
    return deadline_state(
        now or datetime.now(timezone.utc), deadline_of(assignment),
        await late_rules_for(db, assignment, user_id), await extension_for(db, assignment.id, user_id),
    )


def sync_due_at(assignment: Assignment) -> None:
    """Keep ``due_at`` in step with the ``due_date`` text a teacher just saved."""
    assignment.due_at = legacy_deadline(assignment.due_date)


async def grant_extension(
    db: AsyncSession, granted_by: int, assignment: Assignment, user_id: int, extended_until: datetime, reason: str
) -> AssignmentExtension:
    """Give one learner until ``extended_until``. A reason is required, and the
    new time must be later than the assignment's own deadline."""
    if not reason.strip():
        raise HTTPException(status_code=422, detail="Say why this learner gets more time")
    try:
        validate_extension(deadline_of(assignment), extended_until)
    except ValueError as explanation:
        raise HTTPException(status_code=422, detail=str(explanation))
    row = (await db.execute(select(AssignmentExtension).where(
        AssignmentExtension.assignment_id == assignment.id, AssignmentExtension.user_id == user_id
    ))).scalars().first()
    row = row or AssignmentExtension(assignment_id=assignment.id, user_id=user_id, extended_until=extended_until, reason="")
    row.extended_until, row.reason, row.granted_by = extended_until, reason.strip()[:500], granted_by
    db.add(row)
    await db.commit()
    return row
