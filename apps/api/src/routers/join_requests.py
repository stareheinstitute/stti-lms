from typing import Literal, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.services.orgs import join_requests as service

router = APIRouter()


class Approval(BaseModel):
    class_uuid: Optional[str] = None


class Rejection(BaseModel):
    reason: str = Field(default="", max_length=500)


@router.get("/mine", summary="Where my request to join stands")
async def api_mine(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    asked = await service.latest_request(db, org_id, user.id)
    return {"status": asked.status if asked else None, "reason": asked.reason if asked else ""}


@router.get("/", summary="Requests to join, for administrators")
async def api_list(
    org_id: int,
    status: Literal["pending", "approved", "rejected"] = "pending",
    user=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await service.list_requests(db, user.id, org_id, status)


@router.post("/{request_id}/approve", summary="Admit someone, optionally into a class")
async def api_approve(
    request: Request,
    request_id: int,
    body: Approval,
    user=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await service.approve(request, db, user.id, request_id, body.class_uuid)


@router.post("/{request_id}/reject", summary="Turn someone down")
async def api_reject(
    request_id: int, body: Rejection, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    return await service.reject(db, user.id, request_id, body.reason)
