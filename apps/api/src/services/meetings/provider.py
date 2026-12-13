"""What a meeting provider (Google Meet, Zoom, a pasted link) can do.

Providers create, move and cancel the meeting behind one class session. They
return what happened; ``services/meetings/links.py`` stores it and decides who
may see it. Providers never touch the database.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Protocol


@dataclass(frozen=True)
class MeetingRequest:
    """What a provider needs to know about the session."""

    session_uuid: str
    title: str
    starts_at: datetime
    ends_at: datetime


@dataclass(frozen=True)
class Meeting:
    """The meeting a provider made. ``state`` is ``ready``, or ``pending`` while the
    provider is still preparing the link (the job queue asks again)."""

    external_id: Optional[str]
    join_url: Optional[str]
    host_url: Optional[str]
    state: str = "ready"


class MeetingProvider(Protocol):
    name: str

    async def create(self, request: MeetingRequest) -> Meeting: ...

    async def update(self, external_id: str, request: MeetingRequest) -> Meeting:
        """Move or rename the meeting. The join link stays the same."""
        ...

    async def fetch(self, external_id: str) -> Meeting:
        """Ask again about a meeting that was ``pending``."""
        ...

    async def cancel(self, external_id: str) -> None: ...


class ProviderError(Exception):
    """A meeting provider could not do what was asked."""


class ProviderUnavailable(ProviderError):
    """Rate limited or failing on its side. Worth trying again later."""


class ProviderNotConnected(ProviderError):
    """The institute's account is missing or was revoked. Needs an administrator."""


class MeetingMissing(ProviderError):
    """The meeting no longer exists at the provider."""


class ProviderRefused(ProviderError):
    """The provider answered, and the answer was no. Retrying will not help."""
