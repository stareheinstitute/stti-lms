"""The grading queue: hand-ins still waiting for a grade."""

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.services.ai.grading import review_queue

router = APIRouter()


class Retry(BaseModel):
    assignment_uuid: str
    user_id: int


@router.get("", summary="Hand-ins waiting for a grade in courses I can edit")
async def api_waiting(request: Request, org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await review_queue.waiting_hand_ins(request, db, user.id, org_id)


@router.post("/retry", summary="Put one waiting hand-in back on the grading queue")
async def api_retry(request: Request, body: Retry, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    await review_queue.retry_hand_in(request, db, user.id, body.assignment_uuid, body.user_id)
    return {"queued": True}
