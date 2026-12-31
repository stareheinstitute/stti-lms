"""Try a provider and model with one tiny question, before the administrator saves anything.

The check builds the model straight from the chosen provider (or the server's
own configuration) rather than the saved settings, so a draft choice can be
tried. It is not metered and does not touch the daily free-call counters.
It never raises: every failure comes back as a short message the screen shows.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Optional

from pydantic_ai import Agent
from pydantic_ai.settings import ModelSettings
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.ai_providers import AiProvider
from src.services.ai.llm.provider import AINotConfiguredError, _single_model, server_provider
from src.services.ai.llm.providers import active_provider_of

logger = logging.getLogger(__name__)

QUESTION = "Reply with the single word: OK"
TIMEOUT_SECONDS = 30
MAX_MESSAGE_CHARS = 300


async def run_test(db: AsyncSession, provider_id: Optional[int], model: str) -> dict:
    """``{"ok", "model", "milliseconds", "reply"}`` on success, ``{"ok": False, "model", "error"}`` otherwise."""
    started = time.monotonic()
    try:
        if provider_id is None:
            kind, key, base_url = server_provider()
        else:
            row = await db.get(AiProvider, provider_id)
            if row is None:
                return _failed(model, "That provider no longer exists.")
            chosen = active_provider_of(row)
            kind, key, base_url = chosen.kind, chosen.api_key, chosen.base_url
        agent = Agent(_single_model(kind, key, base_url, model))
        result = await asyncio.wait_for(
            agent.run(QUESTION, model_settings=ModelSettings(timeout=TIMEOUT_SECONDS, max_tokens=32)),
            timeout=TIMEOUT_SECONDS + 5,
        )
    except AINotConfiguredError as error:
        return _failed(model, str(error))
    except asyncio.TimeoutError:
        return _failed(model, "No answer within 30 seconds.")
    except Exception as error:  # provider errors vary widely; the screen shows what the provider said
        logger.info("ai connection test failed for %s", model, exc_info=True)
        return _failed(model, str(error) or error.__class__.__name__)
    return {
        "ok": True, "model": model, "reply": str(result.output).strip()[:80],
        "milliseconds": int((time.monotonic() - started) * 1000),
    }


def _failed(model: str, message: str) -> dict:
    return {"ok": False, "model": model, "error": message[:MAX_MESSAGE_CHARS]}
