"""A five-minute cache for dashboard figures, shared by every instance through Redis.

The key holds the org, a per-org version, the scope (an org, or one class) and
the role asking, so a figure computed for one audience is never served to
another. Every grade or attendance write calls ``invalidate_dashboards``, which
raises the org's version: the old entries are simply never read again and
expire. Without Redis there is no cache and every request computes.

DEBT(prudent-deliberate): no stampede lock. A dashboard is a handful of indexed
queries, so several instances recomputing after an invalidation is cheaper than
the lock's failure modes. Remedy: add a short ``SET NX`` lock around ``compute``
if the slowest dashboard query ever exceeds one second (phase 07 overview).
"""

import asyncio
import json
import logging
from typing import Awaitable, Callable

logger = logging.getLogger(__name__)

TTL_SECONDS = 300


def _redis():
    from src.core.redis import get_redis_client

    return get_redis_client()


def _version_key(org_id: int) -> str:
    return f"dash:version:{org_id}"


def cache_key(org_id: int, version: int, scope: str, role: str) -> str:
    """The Redis key for one audience's view of one scope."""
    return f"dash:{org_id}:v{version}:{role}:{scope}"


def invalidate_dashboards(org_id: int) -> None:
    """Forget every cached dashboard of the org. Never raises."""
    try:
        client = _redis()
        if client is not None:
            client.incr(_version_key(org_id))
    except Exception:
        logger.warning("Could not clear the dashboard cache of org %s", org_id, exc_info=True)


def _read(org_id: int, scope: str, role: str):
    client = _redis()
    if client is None:
        return None, None
    version = int(client.get(_version_key(org_id)) or 0)
    key = cache_key(org_id, version, scope, role)
    hit = client.get(key)
    return key, (json.loads(hit) if hit else None)


def _store(key: str, figures: dict) -> None:
    _redis().setex(key, TTL_SECONDS, json.dumps(figures, default=str))


async def cached(org_id: int, scope: str, role: str, compute: Callable[[], Awaitable[dict]]) -> dict:
    """The figures for this audience, from the cache when fresh, else from ``compute``."""
    key = None
    try:
        key, hit = await asyncio.to_thread(_read, org_id, scope, role)
        if hit is not None:
            return hit
    except Exception:
        logger.warning("Dashboard cache read failed; computing", exc_info=True)
    figures = await compute()
    if key is not None:
        try:
            await asyncio.to_thread(_store, key, figures)
        except Exception:
            logger.warning("Dashboard cache write failed", exc_info=True)
    return figures
