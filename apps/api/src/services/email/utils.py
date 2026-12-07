import logging
import os
import re
from typing import Optional
from urllib.parse import urlparse

from fastapi import Request
from config.config import get_sttihub_config

logger = logging.getLogger(__name__)

# An org slug is a single DNS label.
ORG_SLUG_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def _configured_host(cfg_value: Optional[str]) -> str:
    """Bare, lowercase hostname of a configured domain value, "" when unset.

    frontend_domain/domain may be a full URL, a bare host, or a "host:port" with
    no scheme (the shipped default is "localhost:3000"). urlparse only populates
    .hostname when a scheme or leading "//" is present, so prefix "//" for
    schemeless values; otherwise the port would leak into the host and never
    match a request host (which is always port-less).
    """
    cfg_value = (cfg_value or "").strip().rstrip("/")
    if not cfg_value:
        return ""
    parsed = urlparse(cfg_value if "://" in cfg_value else f"//{cfg_value}")
    host = parsed.hostname or cfg_value
    return host.removeprefix("www.").lower()


def _is_allowed_base_url(url: str) -> bool:
    """Validate that a URL is an allowed origin for email links: a configured
    host, or localhost in development mode. ``url`` comes from an
    attacker-controllable Origin/Referer header."""
    config = get_sttihub_config()
    parsed = urlparse(url.rstrip("/"))
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False

    req_host = parsed.hostname.removeprefix("www.").lower()
    configured_hosts = {
        _configured_host(config.hosting_config.domain),
        _configured_host(config.hosting_config.frontend_domain),
    } - {""}
    if req_host in configured_hosts:
        return True
    return config.general_config.development_mode and req_host in ("localhost", "127.0.0.1")


def _configured_frontend_base_url() -> Optional[str]:
    """Request-free frontend base URL, for callers with no HTTP request.

    Background jobs (cron-invoked lifecycle mail) build links outside any
    request, so the request-derived fallbacks below are unavailable to them.
    Resolve from explicit config instead; returns None when nothing usable is
    configured, so callers can decide whether that is fatal.
    """
    platform_url = os.environ.get("STTIHUB_PLATFORM_URL")
    if platform_url:
        return platform_url.rstrip("/")

    config = get_sttihub_config()
    scheme = "https" if config.hosting_config.ssl else "http"
    frontend_domain = (config.hosting_config.frontend_domain or "").strip().rstrip("/")
    if frontend_domain and "localhost" not in frontend_domain:
        return f"{scheme}://{frontend_domain}"

    base_domain = (config.hosting_config.domain or "").strip().rstrip("/")
    if base_domain and "localhost" not in base_domain:
        return f"{scheme}://{base_domain}"

    return None


# Known debt (phase 00 overview): with one organisation, ``org_slug``,
# ``db_session`` and ``org_id`` are unused; collapse the callers when invitation
# links are rebuilt.
async def get_org_signup_base_url(
    org_slug: str,
    request: Optional[Request] = None,
    db_session=None,
    org_id: Optional[int] = None,
) -> str:
    """Frontend base URL for invitation and signup links: where the request came
    from, or the configured frontend for background jobs (``request`` None)."""
    if request is not None:
        return get_base_url_from_request(request)
    return _configured_frontend_base_url() or ""


def get_platform_base_url(request: Optional[Request] = None) -> str:
    """Platform frontend base URL for links that carry a credential.

    Never derived from the request's Origin/Referer, which the caller of a
    reset or login endpoint controls. Falls back to the request's own URL only
    when nothing is configured (local dev).
    """
    configured = _configured_frontend_base_url()
    if configured:
        return configured
    config = get_sttihub_config()
    frontend_domain = (config.hosting_config.frontend_domain or "").strip().rstrip("/")
    if frontend_domain:
        scheme = "https" if config.hosting_config.ssl else "http"
        return f"{scheme}://{frontend_domain}"
    if request is None:
        return ""
    return f"{request.url.scheme}://{request.url.netloc}"


def get_member_link_base_url(request: Optional[Request]) -> str:
    """Base URL for a credential link sent without an org in the request: the
    request's origin when it is an allowed one, else the platform URL."""
    trusted = get_trusted_base_url_from_request(request) if request is not None else None
    return trusted or get_platform_base_url(request)


def get_media_base_url(request: Optional[Request] = None) -> str:
    """Public base URL that serves ``/content/...`` files (org logos, etc.).

    Email HTML can't reference local assets, so an embedded org logo needs an
    absolute, publicly reachable URL. The host that serves ``/content`` is the
    backend/media host, which is normally configured only on the FRONTEND
    (``NEXT_PUBLIC_STTIHUB_BACKEND_URL`` / ``..._MEDIA_URL``). The backend
    doesn't have that value, so resolve it in order:

    1. An explicit backend override (``STTIHUB_MEDIA_URL`` /
       ``STTIHUB_BACKEND_URL``). Set this if the media host isn't ``api.``.
    2. The convention ``{scheme}://api.{domain}`` (e.g. api.sttihub.example)
       when a real domain is configured.
    3. The request's own host as a last resort (correct where API and content share the request origin).

    ``request`` is optional so background jobs can resolve a logo URL; without
    one, step 3 is unavailable and this returns "" rather than guessing.
    """
    override = os.environ.get("STTIHUB_MEDIA_URL") or os.environ.get(
        "STTIHUB_BACKEND_URL"
    )
    if override:
        return override.rstrip("/")

    config = get_sttihub_config()
    base_domain = (config.hosting_config.domain or "").strip().rstrip("/")
    if base_domain and "localhost" not in base_domain:
        scheme = "https" if config.hosting_config.ssl else "http"
        return f"{scheme}://api.{base_domain}"

    # Dev: the API answering this request also serves /content.
    if request is None:
        return ""
    return str(request.base_url).rstrip("/")


def get_org_logo_url(org, request: Optional[Request] = None) -> Optional[str]:
    """Absolute URL of an org's uploaded logo, or None when it has none.

    Mirrors the frontend's ``getOrgLogoMediaDirectory`` path shape
    (``content/orgs/{uuid}/logos/{file}``). Returns None so callers fall back
    to the default STTI Hub mark.
    """
    logo_image = getattr(org, "logo_image", None)
    org_uuid = getattr(org, "org_uuid", None)
    if not org or not logo_image or not org_uuid:
        return None
    base = get_media_base_url(request)
    if not base:
        # No absolute media host resolvable (no request, nothing configured).
        # A relative src would render broken in every mail client, so fall
        # back to the default STTI Hub mark instead.
        return None
    return f"{base}/content/orgs/{org_uuid}/logos/{logo_image}"


def get_org_square_logo_url(org, org_config, request: Optional[Request] = None) -> Optional[str]:
    """Absolute URL of the org's SQUARE logo, or None when it has none.

    The square variant lives on the org config next to the favicon
    (``customization.general.square_logo_image``, v1 ``general.square_logo_image``)
    and is served from ``content/orgs/{uuid}/square_logos/{file}``, the same
    shape as the frontend's ``getOrgSquareLogoMediaDirectory``.
    """
    org_uuid = getattr(org, "org_uuid", None)
    config = getattr(org_config, "config", None)
    if not org or not org_uuid or not isinstance(config, dict):
        return None

    def _section(parent, key):
        value = parent.get(key) if isinstance(parent, dict) else None
        return value if isinstance(value, dict) else {}

    file_name = (
        _section(_section(config, "customization"), "general").get("square_logo_image")
        or _section(config, "general").get("square_logo_image")
    )
    if not file_name:
        return None
    base = get_media_base_url(request)
    if not base:
        return None
    return f"{base}/content/orgs/{org_uuid}/square_logos/{file_name}"


def get_org_brand_logo_url(org, org_config, request: Optional[Request] = None) -> Optional[str]:
    """The logo an org-branded email should show: square first, then wide.

    Mirrors the frontend's ``OrgSquareLogo`` fallback chain. The square mark
    sits in a 56px box at the top of the mail; the wide logo is letterboxed
    into 180×40 when no square variant was uploaded.
    """
    return get_org_square_logo_url(org, org_config, request) or get_org_logo_url(org, request)


def get_trusted_base_url_from_request(request: Request) -> Optional[str]:
    """
    Return the request's Origin/Referer base URL **only if** it is an allowed
    origin, otherwise None.

    This is the "we actually know where the request came from" part of
    ``get_base_url_from_request``. Callers that need to distinguish a trusted,
    request-derived URL from the configured fallback (e.g. platform signups that
    prefer the platform URL over ``frontend_domain``) use this directly.
    """
    # Try Origin header first
    origin = request.headers.get("origin")
    if origin:
        candidate = origin.rstrip("/")
        if _is_allowed_base_url(candidate):
            return candidate
        logger.warning("Rejected untrusted Origin header for email URL: %s", candidate)

    # Try Referer header as fallback
    referer = request.headers.get("referer")
    if referer:
        parsed = urlparse(referer)
        candidate = f"{parsed.scheme}://{parsed.netloc}"
        if _is_allowed_base_url(candidate):
            return candidate
        logger.warning("Rejected untrusted Referer header for email URL: %s", candidate)

    return None


def get_base_url_from_request(request: Request) -> str:
    """
    Extract the base URL from a FastAPI request.

    Uses the Origin or Referer header to determine the frontend URL,
    but validates against allowed origins to prevent open redirect.

    Args:
        request: FastAPI Request object

    Returns:
        Base URL string (e.g., "https://myorg.example.com")
    """
    trusted = get_trusted_base_url_from_request(request)
    if trusted:
        return trusted

    # Fall back to configured frontend_domain (preferred over raw request URL
    # which would point to the API server, not the frontend)
    config = get_sttihub_config()
    frontend_domain = config.hosting_config.frontend_domain
    if frontend_domain:
        scheme = "https" if config.hosting_config.ssl else "http"
        return f"{scheme}://{frontend_domain}"

    # Last resort: construct from request URL
    return f"{request.url.scheme}://{request.url.netloc}"
