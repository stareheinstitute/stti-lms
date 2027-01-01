"""Support tickets between a student and the institute's administrators.

Status says whose turn it is: ``open`` waits for an administrator, ``answered``
for the student, ``closed`` for nobody. A reply on a closed ticket reopens it,
so nothing a student writes is lost to a closed door.

A ticket is private: only the person who raised it and the institute's
administrators can read it. Everyone else gets 403 (not 404, so a guess at an id
reveals nothing either way). Message text is stored as typed and is only ever
rendered as text by the web app and the email template.

New tickets are limited to ``MAX_NEW_TICKETS_PER_DAY`` per person in any rolling
24 hours, so one person cannot flood the queue or the daily email budget.
"""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlmodel import col, func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.support import ANSWERED, CLOSED, OPEN, STATUSES, SupportMessage, SupportTicket
from src.db.users import User
from src.security.org_auth import is_org_admin, require_org_membership

MAX_NEW_TICKETS_PER_DAY = 5
MAX_SUBJECT_CHARACTERS = 200
MIN_SUBJECT_CHARACTERS = 3
MAX_BODY_CHARACTERS = 5000
MIN_BODY_CHARACTERS = 5
PAGE_SIZE = 50


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _refuse(detail: str, status: int = 422):
    raise HTTPException(status_code=status, detail=detail)


def _checked(text: Optional[str], label: str, low: int, high: int) -> str:
    text = (text or "").strip()
    if not low <= len(text) <= high:
        _refuse(f"The {label} must be {low} to {high} characters")
    return text


def _display_name(user: Optional[User]) -> str:
    if user is None:
        return "Former member"
    return f"{user.first_name} {user.last_name}".strip() or user.username


async def _load(db: AsyncSession, actor_id: int, ticket_uuid: str) -> tuple[SupportTicket, bool]:
    """(ticket, actor is an administrator) for the ticket's owner or its org's administrators; 403 for anyone else."""
    ticket = (await db.execute(select(SupportTicket).where(SupportTicket.ticket_uuid == ticket_uuid))).scalars().first()
    if ticket is None:
        _refuse("Ticket not found", 404)
    admin = await is_org_admin(actor_id, ticket.org_id, db)
    if ticket.user_id != actor_id and not admin:
        _refuse("This ticket is private", 403)
    return ticket, admin


async def open_ticket(db: AsyncSession, user_id: int, org_id: int, subject: str, body: str, now: Optional[datetime] = None) -> SupportTicket:
    """Raise a ticket with its first message. At most five new tickets per person per day."""
    now = now or _now()
    await require_org_membership(user_id, org_id, db)
    subject = _checked(subject, "subject", MIN_SUBJECT_CHARACTERS, MAX_SUBJECT_CHARACTERS)
    body = _checked(body, "message", MIN_BODY_CHARACTERS, MAX_BODY_CHARACTERS)
    recent = (await db.execute(select(func.count(SupportTicket.id)).where(
        SupportTicket.user_id == user_id, SupportTicket.created_at > now - timedelta(days=1)
    ))).scalar_one()
    if recent >= MAX_NEW_TICKETS_PER_DAY:
        _refuse(f"You can raise {MAX_NEW_TICKETS_PER_DAY} tickets a day. Reply to one you already have, or try again tomorrow.", 429)
    ticket = SupportTicket(
        ticket_uuid=f"ticket_{secrets.token_urlsafe(12)}", org_id=org_id, user_id=user_id, subject=subject,
        status=OPEN, created_at=now, last_message_at=now,
    )
    db.add(ticket)
    await db.flush()
    db.add(SupportMessage(ticket_id=ticket.id, author_id=user_id, from_staff=False, body=body, created_at=now))
    await db.commit()
    await db.refresh(ticket)
    await _tell_administrators(db, ticket, await db.get(User, user_id))
    return ticket


async def reply(db: AsyncSession, actor_id: int, ticket_uuid: str, body: str, now: Optional[datetime] = None) -> SupportTicket:
    """Add a message. An administrator's reply marks the ticket answered, the student's marks it open again;
    either reopens a closed ticket. The other side is told."""
    now = now or _now()
    ticket, admin = await _load(db, actor_id, ticket_uuid)
    body = _checked(body, "message", MIN_BODY_CHARACTERS, MAX_BODY_CHARACTERS)
    from_staff = admin and actor_id != ticket.user_id
    db.add(SupportMessage(ticket_id=ticket.id, author_id=actor_id, from_staff=from_staff, body=body, created_at=now))
    ticket.status = ANSWERED if from_staff else OPEN
    ticket.closed_at = None
    ticket.last_message_at = now
    if not from_staff:
        ticket.admin_notified_at = None  # waits for an administrator again, so the next digest lists it
    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)
    if from_staff:
        await _tell_student(db, ticket, body, now)
    else:
        await _tell_administrators(db, ticket, await db.get(User, actor_id))
    return ticket


async def close(db: AsyncSession, actor_id: int, ticket_uuid: str, now: Optional[datetime] = None) -> SupportTicket:
    """The student who raised it, or an administrator, closes a ticket."""
    ticket, _ = await _load(db, actor_id, ticket_uuid)
    if ticket.status != CLOSED:
        ticket.status, ticket.closed_at = CLOSED, now or _now()
        db.add(ticket)
        await db.commit()
        await db.refresh(ticket)
    return ticket


def _summary(ticket: SupportTicket, names: dict[int, str]) -> dict:
    return {
        "ticket_uuid": ticket.ticket_uuid, "subject": ticket.subject, "status": ticket.status, "student_id": ticket.user_id,
        "student": names.get(ticket.user_id, "Former member"), "created_at": ticket.created_at, "last_message_at": ticket.last_message_at,
    }


async def _names(db: AsyncSession, user_ids: set[int]) -> dict[int, str]:
    users = (await db.execute(select(User).where(col(User.id).in_(user_ids or {0})))).scalars().all()
    return {u.id: _display_name(u) for u in users}


async def my_tickets(db: AsyncSession, user_id: int, org_id: int) -> list[dict]:
    """The person's own tickets in the org, newest activity first."""
    await require_org_membership(user_id, org_id, db)
    rows = (await db.execute(
        select(SupportTicket).where(SupportTicket.user_id == user_id, SupportTicket.org_id == org_id)
        .order_by(col(SupportTicket.last_message_at).desc()).limit(200)
    )).scalars().all()
    names = await _names(db, {user_id})
    return [_summary(t, names) for t in rows]


async def queue(db: AsyncSession, admin_id: int, org_id: int, status: Optional[str] = None, offset: int = 0) -> dict:
    """Every ticket of the org for its administrators, those waiting for an answer first."""
    await require_org_membership(admin_id, org_id, db)
    if not await is_org_admin(admin_id, org_id, db):
        _refuse("Only administrators can see the support queue", 403)
    if status is not None and status not in STATUSES:
        _refuse("Unknown status")
    conditions = [SupportTicket.org_id == org_id] + ([SupportTicket.status == status] if status else [])
    total = (await db.execute(select(func.count(SupportTicket.id)).where(*conditions))).scalar_one()
    rows = (await db.execute(
        select(SupportTicket).where(*conditions)
        .order_by((SupportTicket.status == OPEN).desc(), col(SupportTicket.last_message_at).desc())
        .offset(max(0, offset)).limit(PAGE_SIZE)
    )).scalars().all()
    names = await _names(db, {t.user_id for t in rows})
    return {"tickets": [_summary(t, names) for t in rows], "total": total}


async def conversation(db: AsyncSession, actor_id: int, ticket_uuid: str) -> dict:
    """A ticket with all its messages, for the student who raised it and the org's administrators."""
    ticket, _ = await _load(db, actor_id, ticket_uuid)
    messages = (await db.execute(
        select(SupportMessage).where(SupportMessage.ticket_id == ticket.id).order_by(SupportMessage.created_at, SupportMessage.id)
    )).scalars().all()
    names = await _names(db, {m.author_id for m in messages if m.author_id} | {ticket.user_id})
    return {
        **_summary(ticket, names),
        "messages": [
            {"author": names.get(m.author_id, "Former member"), "from_staff": m.from_staff, "body": m.body, "at": m.created_at}
            for m in messages
        ],
    }


async def _tell_administrators(db: AsyncSession, ticket: SupportTicket, asker: Optional[User]) -> None:
    from src.services.notifications.emit import emit_admin

    await emit_admin(
        db, "support_ticket_opened", org_id=ticket.org_id, title=f"Support: {ticket.subject}"[:200],
        body=f"{_display_name(asker)} needs help", params={"actor": _display_name(asker), "subject": ticket.subject},
        data={"ticket": ticket.ticket_uuid}, actor_id=ticket.user_id, dedupe_key=None,
    )


async def _tell_student(db: AsyncSession, ticket: SupportTicket, body: str, now: datetime) -> None:
    from src.services.notifications.emit import emit
    from src.services.support.emails import email_answer

    await emit(
        db, "support_ticket_answered", [ticket.user_id], org_id=ticket.org_id, title="Your support ticket has an answer",
        body=ticket.subject, params={"subject": ticket.subject}, data={"ticket": ticket.ticket_uuid},
    )
    await email_answer(db, ticket, body, now)
