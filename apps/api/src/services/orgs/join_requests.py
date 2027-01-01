"""Asking to join an institute, and deciding on those who asked."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, Request
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.join_requests import OrgJoinRequest
from src.db.organizations import Organization
from src.db.users import User
from src.security.org_auth import get_user_org, require_org_admin

logger = logging.getLogger(__name__)

MEMBER_ROLE_ID = 4
NOTIFY_EVERY = timedelta(days=1)


async def latest_request(db: AsyncSession, org_id: int, user_id: int) -> Optional[OrgJoinRequest]:
    query = (
        select(OrgJoinRequest)
        .where(OrgJoinRequest.org_id == org_id, OrgJoinRequest.user_id == user_id)
        .order_by(col(OrgJoinRequest.id).desc())
    )
    return (await db.execute(query)).scalars().first()


async def request_to_join(db: AsyncSession, org_id: int, user_id: int) -> OrgJoinRequest:
    """Put the person in the queue. Asking again while waiting changes
    nothing; asking after a rejection opens a new request."""
    current = await latest_request(db, org_id, user_id)
    if current is not None and current.status == "pending":
        return current
    asked = OrgJoinRequest(org_id=org_id, user_id=user_id)
    db.add(asked)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        return await latest_request(db, org_id, user_id)
    await db.refresh(asked)
    await _tell_admins(db, asked)
    return asked


async def _tell_admins(db: AsyncSession, asked: OrgJoinRequest) -> None:
    """At most once a day, however many people ask."""
    from src.services.notifications.emit import emit_admin

    since = datetime.now(timezone.utc) - NOTIFY_EVERY
    query = select(OrgJoinRequest.id).where(
        OrgJoinRequest.org_id == asked.org_id, col(OrgJoinRequest.admins_notified_at) > since
    )
    if (await db.execute(query.limit(1))).first() is not None:
        return
    asked.admins_notified_at = datetime.now(timezone.utc)
    db.add(asked)
    await db.commit()
    await emit_admin(
        db, "join_request", org_id=asked.org_id, title="People are waiting to join",
        body="Open join requests to approve or reject them", path="/dash/users/requests",
    )
    await db.refresh(asked)


async def list_requests(db: AsyncSession, admin_id: int, org_id: int, status: str = "pending") -> list[dict]:
    await require_org_admin(admin_id, org_id, db)
    query = (
        select(OrgJoinRequest, User)
        .join(User, User.id == OrgJoinRequest.user_id)
        .where(OrgJoinRequest.org_id == org_id, OrgJoinRequest.status == status)
        .order_by(col(OrgJoinRequest.id))
    )
    return [
        {
            "id": asked.id,
            "status": asked.status,
            "reason": asked.reason,
            "created_at": asked.created_at,
            "decided_at": asked.decided_at,
            "name": f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username,
            "email": user.email,
            "email_verified": user.email_verified,
        }
        for asked, user in (await db.execute(query)).all()
    ]


async def _decide(db: AsyncSession, admin_id: int, request_id: int, status: str, reason: str = "") -> tuple[OrgJoinRequest, bool]:
    """Move a pending request to ``status``. The bool is False when it had
    already been decided this way (two administrators clicking at once)."""
    asked = await db.get(OrgJoinRequest, request_id)
    if asked is None:
        raise HTTPException(status_code=404, detail="Request not found")
    await require_org_admin(admin_id, asked.org_id, db)
    claim = (
        update(OrgJoinRequest)
        .where(col(OrgJoinRequest.id) == request_id, col(OrgJoinRequest.status) == "pending")
        .values(status=status, reason=reason, decided_by=admin_id, decided_at=datetime.now(timezone.utc))
        .execution_options(synchronize_session=False)
    )
    won = (await db.execute(claim)).rowcount == 1
    await db.refresh(asked)
    if not won and asked.status != status:
        raise HTTPException(status_code=409, detail=f"This request was already {asked.status}")
    return asked, won


def _audit_join_decision(action: str, admin_id: int, asked: OrgJoinRequest) -> None:
    from src.services.audit.org_log import record_event

    record_event(
        None, action=action, org_id=asked.org_id, actor=admin_id, target_type="user", target_id=asked.user_id,
        reason=asked.reason or None,
    )


async def approve(
    request: Optional[Request], db: AsyncSession, admin_id: int, request_id: int, class_uuid: Optional[str] = None
) -> dict:
    """Make them a member, and optionally enrol them in a class. If the class
    refuses them they are still a member, and the result says why."""
    from src.routers.users import _invalidate_session_cache
    from src.services.classes.access import load_class
    from src.services.classes.enrollment import enroll
    from src.services.orgs.invitations.apply import stage_membership
    from src.services.orgs.join_notifications import notify_user_joined_org

    klass = await load_class(db, class_uuid) if class_uuid else None
    asked, won = await _decide(db, admin_id, request_id, "approved")
    if klass is not None and klass.org_id != asked.org_id:
        await db.rollback()
        raise HTTPException(status_code=404, detail="Class not found")
    user_id, org_id = asked.user_id, asked.org_id
    if await get_user_org(user_id, org_id, db) is None:
        await stage_membership(db, user_id, org_id, MEMBER_ROLE_ID)
    await db.commit()
    _invalidate_session_cache(user_id)
    if won:
        _audit_join_decision("members.join_request.approved", admin_id, asked)
        await notify_user_joined_org(request, db, await db.get(User, user_id), org_id)

    result = {"status": "approved", "class_error": None}
    if klass is not None:
        await db.refresh(klass)
        try:
            await enroll(db, klass, user_id, "approval", actor_id=admin_id)
        except HTTPException as refused:
            result["class_error"] = refused.detail
    return result


async def reject(db: AsyncSession, admin_id: int, request_id: int, reason: str) -> dict:
    asked, won = await _decide(db, admin_id, request_id, "rejected", reason.strip()[:500])
    org_id, user_id, reason = asked.org_id, asked.user_id, asked.reason
    await db.commit()
    if won:
        _audit_join_decision("members.join_request.rejected", admin_id, asked)
        await _email_rejection(db, org_id, user_id, reason)
    return {"status": "rejected"}


async def _email_rejection(db: AsyncSession, org_id: int, user_id: int, reason: str) -> None:
    """Best effort: the decision stands even if the mail server is down."""
    from src.services.email.pipeline import send_email

    try:
        user = await db.get(User, user_id)
        org = await db.get(Organization, org_id)
        send_email("org.join_declined", user.email, {"org_name": org.name, "reason": reason})
    except Exception:
        logger.warning("Could not email the rejection of user %s for org %s", user_id, org_id, exc_info=True)
