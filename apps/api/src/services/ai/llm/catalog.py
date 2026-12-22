"""The free text models OpenRouter currently lists, for the admin panel's picker.

OpenRouter publishes its catalogue without a key. A model is *free* when both
its prompt and completion prices are zero, and *usable* here when it answers in
text. Models are marked ``suits_grading`` when they accept tool calls and have
room for a long submission, which is what the grader needs. The list changes
often (models appear and are retired), so it is fetched live and kept in
memory for an hour; if OpenRouter cannot be reached the last list is reused.
"""

from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)

CATALOG_URL = "https://openrouter.ai/api/v1/models"
CACHE_SECONDS = 3600
REQUEST_TIMEOUT_SECONDS = 15
# Below this the grader cannot fit a rubric plus a typical submission.
MIN_GRADING_CONTEXT_TOKENS = 32_000
# Aliases that OpenRouter routes to whichever free model is available.
ROUTER_ALIAS = "openrouter/free"


@dataclass(frozen=True)
class FreeModel:
    id: str
    name: str
    context_length: int
    accepts_images: bool
    supports_tools: bool
    supports_structured_output: bool
    suits_grading: bool
    description: str


_cache: Optional[tuple[float, list[FreeModel]]] = None


def _is_free(entry: dict[str, Any]) -> bool:
    pricing = entry.get("pricing") or {}
    return all(str(pricing.get(key, "")).strip() in ("0", "0.0", "0.00") for key in ("prompt", "completion"))


def _answers_in_text(entry: dict[str, Any]) -> bool:
    architecture = entry.get("architecture") or {}
    return architecture.get("output_modalities") == ["text"] and "text" in (architecture.get("input_modalities") or [])


def free_model_from(entry: dict[str, Any]) -> FreeModel:
    parameters = entry.get("supported_parameters") or []
    context = int(entry.get("context_length") or 0)
    supports_tools = "tools" in parameters
    return FreeModel(
        id=entry["id"],
        name=entry.get("name") or entry["id"],
        context_length=context,
        accepts_images="image" in ((entry.get("architecture") or {}).get("input_modalities") or []),
        supports_tools=supports_tools,
        supports_structured_output="structured_outputs" in parameters,
        suits_grading=supports_tools and context >= MIN_GRADING_CONTEXT_TOKENS,
        description=(entry.get("description") or "")[:400],
    )


def free_models_from(payload: dict[str, Any]) -> list[FreeModel]:
    """Free, text-answering models of an OpenRouter catalogue, best for grading first."""
    models = [free_model_from(e) for e in payload.get("data", []) if _is_free(e) and _answers_in_text(e)]
    return sorted(models, key=lambda m: (not m.suits_grading, m.id != ROUTER_ALIAS, -m.context_length, m.id))


async def free_models(*, force_refresh: bool = False) -> list[FreeModel]:
    """The current free models; the previous list when OpenRouter is unreachable."""
    global _cache
    now = time.monotonic()
    if _cache is not None and not force_refresh and now - _cache[0] < CACHE_SECONDS:
        return _cache[1]
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(CATALOG_URL)
            response.raise_for_status()
        _cache = (now, free_models_from(response.json()))
    except (httpx.HTTPError, ValueError):
        logger.warning("openrouter catalogue unavailable; using the last list", exc_info=True)
        if _cache is None:
            return []
    return _cache[1]


def as_dicts(models: list[FreeModel]) -> list[dict[str, Any]]:
    return [asdict(m) for m in models]
