"""Zoom meetings through a Server-to-Server OAuth app.

The app uses the ``account_credentials`` grant: a token lasts an hour and there
is no refresh token, so a new one is requested when it is close to expiring or
when Zoom answers 401. Meetings are created for the host named in settings, by
email, because ``me`` does not work for this kind of app.

Not yet confirmed in a Zoom sandbox (record the result in the phase overview):
the exact create-meeting body and the granular scope the app needs
(``meeting:write:meeting:admin`` is expected).
"""

import base64
import os
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Awaitable, Callable, Optional
from urllib.parse import quote

import httpx

from src.services.meetings.http import send_with_backoff
from src.services.meetings.provider import Meeting, MeetingMissing, MeetingRequest, ProviderRefused

TOKEN_URL = "https://zoom.us/oauth/token"
API_URL = "https://api.zoom.us/v2"


@dataclass(frozen=True)
class ZoomSettings:
    account_id: str
    client_id: str
    client_secret: str
    host_email: str

    @classmethod
    def from_environment(cls) -> Optional["ZoomSettings"]:
        """The settings, or None when any is missing (the Zoom option is then hidden)."""
        values = [os.environ.get(f"STTIHUB_ZOOM_{name}", "").strip() for name in ("ACCOUNT_ID", "CLIENT_ID", "CLIENT_SECRET", "HOST_EMAIL")]
        return cls(*values) if all(values) else None


def _start(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def _duration_minutes(request: MeetingRequest) -> int:
    return max(1, round((request.ends_at - request.starts_at).total_seconds() / 60))


class ZoomProvider:
    name = "zoom"

    def __init__(
        self, client: httpx.AsyncClient, settings: ZoomSettings, *,
        sleep: Optional[Callable[[float], Awaitable[None]]] = None, clock: Callable[[], float] = time.monotonic,
    ):
        self._client, self._settings, self._clock = client, settings, clock
        self._sleep_kwargs = {"sleep": sleep} if sleep else {}
        self._token: Optional[str] = None
        self._token_expires_at = 0.0

    async def _access_token(self, *, renew: bool = False) -> str:
        if self._token and not renew and self._clock() < self._token_expires_at - 60:
            return self._token
        credentials = f"{self._settings.client_id}:{self._settings.client_secret}".encode()
        response = await send_with_backoff(
            self._client, "POST", TOKEN_URL, **self._sleep_kwargs,
            headers={"Authorization": "Basic " + base64.b64encode(credentials).decode()},
            data={"grant_type": "account_credentials", "account_id": self._settings.account_id},
        )
        if response.status_code != 200:
            raise ProviderRefused(f"Zoom refused the sign-in ({response.status_code})")
        body = response.json()
        self._token = body["access_token"]
        self._token_expires_at = self._clock() + float(body.get("expires_in", 3600))
        return self._token

    async def _call(self, method: str, path: str, **kwargs) -> httpx.Response:
        for renew in (False, True):
            token = await self._access_token(renew=renew)
            response = await send_with_backoff(
                self._client, method, f"{API_URL}{path}", headers={"Authorization": f"Bearer {token}"},
                **self._sleep_kwargs, **kwargs,
            )
            # An expired token is replaced once. A second 401 is a real refusal.
            if response.status_code != 401:
                return response
        return response

    @staticmethod
    def _body(request: MeetingRequest) -> dict:
        return {
            "topic": request.title, "type": 2, "start_time": _start(request.starts_at), "timezone": "UTC",
            "duration": _duration_minutes(request),
        }

    async def create(self, request: MeetingRequest) -> Meeting:
        host = quote(self._settings.host_email, safe="@")
        response = await self._call("POST", f"/users/{host}/meetings", json=self._body(request))
        if response.status_code != 201:
            raise ProviderRefused(f"Zoom could not create the meeting ({response.status_code})")
        data = response.json()
        return Meeting(external_id=str(data["id"]), join_url=data["join_url"], host_url=data.get("start_url"), state="ready")

    async def update(self, external_id: str, request: MeetingRequest) -> Meeting:
        response = await self._call("PATCH", f"/meetings/{external_id}", json=self._body(request))
        if response.status_code == 404:
            raise MeetingMissing("The meeting was deleted in Zoom")
        if response.status_code != 204:
            raise ProviderRefused(f"Zoom could not update the meeting ({response.status_code})")
        # A patch does not change the link.
        return await self.fetch(external_id)

    async def fetch(self, external_id: str) -> Meeting:
        response = await self._call("GET", f"/meetings/{external_id}")
        if response.status_code == 404:
            raise MeetingMissing("The meeting was deleted in Zoom")
        if response.status_code != 200:
            raise ProviderRefused(f"Zoom could not read the meeting ({response.status_code})")
        data = response.json()
        return Meeting(external_id=str(data["id"]), join_url=data["join_url"], host_url=data.get("start_url"), state="ready")

    async def cancel(self, external_id: str) -> None:
        response = await self._call("DELETE", f"/meetings/{external_id}")
        if response.status_code not in (204, 404):
            raise ProviderRefused(f"Zoom could not cancel the meeting ({response.status_code})")
