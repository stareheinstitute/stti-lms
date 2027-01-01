"""Provider-agnostic model factory built on Pydantic AI.

`build_model()` reads the global AI config (provider + api_key + base_url) and returns a
configured Pydantic AI ``Model``. Switching providers is a config change only; no business
logic touches a vendor SDK. Embeddings are handled provider-agnostically in ``embeddings.py``.
"""

from __future__ import annotations

import logging
from typing import Optional

from pydantic_ai.models import Model

from config.config import get_sttihub_config

logger = logging.getLogger(__name__)

# When no provider is configured we default to Google so existing Gemini-only
# deployments keep working with no config change.
DEFAULT_PROVIDER = "google"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"

_GOOGLE_ALIASES = {"google", "google-gla", "gemini"}
# Providers that speak the OpenAI Chat Completions API (incl. local/compatible servers).
# `openrouter` has its own branch (it auto-configures its base URL), so it's not listed here.
_OPENAI_ALIASES = {"openai", "openai-compatible", "openai_compatible", "azure", "together"}


class AINotConfiguredError(Exception):
    """Raised when the configured AI provider is missing its API key."""


def build_model(model_name: str, *, feature: str | None = None) -> Model:
    """Build a Pydantic AI ``Model`` for ``model_name``, metered for AI credits.

    Every request the model makes records its provider usage on the active AI
    charge (see ``src.services.ai.metering``). When a model builder is installed
    (``routing.set_model_builder``), the feature (``feature`` or the active
    charge's) may run on another model instead; see ``routing.py``.
    """
    from src.services.ai.llm.routing import build_routed_model
    from src.services.ai.metering import MeteredModel

    routed = build_routed_model(model_name, feature)
    if routed is not None:
        return MeteredModel(routed.model, price_name=routed.price_name)

    raw = _build_raw_model(model_name)
    provider_id = _effective_provider()[0]
    # Local models cost nothing per token.
    price_name = f"ollama:{model_name}" if provider_id == "ollama" else model_name
    return MeteredModel(raw, price_name=price_name)


def build_native_model(model_name: str) -> Model:
    """The configured provider's model for ``model_name``, unmetered. For model
    builders that keep the configured provider as a backup."""
    return _build_raw_model(model_name)


def _google_profile(model_name: str) -> dict:
    """Gemini's model profile with schema-validated tool calling off.

    pydantic-ai sends Gemini tool calls in ``VALIDATED`` mode by default, which
    makes the API enforce every tool schema before answering. With a large tool
    menu (Atlas sends dozens of tools) that adds 20-60 s to every request;
    ``AUTO`` answers the same request in about 2 s, and tool arguments are
    still validated by pydantic-ai on our side.
    """
    from pydantic_ai.profiles.google import google_model_profile

    return {**(google_model_profile(model_name) or {}), "google_supports_strict_tool_definition": False}


def server_provider() -> tuple[str, Optional[str], Optional[str]]:
    """(provider id, API key, base URL) from the server's configuration (``STTIHUB_AI_*``),
    defaulting to Google. Ignores any provider saved in the admin panel."""
    cfg = get_sttihub_config().ai_config
    provider_id = (getattr(cfg, "provider", None) or "").strip().lower() or DEFAULT_PROVIDER
    api_key = getattr(cfg, "api_key", None)
    if provider_id in _GOOGLE_ALIASES and not api_key:
        # The google provider falls back to the legacy gemini_api_key so upgrades are seamless.
        api_key = getattr(cfg, "gemini_api_key", None)
    return provider_id, api_key, getattr(cfg, "base_url", None) or None  # treat "" as unset


def _effective_provider() -> tuple[str, Optional[str], Optional[str]]:
    """(provider id, API key, base URL) AI runs on right now.

    The provider an administrator picked in the panel wins; without one, the
    server's configuration applies.
    """
    from src.services.ai.llm.model_settings import active_settings

    saved = active_settings().provider
    if saved is not None:
        return saved.kind, saved.api_key, saved.base_url
    return server_provider()


def _build_raw_model(model_name: str) -> Model:
    """The model for ``model_name`` on the active provider, with the saved fallback models behind it.

    Fallbacks apply on OpenRouter and on any provider saved in the panel.
    """
    provider_id, api_key, base_url = _effective_provider()
    if provider_id == "openrouter" or _saved_provider_active():
        from pydantic_ai.models.fallback import FallbackModel

        from src.services.ai.llm.fallback import model_chain

        models = [_single_model(provider_id, api_key, base_url, name) for name in model_chain(model_name)]
        return models[0] if len(models) == 1 else FallbackModel(*models)
    return _single_model(provider_id, api_key, base_url, model_name)


def _saved_provider_active() -> bool:
    from src.services.ai.llm.model_settings import active_settings

    return active_settings().provider is not None


def _single_model(provider_id: str, api_key: Optional[str], base_url: Optional[str], model_name: str) -> Model:
    """Build one Pydantic AI ``Model``. Provider SDKs are imported lazily so an
    unused or uninstalled provider never breaks import."""
    # Ollama (and other local OpenAI-compatible servers) need no real key.
    if provider_id == "ollama":
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.ollama import OllamaProvider

        return OpenAIChatModel(
            model_name,
            provider=OllamaProvider(base_url=base_url or DEFAULT_OLLAMA_BASE_URL),
        )

    # AWS Bedrock: credentials come from the standard AWS chain (env vars, IAM role, or
    # `~/.aws` profile) + AWS_REGION, so no STTIHUB_AI_API_KEY is required. If one is set
    # it is passed through as a Bedrock API key. Model names are Bedrock model IDs, e.g.
    # "anthropic.claude-sonnet-4-5-20250929-v1:0" or "us.anthropic.claude-...".
    if provider_id == "bedrock":
        from pydantic_ai.models.bedrock import BedrockConverseModel
        from pydantic_ai.providers.bedrock import BedrockProvider

        provider_kwargs = {}
        if api_key:
            provider_kwargs["api_key"] = api_key
        return BedrockConverseModel(model_name, provider=BedrockProvider(**provider_kwargs))

    if not api_key:
        raise AINotConfiguredError(
            "AI provider API key not configured (add one in AI settings or set STTIHUB_AI_API_KEY)"
        )

    if provider_id in _GOOGLE_ALIASES:
        from pydantic_ai.models.google import GoogleModel
        from pydantic_ai.providers.google import GoogleProvider

        return GoogleModel(model_name, provider=GoogleProvider(api_key=api_key), profile=_google_profile(model_name))

    # OpenRouter: an OpenAI-compatible gateway to many models. Its provider auto-configures
    # the base URL, so users only set provider + api_key + a model slug (e.g.
    # "anthropic/claude-sonnet-4-5", "openai/gpt-4o-mini"). app_title gives dashboard attribution.
    if provider_id == "openrouter":
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openrouter import OpenRouterProvider

        return OpenAIChatModel(
            model_name,
            provider=OpenRouterProvider(api_key=api_key, app_title=getattr(get_sttihub_config(), "site_name", None) or "STTI Hub"),
        )

    if provider_id in _OPENAI_ALIASES:
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai import OpenAIProvider

        if provider_id in ("openai-compatible", "openai_compatible") and not base_url:
            raise AINotConfiguredError("This provider needs an address (base URL)")
        return OpenAIChatModel(
            model_name, provider=OpenAIProvider(api_key=api_key, base_url=base_url)
        )

    if provider_id == "anthropic":
        from pydantic_ai.models.anthropic import AnthropicModel
        from pydantic_ai.providers.anthropic import AnthropicProvider

        return AnthropicModel(model_name, provider=AnthropicProvider(api_key=api_key))

    # DeepSeek (Chinese): OpenAI-compatible; provider auto-configures api.deepseek.com.
    if provider_id == "deepseek":
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.deepseek import DeepSeekProvider

        return OpenAIChatModel(model_name, provider=DeepSeekProvider(api_key=api_key))

    # Moonshot AI / Kimi (Chinese): OpenAI-compatible; auto-configures api.moonshot.ai.
    if provider_id in ("moonshot", "moonshotai", "kimi"):
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.moonshotai import MoonshotAIProvider

        return OpenAIChatModel(model_name, provider=MoonshotAIProvider(api_key=api_key))

    if provider_id == "mistral":
        from pydantic_ai.models.mistral import MistralModel
        from pydantic_ai.providers.mistral import MistralProvider

        return MistralModel(model_name, provider=MistralProvider(api_key=api_key))

    raise AINotConfiguredError(f"Unsupported AI provider '{provider_id}'")
