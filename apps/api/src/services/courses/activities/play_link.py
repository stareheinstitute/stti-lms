"""Play activities (``TYPE_PLAY``): a course activity that runs one
step-by-step Play of the organization, linked by ``content.playground_uuid``.

Plays are not part of this app: no play activity can be made and none is ever
available to learners.
"""

from fastapi import HTTPException, Request
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.courses.activities import ActivitySubTypeEnum, ActivityTypeEnum

PLAY_LINK_KEY = "playground_uuid"


def is_play_type(activity_type) -> bool:
    return getattr(activity_type, "value", activity_type) == ActivityTypeEnum.TYPE_PLAY.value


async def play_activity_content(
    request: Request,
    content: dict | None,
    org_id: int,
    current_user,
    db_session: AsyncSession,
) -> dict:
    """Always refuses: plays are not part of this app."""
    raise HTTPException(status_code=403, detail="Play activities are not available")


async def play_is_available(activity, db_session: AsyncSession) -> bool:
    """Never: plays are not part of this app, so a play activity can't hold
    learners back and they mark it complete themselves."""
    return False


PLAY_SUBTYPE = ActivitySubTypeEnum.SUBTYPE_PLAY
