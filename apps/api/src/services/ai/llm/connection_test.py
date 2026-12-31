"""Try a provider and model with one tiny question, before the administrator saves anything.

The check builds the model straight from the chosen provider (or the server's
own configuration) rather than the saved settings, so a draft choice can be
tried. It is not metered and does not touch the daily free-call counters.
It never raises: every failure comes back as a short message the screen shows.

Everything exchanged is recorded: the request (provider kind, address, model,
question) and the response (the model messages with token usage, or the
provider's error with its status and body) are written to the server log and
returned to the screen. The API key never appears in either; it is scrubbed
from every text before it is logged or returned.
"""

from __future__ import annotations

import asyncio
import logging
import json
import time
from typing import Any, Optional

from pydantic_ai import Agent
from pydantic_ai.settings import ModelSettings
from pydantic_core import to_jsonable_python
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.ai_providers import AiProvider
from src.services.ai.llm.provider import AINotConfiguredError, _single_model, server_provider
from src.services.ai.llm.providers import active_provider_of

logger = logging.getLogger(__name__)

QUESTION = "Reply with the single word: OK"
TIMEOUT_SECONDS = 30
MAX_TOKENS = 32
MAX_MESSAGE_CHARS = 300


async def run_test(db: AsyncSession, provider_id: Optional[int], model: str, *, requested_by: Optional[int] = None) -> dict:
    """``{"ok": True, "model", "reply", "milliseconds", "request", "response"}`` on success,
    ``{"ok": False, "model", "error", "request", "response"}`` otherwise."""
    started = time.monotonic()
    key: Optional[str] = None
    request: dict[str, Any] = {"model": model, "prompt": QUESTION, "max_tokens": MAX_TOKENS, "timeout_seconds": TIMEOUT_SECONDS}
    try:
        if provider_id is None:
            kind, key, base_url = server_provider()
            request["provider"] = {"source": "server configuration", "kind": kind, "base_url": base_url}
        else:
            row = await db.get(AiProvider, provider_id)
            if row is None:
                return _finish(False, request, key, started, requested_by, error="That provider no longer exists.")
            chosen = active_provider_of(row)
            kind, key, base_url = chosen.kind, chosen.api_key, chosen.base_url
            request["provider"] = {"source": f"saved provider '{row.label}'", "kind": kind, "base_url": base_url}
        agent = Agent(_single_model(kind, key, base_url, model))
        result = await asyncio.wait_for(
            agent.run(QUESTION, model_settings=ModelSettings(timeout=TIMEOUT_SECONDS, max_tokens=MAX_TOKENS)),
            timeout=TIMEOUT_SECONDS + 5,
        )
    except AINotConfiguredError as error:
        return _finish(False, request, key, started, requested_by, error=str(error))
    except asyncio.TimeoutError:
        return _finish(False, request, key, started, requested_by, error="No answer within 30 seconds.")
    except Exception as error:  # provider errors vary widely; the screen shows what the provider said
        return _finish(False, request, key, started, requested_by, error=str(error) or error.__class__.__name__,
                       response=_error_details(error))
    return _finish(
        True, request, key, started, requested_by, reply=str(result.output).strip()[:80],
        response={"messages": to_jsonable_python(result.all_messages()), "usage": to_jsonable_python(result.usage())},
    )


def _error_details(error: Exception) -> dict[str, Any]:
    """What the provider said: the error type, and the HTTP status and body when it gave them."""
    details: dict[str, Any] = {"error_type": error.__class__.__name__}
    for attribute in ("status_code", "body"):
        value = getattr(error, attribute, None)
        if value is not None:
            details[attribute] = to_jsonable_python(value, fallback=str)
    return details


def _scrubbed(value: Any, key: Optional[str]) -> Any:
    """``value`` with the API key replaced everywhere it appears in text."""
    if not key:
        return value
    return json.loads(json.dumps(value, default=str).replace(key, "***"))


def _finish(
    ok: bool, request: dict, key: Optional[str], started: float, requested_by: Optional[int], *,
    reply: Optional[str] = None, error: Optional[str] = None, response: Optional[dict] = None,
) -> dict:
    outcome: dict[str, Any] = {
        "ok": ok, "model": request["model"], "milliseconds": int((time.monotonic() - started) * 1000),
        "request": request, "response": response or {},
    }
    if ok:
        outcome["reply"] = reply
    else:
        outcome["error"] = (error or "")[:MAX_MESSAGE_CHARS]
    outcome = _scrubbed(outcome, key)
    logger.info("ai connection test by user %s: %s", requested_by, json.dumps(outcome, default=str, ensure_ascii=False))
    return outcome
