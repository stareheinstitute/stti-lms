"""CORS configuration."""

import logging
import re
from urllib.parse import urlparse

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.config import get_sttihub_config

logger = logging.getLogger(__name__)

_LOCALHOST_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"


def _host_from(value: str) -> str:
    """Extract a bare hostname from a config value that may be a host or URL."""
    value = (value or "").strip().rstrip("/")
    if not value:
        return ""
    host = urlparse(value).hostname if "://" in value else value
    return (host or "").removeprefix("www.").lower()


def configured_origin_regex(config) -> str:
    """Build a CORS origin regex pinned to the configured host(s).

    Reflecting any origin back with ``allow_credentials=True`` lets a malicious
    site make authenticated cross-origin requests (S25), so only the operator's configured frontend/domain host(s)
    (with or without a ``www.`` prefix, any scheme/port) are allowed, plus localhost as a
    fallback so local/dev flows keep working.
    """
    hosts = set()
    for cfg_value in (
        config.hosting_config.frontend_domain,
        config.hosting_config.domain,
    ):
        host = _host_from(cfg_value)
        # Exclude only the loopback hosts themselves (added separately below).
        # Use an exact match, not a substring check, so a legitimate operator
        # domain that merely contains "localhost" (e.g. "my-localhost-app.com")
        # is not silently dropped, which would break CORS for their frontend.
        if host and host not in ("localhost", "127.0.0.1"):
            hosts.add(host)

    if not hosts:
        return _LOCALHOST_ORIGIN_REGEX

    host_alternation = "|".join(
        rf"(?:www\.)?{re.escape(h)}" for h in sorted(hosts)
    )
    return (
        rf"^https?://(?:{host_alternation}|localhost|127\.0\.0\.1)(:\d+)?$"
    )


_CATCH_ALL_PROBE = "https://unrelated.invalid"


def effective_allowed_regexp(config=None) -> str | None:
    """``STTIHUB_ALLOWED_REGEXP``, unless it would admit any origin.

    The shipped default is a catch-all. With credentials allowed that turns
    CORS and the CSRF origin check into no-ops for every install that never
    scoped it, so a pattern that matches an arbitrary host is treated as unset.
    """
    config = config or get_sttihub_config()
    pattern = config.hosting_config.allowed_regexp
    if not pattern:
        return None
    try:
        if re.match(pattern, _CATCH_ALL_PROBE):
            logger.warning(
                "STTIHUB_ALLOWED_REGEXP matches any origin; ignoring it"
            )
            return None
    except re.error:
        pass  # the caller compiles it and reports the error itself
    return pattern


def get_cors_origin_regex() -> str:
    """The regex for ``CORSMiddleware``'s ``allow_origin_regex``: the configured
    hosts only (see :func:`configured_origin_regex`)."""
    return configured_origin_regex(get_sttihub_config())


def configure_cors(app: FastAPI) -> None:
    """Register CORS middleware on ``app``."""
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=get_cors_origin_regex(),
        allow_methods=["*"],
        allow_credentials=True,
        allow_headers=["*"],
        # Credits an AI request charged ("Used 7 credits"), see ai_credits middleware.
        expose_headers=["X-AI-Credits-Used"],
    )
