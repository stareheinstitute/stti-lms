"""Quick work started beside a request.

A long-running server lets such a task finish whenever it finishes. A function
may be frozen as soon as it has answered, so in serverless mode the response
is not completed until the tasks started for it are done. Only for work that
takes about a second; anything slower belongs in ``services.jobs.queue``.
"""

import asyncio
import logging
from contextvars import ContextVar
from typing import Optional

logger = logging.getLogger(__name__)

_request_tasks: ContextVar[Optional[list[asyncio.Task]]] = ContextVar("request_tasks", default=None)


def finish_with_request(task: asyncio.Task) -> None:
    """Hold the current response open until ``task`` is done. Does nothing
    outside serverless mode. The caller still keeps its own reference."""
    tasks = _request_tasks.get()
    if tasks is not None:
        tasks.append(task)


class FinishBackgroundWork:
    """ASGI middleware that makes ``finish_with_request`` hold the response.
    Installed only in serverless mode."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        tasks: list[asyncio.Task] = []
        token = _request_tasks.set(tasks)

        async def send_when_done(message):
            if message["type"] == "http.response.body" and not message.get("more_body"):
                await _drain(tasks)
            await send(message)

        try:
            await self.app(scope, receive, send_when_done)
        finally:
            await _drain(tasks)
            _request_tasks.reset(token)


async def _drain(tasks: list[asyncio.Task]) -> None:
    # A task may start another one, which lands in the same list.
    while tasks:
        batch, tasks[:] = list(tasks), []
        for result in await asyncio.gather(*batch, return_exceptions=True):
            if isinstance(result, Exception):
                logger.warning("Work started by a request failed: %s", result)
