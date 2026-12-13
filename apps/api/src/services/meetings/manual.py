"""Pasted meeting links."""

from typing import Optional
from urllib.parse import urlsplit

from fastapi import HTTPException

# Hosts staff may paste without confirming: a link to anywhere else is allowed
# only when staff say they meant it.
KNOWN_MEETING_HOSTS = ("meet.google.com", "zoom.us", "teams.microsoft.com", "teams.live.com")
MAX_LINK_LENGTH = 500


def _is_known_host(host: str) -> bool:
    return any(host == known or host.endswith("." + known) for known in KNOWN_MEETING_HOSTS)


def checked_meeting_link(url: str, *, confirmed_host: bool = False) -> str:
    """The link, trimmed, if it is a safe https link to a meeting.

    Refuses anything that is not ``https``, links with a user name or password
    in them, and hosts outside ``KNOWN_MEETING_HOSTS`` unless ``confirmed_host``.
    """
    link = (url or "").strip()
    if not link or len(link) > MAX_LINK_LENGTH:
        raise HTTPException(status_code=422, detail="Paste a meeting link of up to 500 characters")
    parts = urlsplit(link)
    if parts.scheme != "https" or not parts.hostname:
        raise HTTPException(status_code=422, detail="The meeting link must start with https://")
    if parts.username or parts.password:
        raise HTTPException(status_code=422, detail="The meeting link must not contain a user name or password")
    if not _is_known_host(parts.hostname.lower()) and not confirmed_host:
        raise HTTPException(
            status_code=422,
            detail=f"{parts.hostname} is not a usual meeting site. Confirm that you trust it to use it.",
        )
    return link


def optional_link(url: Optional[str], *, confirmed_host: bool) -> Optional[str]:
    return checked_meeting_link(url, confirmed_host=confirmed_host) if url else None
