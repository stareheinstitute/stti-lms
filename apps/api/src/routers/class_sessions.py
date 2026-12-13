"""Timetables, days off and the sessions of a class (staff only; students see
their sessions on the calendar)."""

from datetime import date, datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.services.calendar.types import iso_utc
from src.services.classes import sessions
from src.services.meetings import links, service as meetings

router = APIRouter()


class RuleCreate(BaseModel):
    weekday: int
    starts_at: str = Field(description="Local start time, like 09:00")
    duration_minutes: int
    valid_from: Optional[date] = None
    valid_until: Optional[date] = None


class ExceptionCreate(BaseModel):
    org_id: int
    scope: Literal["org", "intake", "class"]
    scope_key: Optional[str] = Field(default=None, description="Intake id or class uuid; empty for the institute")
    kind: Literal["holiday", "open"] = "holiday"
    name: str
    starts_on: date
    ends_on: date


class SessionCreate(BaseModel):
    starts_at: datetime
    ends_at: datetime
    title: Optional[str] = None


class SessionChange(BaseModel):
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    title: Optional[str] = None
    cancelled: Optional[bool] = None
    counts_for_attendance: Optional[bool] = None


class MeetingRequestBody(BaseModel):
    provider: Literal["google_meet", "zoom"]


class LinkSet(BaseModel):
    join_url: Optional[str] = None
    host_url: Optional[str] = None
    confirmed_host: bool = False


def _rule(rule) -> dict:
    return {
        "id": rule.id, "weekday": rule.weekday, "starts_at": rule.starts_at_local.strftime("%H:%M"),
        "duration_minutes": rule.duration_minutes, "valid_from": rule.valid_from, "valid_until": rule.valid_until,
    }


def _exception(row) -> dict:
    return {
        "id": row.id, "scope": row.scope, "kind": row.kind, "name": row.name, "intake_id": row.intake_id,
        "starts_on": row.starts_on, "ends_on": row.ends_on,
    }


def _session(session) -> dict:
    return {
        "session_uuid": session.session_uuid, "title": session.title, "starts_at": iso_utc(session.starts_at),
        "ends_at": iso_utc(session.ends_at), "status": session.status, "cancel_reason": session.cancel_reason,
        "source": session.source, "edited": session.edited, "counts_for_attendance": session.counts_for_attendance,
        "provider": session.provider, "has_link": bool(session.join_url) and session.status != "cancelled",
    }


# Fixed paths come first so "exceptions" is never read as a class uuid.


@router.get("/exceptions", summary="Institute and intake holidays")
async def api_list_exceptions(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return [_exception(row) for row in await sessions.list_exceptions(db, user.id, org_id)]


@router.post("/exceptions", summary="Add days off, or days a class meets")
async def api_add_exception(body: ExceptionCreate, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    row = await sessions.add_exception(
        db, user.id, body.org_id, scope=body.scope, scope_key=body.scope_key, kind=body.kind, name=body.name,
        starts_on=body.starts_on, ends_on=body.ends_on,
    )
    return _exception(row)


@router.delete("/exceptions/{exception_id}", summary="Remove days off")
async def api_remove_exception(exception_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    await sessions.remove_exception(db, user.id, exception_id)
    return {"ok": True}


@router.get("/providers", summary="Which meeting services staff can use")
async def api_providers(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    from src.security.org_auth import require_org_membership

    await require_org_membership(user.id, org_id, db)
    return {"providers": await meetings.available_providers(db, org_id)}


@router.get("/{class_uuid}", summary="A class's timetable, holidays and sessions")
async def api_timetable(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    found = await sessions.timetable_of(db, user.id, class_uuid)
    return {
        "live_classes": found["live_classes"],
        "timezone": found["timezone"],
        "rules": [_rule(r) for r in found["rules"]],
        "exceptions": [_exception(e) for e in found["exceptions"]],
        "sessions": [_session(s) for s in found["sessions"]],
    }


@router.get("/{class_uuid}/schedule", summary="The sessions of a class, for its staff and students")
async def api_schedule(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return [_session(s) for s in await sessions.schedule_of(db, user.id, class_uuid)]


@router.post("/{class_uuid}/rules", summary="Add a weekly slot")
async def api_add_rule(class_uuid: str, body: RuleCreate, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return _rule(await sessions.add_rule(
        db, user.id, class_uuid, weekday=body.weekday, starts_at=body.starts_at,
        duration_minutes=body.duration_minutes, valid_from=body.valid_from, valid_until=body.valid_until,
    ))


@router.delete("/{class_uuid}/rules/{rule_id}", summary="Remove a weekly slot")
async def api_remove_rule(class_uuid: str, rule_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    await sessions.remove_rule(db, user.id, class_uuid, rule_id)
    return {"ok": True}


@router.post("/{class_uuid}/sessions", summary="Add a one-off session")
async def api_add_session(class_uuid: str, body: SessionCreate, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return _session(await sessions.add_session(db, user.id, class_uuid, starts_at=body.starts_at, ends_at=body.ends_at, title=body.title))


@router.patch("/{class_uuid}/sessions/{session_uuid}", summary="Move, rename, cancel or restore a session")
async def api_change_session(
    class_uuid: str, session_uuid: str, body: SessionChange, user=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db_session),
):
    return _session(await sessions.change_session(db, user.id, class_uuid, session_uuid, **body.model_dump(exclude_unset=True)))


@router.get("/{class_uuid}/sessions/{session_uuid}/link", summary="The meeting link of a session, for people in the class")
async def api_session_link(class_uuid: str, session_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await links.link_for(db, user.id, class_uuid, session_uuid)


@router.put("/{class_uuid}/sessions/{session_uuid}/link", summary="Paste, or clear, a session's meeting link")
async def api_set_session_link(
    class_uuid: str, session_uuid: str, body: LinkSet, user=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await links.set_manual_link(
        db, user.id, class_uuid, session_uuid, join_url=body.join_url, host_url=body.host_url,
        confirmed_host=body.confirmed_host,
    )


@router.post("/{class_uuid}/sessions/{session_uuid}/meeting", summary="Ask for a Google Meet or Zoom meeting for a session")
async def api_request_meeting(
    class_uuid: str, session_uuid: str, body: MeetingRequestBody, user=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await meetings.request_meeting(db, user.id, class_uuid, session_uuid, body.provider)
