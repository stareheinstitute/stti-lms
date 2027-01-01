"""Support email, kept inside the mail provider's free allowance.

The Resend free plan allows 100 emails a day and 3,000 a month, and the rest of
the app (invitations, password resets) shares it. Support therefore:

* tells administrators with one **digest** per administrator listing every
  ticket waiting since the last one, never one email per ticket;
* emails a student when their ticket is answered, because that is what they
  are waiting for;
* stops sending when the last 24 hours already hold ``daily_budget()``
  recipients. Nothing is lost by stopping: the in-app notification always
  exists, and tickets not yet announced are put in the next digest that fits.
"""

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlmodel import col, func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.organizations import Organization
from src.db.support import OPEN, SupportEmailLog, SupportTicket
from src.db.users import User

logger = logging.getLogger(__name__)

DEFAULT_DAILY_BUDGET = 60  # recipients in 24 hours, of the provider's 100
MAX_TICKETS_IN_DIGEST = 20


def daily_budget() -> int:
    try:
        return max(0, int(os.getenv("STTIHUB_SUPPORT_EMAIL_DAILY_BUDGET", DEFAULT_DAILY_BUDGET)))
    except ValueError:
        return DEFAULT_DAILY_BUDGET


async def _room_left(db: AsyncSession, now: datetime) -> int:
    sent = (await db.execute(
        select(func.coalesce(func.sum(SupportEmailLog.recipients), 0)).where(SupportEmailLog.sent_at > now - timedelta(days=1))
    )).scalar_one()
    return max(0, daily_budget() - int(sent))


async def _branding(db: AsyncSession, org: Organization):
    from src.db.organization_config import OrganizationConfig
    from src.services.email.branding import resolve_org_email_branding
    from src.services.email.links import org_base_url

    config = (await db.execute(select(OrganizationConfig).where(OrganizationConfig.org_id == org.id))).scalars().first()
    branding = resolve_org_email_branding(org, config, None)
    return branding, (await org_base_url(org.slug, db, org.id)).rstrip("/")


def _send(branding, base_url: str, to: str, items: list[dict]) -> bool:
    from src.services.email.pipeline import send_email

    return send_email("notifications.digest", to, {"base_url": base_url, "items": items}, org=branding, lang=branding.lang) is not False


async def email_answer(db: AsyncSession, ticket: SupportTicket, body: str, now: Optional[datetime] = None) -> bool:
    """Email the student that their ticket was answered, unless today's budget is used up."""
    now = now or datetime.now(timezone.utc)
    try:
        student, org = await db.get(User, ticket.user_id), await db.get(Organization, ticket.org_id)
        if student is None or org is None or not student.email or await _room_left(db, now) < 1:
            return False
        branding, base = await _branding(db, org)
        item = {"title": f"Your support ticket has an answer: {ticket.subject}", "body": body[:300], "path": f"/support/{ticket.ticket_uuid}"}
        if not _send(branding, base, student.email, [item]):
            return False
        db.add(SupportEmailLog(org_id=org.id, sent_at=now, recipients=1))
        await db.commit()
        return True
    except Exception:
        logger.warning("Could not email the answer to ticket %s", ticket.ticket_uuid, exc_info=True)
        return False


async def _waiting_by_org(db: AsyncSession) -> dict[int, list[SupportTicket]]:
    rows = (await db.execute(
        select(SupportTicket).where(SupportTicket.status == OPEN, col(SupportTicket.admin_notified_at).is_(None))
        .order_by(SupportTicket.created_at)
    )).scalars().all()
    grouped: dict[int, list[SupportTicket]] = {}
    for ticket in rows:
        grouped.setdefault(ticket.org_id, []).append(ticket)
    return grouped


async def send_admin_digest(db: AsyncSession, now: Optional[datetime] = None) -> int:
    """One email per administrator per org listing the tickets waiting since the last digest; emails sent.

    If the budget cannot cover every administrator of an org, that org waits for the next run
    (its tickets stay unannounced) rather than some administrators being told and others not.
    """
    from src.services.demo.guards import is_demo_org
    from src.services.notifications.emit import admin_recipients

    now = now or datetime.now(timezone.utc)
    sent = 0
    for org_id, tickets in (await _waiting_by_org(db)).items():
        try:
            org = await db.get(Organization, org_id)
            if org is None or await is_demo_org(org_id, db):
                continue
            admins = [await db.get(User, uid) for uid in await admin_recipients(db, org_id, "support_ticket_opened")]
            recipients = [u for u in admins if u is not None and u.email]
            if not recipients or await _room_left(db, now) < len(recipients):
                continue
            branding, base = await _branding(db, org)
            items = [{"title": t.subject, "body": "", "path": f"/dash/support?ticket={t.ticket_uuid}"} for t in tickets[:MAX_TICKETS_IN_DIGEST]]
            delivered = sum(1 for admin in recipients if _send(branding, base, admin.email, items))
            for ticket in tickets:
                ticket.admin_notified_at = now
                db.add(ticket)
            db.add(SupportEmailLog(org_id=org_id, sent_at=now, recipients=delivered))
            await db.commit()
            sent += delivered
        except Exception:
            await db.rollback()
            logger.warning("Support digest for org %s failed", org_id, exc_info=True)
    return sent
