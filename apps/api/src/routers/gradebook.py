"""Gradebook and student progress."""

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.services.classes import access, gradebook

router = APIRouter()


@router.get("/classes/{class_uuid}", summary="The class gradebook, a page of students (class staff)")
async def api_class_gradebook(
    class_uuid: str, offset: int = Query(0, ge=0), limit: int = Query(gradebook.PAGE_SIZE, ge=1, le=gradebook.PAGE_SIZE),
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    return await gradebook.class_gradebook(db, user.id, class_uuid, offset, limit)


@router.get("/classes/{class_uuid}/export.csv", summary="The class gradebook as CSV (class staff)")
async def api_gradebook_csv(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    klass = await access.require_class_staff(db, user.id, class_uuid)
    if klass.course_id is None:
        raise HTTPException(status_code=409, detail="This class follows a path and has no single gradebook")
    return StreamingResponse(
        gradebook.gradebook_csv(db, user.id, class_uuid), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="gradebook-{klass.class_uuid}.csv"'},
    )


@router.get("/orgs/{org_id}/me/progress", summary="My progress in each class")
async def api_my_progress(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await gradebook.student_progress(db, user.id, user.id, org_id)


@router.get("/orgs/{org_id}/students/{student_id}/progress", summary="A student's progress (their teachers and administrators)")
async def api_student_progress(org_id: int, student_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await gradebook.student_progress(db, user.id, student_id, org_id)
