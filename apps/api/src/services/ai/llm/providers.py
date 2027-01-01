"""The AI providers an administrator connects, with their keys kept encrypted.

A provider is a *kind* (how to talk to it), an optional address and an API key.
Any service that speaks the OpenAI chat API (Inferway, Groq, Together, xAI, a
company gateway, ...) is added as kind ``openai_compatible`` with its address.
This module owns saving, validating and describing providers, and listing the
models a provider offers; ``model_settings`` decides which one is active and
``provider.build_model`` turns the active one into a model. Keys never leave
this module in plain text except into ``ActiveProvider``, which stays in memory.
"""

from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.ai_providers import AiProvider
from src.services.webhooks.crypto import decrypt_secret, encrypt_secret

MAX_MODELS_PER_PROVIDER = 2000
MAX_PROVIDERS = 20
REQUEST_TIMEOUT_SECONDS = 15
_SLUG = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class Kind:
    id: str
    label: str
    needs_base_url: bool = False
    needs_key: bool = True
    # Where this kind lists its models; None when it cannot.
    default_base_url: Optional[str] = None


KINDS: dict[str, Kind] = {k.id: k for k in (
    Kind("google", "Google Gemini"),
    Kind("openai", "OpenAI"),
    Kind("anthropic", "Anthropic Claude"),
    Kind("openrouter", "OpenRouter", default_base_url="https://openrouter.ai/api/v1"),
    Kind("mistral", "Mistral"),
    Kind("deepseek", "DeepSeek"),
    Kind("moonshot", "Moonshot (Kimi)"),
    Kind("openai_compatible", "Other (OpenAI-compatible)", needs_base_url=True),
    Kind("ollama", "Ollama (local)", needs_base_url=True, needs_key=False),
)}


@dataclass(frozen=True)
class ActiveProvider:
    """What ``provider.build_model`` needs. Held in memory only; the key is hidden from repr."""

    kind: str
    base_url: Optional[str] = None
    api_key: Optional[str] = field(default=None, repr=False)


def kinds_shown() -> list[dict[str, Any]]:
    return [
        {"id": k.id, "label": k.label, "needs_base_url": k.needs_base_url, "needs_key": k.needs_key}
        for k in KINDS.values()
    ]


def active_provider_of(row: Optional[AiProvider]) -> Optional[ActiveProvider]:
    if row is None:
        return None
    key = decrypt_secret(row.encrypted_api_key) if row.encrypted_api_key else None
    return ActiveProvider(kind=row.kind, base_url=row.base_url, api_key=key)


def shown(row: AiProvider) -> dict[str, Any]:
    """The provider as the admin panel sees it: never the key itself."""
    hint = None
    if row.encrypted_api_key:
        hint = decrypt_secret(row.encrypted_api_key)[-4:]
    return {
        "id": row.id, "slug": row.slug, "label": row.label, "kind": row.kind,
        "base_url": row.base_url, "models": list(row.models or []),
        "has_key": bool(row.encrypted_api_key), "key_hint": hint,
    }


async def list_providers(db: AsyncSession) -> list[AiProvider]:
    return list((await db.execute(select(AiProvider).order_by(AiProvider.label))).scalars().all())


async def get_provider(db: AsyncSession, provider_id: int) -> AiProvider:
    row = await db.get(AiProvider, provider_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That AI provider does not exist")
    return row


def _slug_of(label: str) -> str:
    return _SLUG.sub("-", label.lower()).strip("-")[:40]


def _checked_models(names: list[str]) -> list[str]:
    cleaned: list[str] = []
    for name in names:
        name = (name or "").strip()
        if name and name not in cleaned:
            cleaned.append(name[:200])
    if len(cleaned) > MAX_MODELS_PER_PROVIDER:
        raise HTTPException(status_code=422, detail=f"At most {MAX_MODELS_PER_PROVIDER} models per provider")
    return cleaned


def _is_private_address(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False  # unresolvable: the provider call fails on its own
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if address.is_private or address.is_loopback or address.is_link_local or address.is_reserved:
            return True
    return False


async def _checked_base_url(kind: Kind, base_url: Optional[str]) -> Optional[str]:
    """A well-formed address; web addresses must not point inside the server's own network
    (Ollama, which is local by design, is exempt)."""
    base_url = (base_url or "").strip().rstrip("/") or None
    if base_url is None:
        if kind.needs_base_url:
            raise HTTPException(status_code=422, detail=f"{kind.label} needs an address, such as https://api.example.com/v1")
        return None
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=422, detail="The address must start with https:// (or http:// for Ollama)")
    if kind.id != "ollama":
        if parsed.scheme != "https":
            raise HTTPException(status_code=422, detail="The address must use https://")
        if await asyncio.to_thread(_is_private_address, parsed.hostname):
            raise HTTPException(status_code=422, detail="The address points inside a private network")
    return base_url


async def create_provider(
    db: AsyncSession, *, label: str, kind: str, base_url: Optional[str], api_key: Optional[str], models: list[str]
) -> AiProvider:
    if kind not in KINDS:
        raise HTTPException(status_code=422, detail=f"Unknown provider kind '{kind}'")
    label = label.strip()
    slug = _slug_of(label)
    if not slug:
        raise HTTPException(status_code=422, detail="Give the provider a name")
    if len(await list_providers(db)) >= MAX_PROVIDERS:
        raise HTTPException(status_code=422, detail=f"At most {MAX_PROVIDERS} providers")
    if (await db.execute(select(AiProvider).where(AiProvider.slug == slug))).scalars().first():
        raise HTTPException(status_code=409, detail="A provider with that name already exists")
    spec = KINDS[kind]
    key = (api_key or "").strip()
    if spec.needs_key and not key:
        raise HTTPException(status_code=422, detail=f"{spec.label} needs an API key")
    row = AiProvider(
        slug=slug, label=label[:80], kind=kind, base_url=await _checked_base_url(spec, base_url),
        encrypted_api_key=encrypt_secret(key) if key else None, models=_checked_models(models),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def update_provider(
    db: AsyncSession, row: AiProvider, *, label: Optional[str], base_url: Optional[str],
    api_key: Optional[str], models: Optional[list[str]],
) -> AiProvider:
    """``api_key`` None keeps the stored key; a new value replaces it. ``base_url`` "" clears it."""
    spec = KINDS[row.kind]
    if label is not None and label.strip():
        row.label = label.strip()[:80]
    if base_url is not None:
        row.base_url = await _checked_base_url(spec, base_url)
    if api_key is not None and api_key.strip():
        row.encrypted_api_key = encrypt_secret(api_key.strip())
    if models is not None:
        row.models = _checked_models(models)
    row.updated_at = datetime.now(timezone.utc)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def delete_provider(db: AsyncSession, row: AiProvider) -> None:
    """Deleting the active provider returns AI to the server's configured provider
    (the settings row's foreign key clears itself)."""
    await db.delete(row)
    await db.commit()


def _models_request(row: AiProvider, key: Optional[str]) -> tuple[str, dict[str, str], dict[str, str]]:
    """(url, headers, params) that list a provider's models."""
    if row.kind == "google":
        return "https://generativelanguage.googleapis.com/v1beta/models", {}, {"key": key or "", "pageSize": "1000"}
    if row.kind == "anthropic":
        return "https://api.anthropic.com/v1/models", {"x-api-key": key or "", "anthropic-version": "2023-06-01"}, {"limit": "1000"}
    bases = {
        "openai": "https://api.openai.com/v1", "mistral": "https://api.mistral.ai/v1",
        "deepseek": "https://api.deepseek.com", "moonshot": "https://api.moonshot.ai/v1",
        "openrouter": "https://openrouter.ai/api/v1",
    }
    base = row.base_url or bases.get(row.kind) or ""
    if row.kind == "ollama":
        base = base.removesuffix("/v1") + "/v1"
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    return f"{base}/models", headers, {}


def model_names_from(kind: str, payload: Any) -> list[str]:
    """Model names from a provider's list reply; Gemini prefixes names with ``models/``."""
    entries = payload.get("models" if kind == "google" else "data", []) if isinstance(payload, dict) else []
    names = []
    for entry in entries:
        name = entry.get("name" if kind == "google" else "id") if isinstance(entry, dict) else None
        if name:
            names.append(name.removeprefix("models/"))
    return sorted(set(names))


async def fetch_models(row: AiProvider) -> list[str]:
    """Ask the provider which models its key can use. Doubles as a check that the key works."""
    key = decrypt_secret(row.encrypted_api_key) if row.encrypted_api_key else None
    url, headers, params = _models_request(row, key)
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers=headers, params=params)
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="The provider could not be reached")
    if response.status_code in (401, 403):
        raise HTTPException(status_code=422, detail="The provider rejected the API key")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"The provider answered with status {response.status_code}")
    try:
        return model_names_from(row.kind, response.json())
    except ValueError:
        raise HTTPException(status_code=502, detail="The provider's model list was not understood")
