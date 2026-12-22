"""Central plan-based model tiering.

Single source of truth replacing the duplicated ``get_org_ai_model()`` functions that lived
in four routers. Model names come from config (``ai_config.model_*``) and fall back to the
historical Gemini defaults, so behavior is unchanged until an operator overrides them.
"""

from __future__ import annotations

import logging
from typing import Literal

from sqlmodel.ext.asyncio.session import AsyncSession

from config.config import get_sttihub_config

logger = logging.getLogger(__name__)

Tier = Literal["fast", "standard", "pro"]
Purpose = Literal["chat", "planning"]

# Three tiers, defaulting to the current Gemini 3 family (verified live against the API,
# June 2026; these exact IDs return from models.list() and support generateContent):
#   fast     -> gemini-3.1-flash-lite (GA):      titles, follow-ups, migration
#   standard -> gemini-3.5-flash (GA):           chat, RAG, planning/blocks (every plan)
#   pro      -> gemini-3.1-pro-preview:          available via model_for_tier, unused by default
_TIER_DEFAULTS: dict[str, str] = {
    "fast": "gemini-3.1-flash-lite",
    "standard": "gemini-3.5-flash",
    "pro": "gemini-3.1-pro-preview",
}

_TIER_CONFIG_ATTR: dict[str, str] = {
    "fast": "model_fast",
    "standard": "model_standard",
    "pro": "model_pro",
}

# Every purpose uses the `standard` (Flash) tier: the Pro model costs about 3x
# the credits for little gain. Interactive widget features (MagicBlocks, boards,
# playgrounds) bypass this and use the `fast` tier directly for low latency.
_PURPOSE_TIERS: dict[str, Tier] = {
    "chat": "standard",
    "planning": "standard",
}


def model_for_tier(tier: Tier) -> str:
    """The model for a tier: the administrator's pick when OpenRouter is the provider,
    else the configured name, else the Gemini default."""
    cfg = get_sttihub_config().ai_config
    from src.services.ai.llm.model_settings import active_settings

    chosen = active_settings().primary_model
    if chosen and (getattr(cfg, "provider", None) or "").strip().lower() == "openrouter":
        return chosen
    return getattr(cfg, _TIER_CONFIG_ATTR[tier], None) or _TIER_DEFAULTS[tier]


async def resolve_model_for_org(
    org_id: int,
    db_session: AsyncSession,
    *,
    purpose: Purpose = "chat",
) -> str:
    """The model name for an org's feature purpose."""
    return model_for_tier(_PURPOSE_TIERS[purpose])
