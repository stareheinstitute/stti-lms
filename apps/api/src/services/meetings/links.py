"""Who sees a session's meeting link, and how staff set one."""

from typing import Optional

from fastapi import HTTPException
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.class_sessions import ClassSession, ClassSessionPrivate
from src.db.classes import TeachingClass
from src.services.classes import access
from src.services.meetings.manual import optional_link


async def _load(db: AsyncSession, class_uuid: str, session_uuid: str) -> tuple[TeachingClass, ClassSession]:
    klass = await access.load_class(db, class_uuid)
    session = (await db.execute(
        select(ClassSession).where(ClassSession.session_uuid == session_uuid, ClassSession.class_id == klass.id)
    )).scalars().first()
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return klass, session


async def link_for(db: AsyncSession, user_id: int, class_uuid: str, session_uuid: str) -> dict:
    """The meeting of a session, as this person may see it.

    Staff get the join link and the host link. Students enrolled in the class
    get the join link only. Anyone else is refused, and nobody gets a link to a
    cancelled session.
    """
    klass, is_staff = await access.require_class_member(db, user_id, class_uuid)
    _, session = await _load(db, klass.class_uuid, session_uuid)
    private = await db.get(ClassSessionPrivate, session.id)
    state = private.sync_state if private else "ready"
    if session.status == "cancelled":
        return {"provider": session.provider, "state": "cancelled", "join_url": None, "host_url": None}
    return {
        "provider": session.provider,
        "state": state,
        "join_url": session.join_url,
        "host_url": private.host_url if (is_staff and private) else None,
    }


async def set_manual_link(
    db: AsyncSession, user_id: int, class_uuid: str, session_uuid: str, *, join_url: Optional[str],
    host_url: Optional[str] = None, confirmed_host: bool = False,
) -> dict:
    """Staff paste a link (or clear it with ``join_url=None``)."""
    klass = await access.require_class_staff(db, user_id, class_uuid)
    _, session = await _load(db, klass.class_uuid, session_uuid)
    join = optional_link(join_url, confirmed_host=confirmed_host)
    host = optional_link(host_url, confirmed_host=confirmed_host)
    private = await db.get(ClassSessionPrivate, session.id)
    if private is None:
        private = ClassSessionPrivate(session_id=session.id)
        db.add(private)
    session.provider = "manual" if join else "none"
    session.join_url = join
    private.host_url, private.external_id, private.sync_state, private.error = host, None, "ready", None
    await db.commit()
    return await link_for(db, user_id, class_uuid, session_uuid)
