"""The AI model choices an administrator saves, and the snapshot the rest of the backend reads.

Every text call asks ``model_for_tier`` for a model name from synchronous
code, which cannot query the database. So the saved row is copied into a small
in-process snapshot (``active_settings``) by ``refresh_if_stale``, which every
metered AI call runs first (it has a session), and by ``save_settings``. The
snapshot is at most ``REFRESH_SECONDS`` old on any server instance.

The saved choices apply when the server's provider is OpenRouter or when an
administrator has picked one of the providers saved in the panel (which carry
their own key); otherwise the configured model names stay in force.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Optional

from fastapi import HTTPException
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.ai_model_settings import SETTINGS_ROW_ID, AiModelSettings
from src.db.ai_providers import AiProvider
from src.services.ai.llm.providers import ActiveProvider, active_provider_of

logger = logging.getLogger(__name__)

REFRESH_SECONDS = 30
MAX_FALLBACKS = 5
MIN_LIMIT, MAX_LIMIT = 1, 100_000


@dataclass(frozen=True)
class ModelChoices:
    primary_model: Optional[str] = None
    fallback_models: tuple[str, ...] = field(default_factory=tuple)
    daily_call_limit: Optional[int] = None
    per_user_daily_limit: Optional[int] = None
    # The saved provider AI runs on; None means the server's configured provider.
    provider: Optional[ActiveProvider] = None
    provider_id: Optional[int] = None


_snapshot = ModelChoices()
_loaded_at: Optional[float] = None


def active_settings() -> ModelChoices:
    return _snapshot


def _choices_of(row: Optional[AiModelSettings], provider_row: Optional[AiProvider] = None) -> ModelChoices:
    if row is None:
        return ModelChoices()
    return ModelChoices(
        provider=active_provider_of(provider_row), provider_id=provider_row.id if provider_row else None,
        primary_model=row.primary_model or None,
        fallback_models=tuple(row.fallback_models or ()),
        daily_call_limit=row.daily_call_limit,
        per_user_daily_limit=row.per_user_daily_limit,
    )


async def load_settings(db: AsyncSession) -> ModelChoices:
    row = await db.get(AiModelSettings, SETTINGS_ROW_ID)
    provider_row = await db.get(AiProvider, row.provider_id) if row and row.provider_id else None
    return _choices_of(row, provider_row)


def invalidate_snapshot() -> None:
    """Force the next AI call to re-read the saved choices (a provider's key or address changed)."""
    global _loaded_at
    _loaded_at = None


async def refresh_if_stale(db: AsyncSession) -> None:
    """Re-read the saved choices when the snapshot is older than REFRESH_SECONDS."""
    global _snapshot, _loaded_at
    now = time.monotonic()
    if _loaded_at is not None and now - _loaded_at < REFRESH_SECONDS:
        return
    try:
        # A savepoint, so a missing table cannot abort the caller's transaction.
        async with db.begin_nested():
            _snapshot, _loaded_at = await load_settings(db), now
    except Exception:
        # The table may not exist yet on a database that has not been migrated;
        # AI keeps running on the configured defaults.
        logger.warning("ai model settings unreadable; using defaults", exc_info=True)
        _loaded_at = now


def _checked_limit(value: Optional[int], label: str) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, bool) or not MIN_LIMIT <= value <= MAX_LIMIT:
        raise HTTPException(status_code=422, detail=f"{label} must be between {MIN_LIMIT} and {MAX_LIMIT}")
    return value


def _checked_models(
    primary: Optional[str], fallbacks: list[str], listed: Optional[set[str]]
) -> tuple[Optional[str], list[str]]:
    """Tidy the names; when ``listed`` is given (the free OpenRouter list) every name must be in it."""
    primary = (primary or "").strip() or None
    chain = [name.strip() for name in fallbacks if name and name.strip()]
    unique = [name for index, name in enumerate(chain) if name != primary and name not in chain[:index]]
    if len(unique) > MAX_FALLBACKS:
        raise HTTPException(status_code=422, detail=f"Choose at most {MAX_FALLBACKS} fallback models")
    unknown = [name for name in ([primary] if primary else []) + unique if listed is not None and name not in listed]
    if unknown:
        raise HTTPException(status_code=422, detail=f"Not a free OpenRouter model right now: {', '.join(unknown)}")
    return primary, unique


async def save_settings(
    db: AsyncSession,
    *,
    primary_model: Optional[str],
    fallback_models: list[str],
    daily_call_limit: Optional[int],
    per_user_daily_limit: Optional[int],
    listed_models: Optional[set[str]] = None,
    provider_id: Optional[int] = None,
) -> ModelChoices:
    """Validate, store, and refresh this instance.

    ``listed_models`` is the live free OpenRouter list, given only when the
    server's own OpenRouter provider is in use; with a saved provider any model
    name is accepted because the provider, not this app, knows its models.
    """
    global _snapshot, _loaded_at
    provider_row = await db.get(AiProvider, provider_id) if provider_id else None
    if provider_id and provider_row is None:
        raise HTTPException(status_code=422, detail="That AI provider does not exist")
    primary, fallbacks = _checked_models(primary_model, fallback_models, listed_models)
    row = await db.get(AiModelSettings, SETTINGS_ROW_ID) or AiModelSettings(id=SETTINGS_ROW_ID)
    row.primary_model, row.fallback_models = primary, fallbacks
    row.provider_id = provider_id
    row.daily_call_limit = _checked_limit(daily_call_limit, "The daily limit")
    row.per_user_daily_limit = _checked_limit(per_user_daily_limit, "The per-person daily limit")
    db.add(row)
    await db.commit()
    _snapshot, _loaded_at = _choices_of(row, provider_row), time.monotonic()
    return _snapshot
