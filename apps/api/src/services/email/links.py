"""
Links into an org's website, for email sent from background jobs.

The frontend addresses a course by its bare uuid while the database column
stores it with a ``course_`` prefix, so a URL built from the stored value is a
dead link.
"""

from typing import Optional
from urllib.parse import quote

from src.services.email.utils import get_org_signup_base_url


def strip_course_prefix(course_uuid: str) -> str:
    """``course_abc123`` -> ``abc123``, matching the frontend's URL shape."""
    return (course_uuid or "").replace("course_", "", 1)


async def org_base_url(org_slug: str, db_session=None, org_id: Optional[int] = None) -> str:
    """Frontend base URL for an org, honouring its verified custom domain.

    Preferring the custom domain is not cosmetic: an org that has one keeps its
    session there, so a link to the generic ``{slug}.{domain}`` subdomain would
    land the reader cross-origin and bounce them to a login screen.
    """
    return (await get_org_signup_base_url(org_slug, None, db_session, org_id)).rstrip("/")


def public_course_url(base: str, course_uuid: str) -> str:
    """The shareable, learner-facing course page."""
    bare = quote(strip_course_prefix(course_uuid), safe="")
    return f"{base}/course/{bare}"
