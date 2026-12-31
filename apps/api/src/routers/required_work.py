"""Required exercises: what a learner must hand in, their course result, and staff overrides."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.db.courses.activities import Activity
from src.db.courses.courses import Course
from src.db.courses.gate_overrides import GateOverride
from src.security.auth import get_authenticated_user
from src.security.org_auth import require_org_membership
from src.security.rbac import AccessAction, check_resource_access
from src.services.courses import required_work
from src.services.courses.requirements import course_requirements, graduation_marks

router = APIRouter()


class Override(BaseModel):
    user_id: int
    activity_uuid: str
    reason: str = Field(max_length=500)


async def _course(db: AsyncSession, course_uuid: str) -> Course:
    course = (await db.execute(select(Course).where(Course.course_uuid == course_uuid))).scalars().first()
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


@router.get("/{course_uuid}", summary="My required exercises, what is locked and my course result")
async def api_mine(request: Request, course_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    course = await _course(db, course_uuid)
    await require_org_membership(user.id, course.org_id, db)
    await check_resource_access(request, db, user, course.course_uuid, AccessAction.READ)
    items = await course_requirements(db, course.id)
    handed_in = await required_work.handed_in_activity_ids(db, user.id, items)
    blocked = await required_work.blockers_for(db, course.id, user.id)
    return {
        "items": [
            {"activity_uuid": i.activity_uuid, "name": i.name, "kind": i.kind, "weight": i.weight if i.kind == "project" else None,
             "handed_in": i.activity_id in handed_in, "counts_toward_result": i.kind == "project"}
            for i in items if i.required
        ],
        "locked_activity_uuids": [i.activity_uuid for i in items if i.activity_id in blocked],
        "course_result": await required_work.course_result_for(db, course.id, user.id),
    }


@router.get("/{course_uuid}/required", summary="The course's required exercises with kind and weight (staff, for the editor)")
async def api_required(request: Request, course_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    course = await _course(db, course_uuid)
    await check_resource_access(request, db, user, course.course_uuid, AccessAction.UPDATE)
    return [
        {"activity_uuid": i.activity_uuid, "name": i.name, "kind": i.kind, "weight": i.weight if i.kind == "project" else None}
        for i in await course_requirements(db, course.id) if i.required
    ]


@router.get("/{course_uuid}/marks", summary="Checkpoints, quizzes and final project, with warnings (staff)")
async def api_marks(request: Request, course_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    course = await _course(db, course_uuid)
    await check_resource_access(request, db, user, course.course_uuid, AccessAction.UPDATE)
    marks = graduation_marks(await course_requirements(db, course.id), {"require_checkpoints": True, "require_final": True, "require_quizzes": True})
    return {key: ([i.activity_uuid for i in value] if key != "warnings" else value) for key, value in marks.items()}


@router.get("/{course_uuid}/results", summary="Every learner's required work and course result (staff)")
async def api_results(request: Request, course_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    course = await _course(db, course_uuid)
    await check_resource_access(request, db, user, course.course_uuid, AccessAction.UPDATE)
    items = await course_requirements(db, course.id)
    return {
        "required": [{"activity_uuid": i.activity_uuid, "name": i.name, "kind": i.kind} for i in items if i.required],
        "learners": await required_work.learner_results(db, course.id),
    }


@router.put("/{course_uuid}/overrides", summary="Release one learner from one required exercise (staff)")
async def api_override(request: Request, course_uuid: str, body: Override, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    course = await _course(db, course_uuid)
    await check_resource_access(request, db, user, course.course_uuid, AccessAction.UPDATE)
    if not body.reason.strip():
        raise HTTPException(status_code=422, detail="Say why this learner is released")
    activity = (await db.execute(select(Activity).where(Activity.activity_uuid == body.activity_uuid, Activity.course_id == course.id))).scalars().first()
    if activity is None:
        raise HTTPException(status_code=404, detail="Activity not found")
    row = (await db.execute(select(GateOverride).where(
        GateOverride.course_id == course.id, GateOverride.user_id == body.user_id, GateOverride.activity_id == activity.id
    ))).scalars().first() or GateOverride(course_id=course.id, user_id=body.user_id, activity_id=activity.id, reason="")
    row.reason, row.granted_by = body.reason.strip(), user.id
    db.add(row)
    await db.commit()
    return {"released": True}
