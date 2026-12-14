"""More time for one learner on one assignment."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.db.courses.assignments import Assignment
from src.db.courses.courses import Course
from src.security.auth import get_authenticated_user
from src.security.rbac.rbac import authorization_verify_based_on_roles
from src.services.courses.activities import deadlines

router = APIRouter()


class Extension(BaseModel):
    until: datetime
    reason: str = Field(max_length=500)


@router.put("/{assignment_uuid}/{user_id}", summary="Give one learner until a later time")
async def api_extend(
    request: Request, assignment_uuid: str, user_id: int, body: Extension,
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    assignment = (await db.execute(select(Assignment).where(Assignment.assignment_uuid == assignment_uuid))).scalars().first()
    course = await db.get(Course, assignment.course_id) if assignment else None
    if assignment is None or course is None or not await authorization_verify_based_on_roles(request, user.id, "update", course.course_uuid, db):
        raise HTTPException(status_code=404, detail="Assignment not found")
    until = body.until if body.until.tzinfo else body.until.replace(tzinfo=timezone.utc)
    row = await deadlines.grant_extension(db, user.id, assignment, user_id, until, body.reason)
    return {"user_id": user_id, "extended_until": row.extended_until.isoformat(), "reason": row.reason}
