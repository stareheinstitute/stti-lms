"""Google Meet through the Calendar API, from one organiser account.

The institute connects a Google account once; its refresh token is stored
encrypted. Each session becomes an event on that account's calendar with a Meet
conference attached. Google makes the conference in the background, so a new
event may answer ``pending`` first and be asked about again.

Verified against the Calendar API reference: ``conferenceData.createRequest``
with ``conferenceDataVersion=1`` and a new ``requestId`` per attempt, and a
status of pending, success or failure.
"""

import hashlib
import time
from datetime import datetime
from typing import Awaitable, Callable, Optional
from uuid import uuid4

import httpx

from src.services.meetings.http import send_with_backoff
from src.services.meetings.provider import (
    Meeting,
    MeetingMissing,
    MeetingRequest,
    ProviderNotConnected,
    ProviderRefused,
)

TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
SCOPE = "https://www.googleapis.com/auth/calendar.events"


def event_id_for(session_uuid: str) -> str:
    """A stable Calendar event id for a session, so creating twice finds the
    first event instead of making a second. Calendar ids are 5 to 1024 characters
    of a to v and 0 to 9."""
    return hashlib.sha1(session_uuid.encode()).hexdigest()  # hex digits are all in a-v0-9


def _instant(value: datetime) -> dict:
    return {"dateTime": value.isoformat().replace("+00:00", "Z"), "timeZone": "UTC"}


def _meeting(event: dict) -> Meeting:
    request = (event.get("conferenceData") or {}).get("createRequest") or {}
    status = (request.get("status") or {}).get("statusCode")
    if status == "failure":
        raise ProviderRefused("Google could not create the Meet conference")
    link = event.get("hangoutLink")
    if status == "pending" or not link:
        return Meeting(external_id=event["id"], join_url=None, host_url=None, state="pending")
    return Meeting(external_id=event["id"], join_url=link, host_url=link, state="ready")


class GoogleMeetProvider:
    name = "google_meet"

    def __init__(
        self, client: httpx.AsyncClient, *, client_id: str, client_secret: str, refresh_token: str,
        on_revoked: Callable[[], Awaitable[None]], sleep: Optional[Callable[[float], Awaitable[None]]] = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._client = client
        self._client_id, self._client_secret, self._refresh_token = client_id, client_secret, refresh_token
        self._on_revoked = on_revoked
        self._clock = clock
        self._sleep_kwargs = {"sleep": sleep} if sleep else {}
        self._token: Optional[str] = None
        self._token_expires_at = 0.0

    async def _access_token(self) -> str:
        if self._token and self._clock() < self._token_expires_at - 60:
            return self._token
        response = await send_with_backoff(
            self._client, "POST", TOKEN_URL, **self._sleep_kwargs,
            data={
                "client_id": self._client_id, "client_secret": self._client_secret,
                "refresh_token": self._refresh_token, "grant_type": "refresh_token",
            },
        )
        body = response.json() if response.content else {}
        if response.status_code in (400, 401) and body.get("error") == "invalid_grant":
            # Revoked, or expired (an app still in testing issues short-lived refresh tokens).
            await self._on_revoked()
            raise ProviderNotConnected("The connected Google account no longer allows access. Connect it again.")
        if response.status_code != 200:
            raise ProviderRefused(f"Google refused the sign-in ({response.status_code})")
        self._token = body["access_token"]
        self._token_expires_at = self._clock() + float(body.get("expires_in", 3600))
        return self._token

    async def _call(self, method: str, url: str, **kwargs) -> httpx.Response:
        token = await self._access_token()
        return await send_with_backoff(
            self._client, method, url, headers={"Authorization": f"Bearer {token}"}, **self._sleep_kwargs, **kwargs
        )

    @staticmethod
    def _event_body(request: MeetingRequest) -> dict:
        return {"summary": request.title, "start": _instant(request.starts_at), "end": _instant(request.ends_at)}

    async def create(self, request: MeetingRequest) -> Meeting:
        body = {
            "id": event_id_for(request.session_uuid),
            **self._event_body(request),
            "conferenceData": {"createRequest": {"requestId": str(uuid4()), "conferenceSolutionKey": {"type": "hangoutsMeet"}}},
        }
        response = await self._call("POST", EVENTS_URL, params={"conferenceDataVersion": 1}, json=body)
        if response.status_code == 409:
            # A earlier attempt made the event but did not report back.
            return await self.fetch(body["id"])
        if response.status_code != 200:
            raise ProviderRefused(f"Google could not create the event ({response.status_code})")
        return _meeting(response.json())

    async def update(self, external_id: str, request: MeetingRequest) -> Meeting:
        response = await self._call(
            "PATCH", f"{EVENTS_URL}/{external_id}", params={"conferenceDataVersion": 1}, json=self._event_body(request)
        )
        if response.status_code in (404, 410):
            raise MeetingMissing("The event was deleted in Google Calendar")
        if response.status_code != 200:
            raise ProviderRefused(f"Google could not update the event ({response.status_code})")
        return _meeting(response.json())

    async def fetch(self, external_id: str) -> Meeting:
        response = await self._call("GET", f"{EVENTS_URL}/{external_id}")
        if response.status_code in (404, 410):
            raise MeetingMissing("The event was deleted in Google Calendar")
        if response.status_code != 200:
            raise ProviderRefused(f"Google could not read the event ({response.status_code})")
        return _meeting(response.json())

    async def cancel(self, external_id: str) -> None:
        response = await self._call("DELETE", f"{EVENTS_URL}/{external_id}")
        if response.status_code not in (200, 204, 404, 410):
            raise ProviderRefused(f"Google could not cancel the event ({response.status_code})")
