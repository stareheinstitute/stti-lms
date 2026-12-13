"""Creating, moving and cancelling the real meeting behind a class session.

Staff ask for a meeting; the provider call happens later, in a queued job, never
inside the request. Each run is safe to repeat: a session that already has a
meeting is updated rather than created again.
"""

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Awaitable, Callable, Optional

import httpx
from fastapi import HTTPException
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.class_sessions import ClassSession, ClassSessionPrivate
from src.db.classes import TeachingClass
from src.db.integration_credentials import IntegrationCredential
from src.services.classes import access
from src.services.jobs import queue
from src.services.meetings.google_meet import GoogleMeetProvider
from src.services.meetings.provider import (
    MeetingMissing,
    MeetingProvider,
    MeetingRequest,
    ProviderNotConnected,
    ProviderRefused,
    ProviderUnavailable,
)
from src.services.meetings.zoom import ZoomProvider, ZoomSettings
from src.services.webhooks.crypto import decrypt_secret

logger = logging.getLogger(__name__)

GOOGLE_PROVIDER = "google_meet"
ZOOM_PROVIDER = "zoom"
#: Google credentials are stored under this name.
GOOGLE_CREDENTIAL = "google_calendar"
#: A conference still pending after this many 30-second looks is given up on.
MAX_POLLS = 10
POLL_DELAY = timedelta(seconds=30)

Factory = Callable[[AsyncSession, int], Awaitable[Optional[MeetingProvider]]]


def new_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=20.0)


def google_oauth_settings() -> Optional[tuple[str, str]]:
    client_id = os.environ.get("STTIHUB_GOOGLE_CALENDAR_CLIENT_ID", "").strip()
    client_secret = os.environ.get("STTIHUB_GOOGLE_CALENDAR_CLIENT_SECRET", "").strip()
    return (client_id, client_secret) if client_id and client_secret else None


async def _revoked(db: AsyncSession, credential: IntegrationCredential) -> None:
    """Mark the account disconnected and tell the administrators. Old links stay."""
    from src.services.notifications.emit import emit_admin

    credential.status = "disconnected"
    credential.updated_at = datetime.now(timezone.utc)
    db.add(credential)
    await db.commit()
    await emit_admin(
        db, "meeting_provider_disconnected", org_id=credential.org_id,
        title="Google Meet was disconnected. Connect the account again to make new meeting links.",
    )


async def _google(db: AsyncSession, org_id: int) -> Optional[MeetingProvider]:
    settings = google_oauth_settings()
    credential = (await db.execute(
        select(IntegrationCredential).where(IntegrationCredential.org_id == org_id, IntegrationCredential.provider == GOOGLE_CREDENTIAL)
    )).scalars().first()
    if settings is None or credential is None or credential.status != "connected":
        return None
    return GoogleMeetProvider(
        new_http_client(), client_id=settings[0], client_secret=settings[1],
        refresh_token=decrypt_secret(credential.encrypted_token), on_revoked=lambda: _revoked(db, credential),
    )


async def _zoom(db: AsyncSession, org_id: int) -> Optional[MeetingProvider]:
    settings = ZoomSettings.from_environment()
    return ZoomProvider(new_http_client(), settings) if settings else None


#: Provider name -> how to build it for an institute; None means "not set up".
PROVIDER_FACTORIES: dict[str, Factory] = {GOOGLE_PROVIDER: _google, ZOOM_PROVIDER: _zoom}


async def available_providers(db: AsyncSession, org_id: int) -> list[str]:
    """What staff may pick: pasted links always, and each provider that is set up."""
    ready = [name for name, factory in PROVIDER_FACTORIES.items() if await factory(db, org_id) is not None]
    return ["manual", *ready]


def _request_for(session: ClassSession, klass: TeachingClass) -> MeetingRequest:
    title = f"{klass.name}: {session.title}" if session.title else klass.name
    return MeetingRequest(session_uuid=session.session_uuid, title=title, starts_at=_utc(session.starts_at), ends_at=_utc(session.ends_at))


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


async def _private(db: AsyncSession, session: ClassSession) -> ClassSessionPrivate:
    private = await db.get(ClassSessionPrivate, session.id)
    if private is None:
        private = ClassSessionPrivate(session_id=session.id)
        db.add(private)
    return private


async def overlapping_sessions(db: AsyncSession, session: ClassSession, provider: str) -> list[dict]:
    """Other sessions of the institute on the same provider account that overlap
    this one. One host cannot run two meetings at once."""
    rows = (await db.execute(
        select(ClassSession, TeachingClass)
        .join(TeachingClass, TeachingClass.id == ClassSession.class_id)  # type: ignore[arg-type]
        .where(
            ClassSession.org_id == session.org_id, ClassSession.provider == provider, ClassSession.status == "scheduled",
            ClassSession.id != session.id, ClassSession.starts_at < session.ends_at, ClassSession.ends_at > session.starts_at,
        )
    )).all()
    return [{"class": klass.name, "starts_at": _utc(other.starts_at).isoformat()} for other, klass in rows]


async def request_meeting(db: AsyncSession, user_id: int, class_uuid: str, session_uuid: str, provider: str) -> dict:
    """Staff ask for a Google Meet or Zoom meeting for a session. Returns the
    state (``pending``: the job will make it) and any overlapping sessions."""
    klass = await access.require_class_staff(db, user_id, class_uuid)
    session = (await db.execute(
        select(ClassSession).where(ClassSession.session_uuid == session_uuid, ClassSession.class_id == klass.id)
    )).scalars().first()
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if provider not in PROVIDER_FACTORIES or await PROVIDER_FACTORIES[provider](db, klass.org_id) is None:
        raise HTTPException(status_code=409, detail="That meeting service is not set up for this institute")
    if session.status == "cancelled":
        raise HTTPException(status_code=409, detail="This session is cancelled")
    private = await _private(db, session)
    if session.provider != provider and session.provider in PROVIDER_FACTORIES and private.external_id:
        await enqueue_cancel(db, session.provider, session.org_id, private.external_id)
    if session.provider != provider:
        session.join_url, private.external_id, private.host_url = None, None, None
    session.provider = provider
    private.sync_state, private.error = "pending", None
    warnings = await overlapping_sessions(db, session, provider)
    await db.commit()
    await queue.enqueue(db, "meeting_sync", {"session_id": session.id, "polls": 0})
    return {"state": "pending", "overlaps": warnings}


async def enqueue_cancel(db: AsyncSession, provider: str, org_id: int, external_id: str) -> None:
    await queue.enqueue(db, "meeting_cancel", {"provider": provider, "org_id": org_id, "external_id": external_id})


async def session_changed(db: AsyncSession, session: ClassSession) -> None:
    """Call after staff move, rename, cancel or restore a session: the meeting
    behind it follows."""
    if session.provider in PROVIDER_FACTORIES:
        await queue.enqueue(db, "meeting_sync", {"session_id": session.id, "polls": 0})


async def _fail(db: AsyncSession, private: ClassSessionPrivate, message: str) -> None:
    private.sync_state, private.error, private.updated_at = "failed", message[:300], datetime.now(timezone.utc)
    await db.commit()


async def run_meeting_sync(db: AsyncSession, payload: dict, now: Optional[datetime] = None) -> None:
    """The ``meeting_sync`` job. Raises ``ProviderUnavailable`` so the queue tries
    again later; every other outcome is recorded on the session."""
    now = now or datetime.now(timezone.utc)
    session = await db.get(ClassSession, payload["session_id"])
    if session is None or session.provider not in PROVIDER_FACTORIES:
        return
    klass = await db.get(TeachingClass, session.class_id)
    private = await _private(db, session)
    provider = await PROVIDER_FACTORIES[session.provider](db, session.org_id)
    if provider is None:
        await _fail(db, private, "The meeting service is not connected. An administrator must connect it again.")
        return
    try:
        meeting = await _talk_to(provider, session, klass, private, polling=payload.get("polls", 0) > 0)
    except ProviderNotConnected as exc:
        await _fail(db, private, str(exc))
        return
    except MeetingMissing as exc:
        private.external_id = None
        await _fail(db, private, f"{exc}. Ask for a new meeting to replace it.")
        return
    except ProviderRefused as exc:
        await _fail(db, private, str(exc))
        return
    except ProviderUnavailable:
        raise
    finally:
        await _close(provider)
    await _record(db, session, private, meeting, payload.get("polls", 0), now)


async def _talk_to(provider: MeetingProvider, session: ClassSession, klass: TeachingClass, private: ClassSessionPrivate, *, polling: bool):
    request = _request_for(session, klass)
    if session.status == "cancelled":
        if private.external_id:
            await provider.cancel(private.external_id)
            private.external_id = None
        session.join_url, private.host_url = None, None
        return None
    if private.external_id is None:
        meeting = await provider.create(request)
        private.external_id = meeting.external_id
        return meeting
    if polling:
        return await provider.fetch(private.external_id)
    return await provider.update(private.external_id, request)


async def _record(db: AsyncSession, session: ClassSession, private: ClassSessionPrivate, meeting, polls: int, now: datetime) -> None:
    private.updated_at = now
    if meeting is None:
        private.sync_state, private.error = "ready", None
    elif meeting.state == "pending":
        if polls + 1 >= MAX_POLLS:
            private.sync_state, private.error = "failed", "The meeting link was not ready in time. Ask for it again."
        else:
            private.sync_state = "pending"
    else:
        session.join_url = meeting.join_url or session.join_url
        private.host_url = meeting.host_url or private.host_url
        private.sync_state, private.error = "ready", None
    await db.commit()
    if meeting is not None and meeting.state == "pending" and polls + 1 < MAX_POLLS:
        await queue.enqueue(db, "meeting_sync", {"session_id": session.id, "polls": polls + 1}, run_after=now + POLL_DELAY)


async def _close(provider: MeetingProvider) -> None:
    client = getattr(provider, "_client", None)
    if client is not None:
        await client.aclose()


async def run_meeting_cancel(db: AsyncSession, payload: dict) -> None:
    """The ``meeting_cancel`` job: remove a meeting whose session no longer exists."""
    factory = PROVIDER_FACTORIES.get(payload["provider"])
    provider = await factory(db, payload["org_id"]) if factory else None
    if provider is None:
        return
    try:
        await provider.cancel(payload["external_id"])
    except (ProviderNotConnected, ProviderRefused, MeetingMissing):
        logger.warning("Could not cancel a %s meeting", payload["provider"])
    finally:
        await _close(provider)
