"""Support tickets: students raise and follow them, administrators answer from a queue."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.services.audit.org_log import record_event
from src.services.support import tickets

router = APIRouter()


class NewTicket(BaseModel):
    subject: str = Field(max_length=tickets.MAX_SUBJECT_CHARACTERS)
    body: str = Field(max_length=tickets.MAX_BODY_CHARACTERS)


class Reply(BaseModel):
    body: str = Field(max_length=tickets.MAX_BODY_CHARACTERS)


@router.post("/orgs/{org_id}/tickets", summary="Raise a ticket (five a day)")
async def api_open_ticket(org_id: int, body: NewTicket, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    ticket = await tickets.open_ticket(db, user.id, org_id, body.subject, body.body)
    return {"ticket_uuid": ticket.ticket_uuid, "status": ticket.status}


@router.get("/orgs/{org_id}/tickets/mine", summary="My tickets")
async def api_my_tickets(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await tickets.my_tickets(db, user.id, org_id)


@router.get("/orgs/{org_id}/tickets", summary="The support queue (administrators)")
async def api_queue(
    org_id: int, status: Optional[str] = Query(None, pattern="^(open|answered|closed)$"), offset: int = Query(0, ge=0),
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    return await tickets.queue(db, user.id, org_id, status, offset)


@router.get("/tickets/{ticket_uuid}", summary="A ticket with its messages (its owner and administrators)")
async def api_ticket(ticket_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await tickets.conversation(db, user.id, ticket_uuid)


@router.post("/tickets/{ticket_uuid}/replies", summary="Reply; reopens a closed ticket")
async def api_reply(ticket_uuid: str, body: Reply, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    ticket = await tickets.reply(db, user.id, ticket_uuid, body.body)
    return {"status": ticket.status}


@router.post("/tickets/{ticket_uuid}/close", summary="Close a ticket")
async def api_close(ticket_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    ticket = await tickets.close(db, user.id, ticket_uuid)
    record_event(
        None, action="support.ticket.closed", org_id=ticket.org_id, actor=user, target_type="support_ticket",
        target_id=ticket.ticket_uuid, target_name=ticket.subject, details={"opened_by": ticket.user_id},
    )
    return {"status": ticket.status}
