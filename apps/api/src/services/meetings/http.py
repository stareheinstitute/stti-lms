"""One way to call a provider's API: back off on rate limits and server errors."""

import asyncio
from typing import Awaitable, Callable, Optional

import httpx

from src.services.meetings.provider import ProviderUnavailable

#: Seconds to wait before each retry. Three calls in all.
BACKOFF_SECONDS = (1.0, 2.0)
_RETRYABLE = {429, 500, 502, 503, 504}


async def send_with_backoff(
    client: httpx.AsyncClient, method: str, url: str, *, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    **kwargs,
) -> httpx.Response:
    """The response, after retrying 429 and 5xx up to twice with growing waits.
    Raises ``ProviderUnavailable`` if the provider is still failing. Any other
    status, including 4xx, is returned for the caller to judge."""
    last: Optional[httpx.Response] = None
    for wait in (*BACKOFF_SECONDS, None):
        try:
            last = await client.request(method, url, **kwargs)
        except httpx.TransportError as exc:
            if wait is None:
                raise ProviderUnavailable(f"Could not reach {httpx.URL(url).host}") from exc
        else:
            if last.status_code not in _RETRYABLE:
                return last
            if wait is None:
                raise ProviderUnavailable(f"{httpx.URL(url).host} answered {last.status_code}")
            retry_after = last.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                wait = max(wait, min(float(retry_after), 30.0))
        await sleep(wait)
    raise ProviderUnavailable("unreachable")  # pragma: no cover
