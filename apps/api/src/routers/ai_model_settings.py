"""Admin panel endpoints: connect AI providers and keys, pick the models and set the AI limits."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.security.org_auth import is_org_admin, require_org_membership
from src.services.ai.llm import catalog, connection_test, model_settings, providers
from src.services.ai.quota import DEFAULT_DAILY_LIMIT, DEFAULT_USER_DAILY_LIMIT

router = APIRouter()


class ModelSettingsBody(BaseModel):
    primary_model: Optional[str] = Field(default=None, max_length=200)
    fallback_models: list[str] = Field(default_factory=list, max_length=20)
    daily_call_limit: Optional[int] = None
    per_user_daily_limit: Optional[int] = None
    # A saved provider's id; None runs AI on the server's own configuration.
    provider_id: Optional[int] = None


class TestBody(BaseModel):
    # The draft choice on screen; nothing is saved by testing it.
    provider_id: Optional[int] = None
    model: Optional[str] = Field(default=None, max_length=200)


class ProviderCreateBody(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    kind: str = Field(max_length=24)
    base_url: Optional[str] = Field(default=None, max_length=500)
    api_key: Optional[str] = Field(default=None, max_length=500)
    models: list[str] = Field(default_factory=list, max_length=200)


class ProviderUpdateBody(BaseModel):
    label: Optional[str] = Field(default=None, max_length=80)
    base_url: Optional[str] = Field(default=None, max_length=500)
    # Omit to keep the stored key.
    api_key: Optional[str] = Field(default=None, max_length=500)
    models: Optional[list[str]] = Field(default=None, max_length=200)


async def _require_admin(db: AsyncSession, user_id: int, org_id: int) -> None:
    await require_org_membership(user_id, org_id, db)
    if not await is_org_admin(user_id, org_id, db):
        raise HTTPException(status_code=403, detail="Only administrators can choose AI models")


async def _shown(db: AsyncSession, choices: model_settings.ModelChoices, models: list[catalog.FreeModel]) -> dict:
    return {
        "primary_model": choices.primary_model,
        "fallback_models": list(choices.fallback_models),
        "daily_call_limit": choices.daily_call_limit,
        "per_user_daily_limit": choices.per_user_daily_limit,
        "default_daily_call_limit": DEFAULT_DAILY_LIMIT,
        "default_per_user_daily_limit": DEFAULT_USER_DAILY_LIMIT,
        "provider_id": choices.provider_id,
        "providers": [providers.shown(p) for p in await providers.list_providers(db)],
        "provider_kinds": providers.kinds_shown(),
        "models": catalog.as_dicts(models),
    }


def _server_uses_openrouter() -> bool:
    from config.config import get_sttihub_config

    return (getattr(get_sttihub_config().ai_config, "provider", None) or "").strip().lower() == "openrouter"


@router.get("", summary="Saved AI providers, models and limits")
async def api_read(
    org_id: int, refresh: bool = False,
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    await _require_admin(db, user.id, org_id)
    choices = await model_settings.load_settings(db)
    # OpenRouter's free list only helps when the server itself runs on OpenRouter's free models.
    models = await catalog.free_models(force_refresh=refresh) if choices.provider is None and _server_uses_openrouter() else []
    return await _shown(db, choices, models)


@router.put("", summary="Save the AI provider, model choices and limits")
async def api_save(
    org_id: int, body: ModelSettingsBody,
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    await _require_admin(db, user.id, org_id)
    models: list[catalog.FreeModel] = []
    listed: Optional[set[str]] = None
    if body.provider_id is None and _server_uses_openrouter():
        models = await catalog.free_models()
        if not models:
            raise HTTPException(status_code=503, detail="OpenRouter's model list could not be read; try again shortly")
        listed = {m.id for m in models}
    saved = await model_settings.save_settings(
        db, primary_model=body.primary_model, fallback_models=body.fallback_models,
        daily_call_limit=body.daily_call_limit, per_user_daily_limit=body.per_user_daily_limit,
        listed_models=listed, provider_id=body.provider_id,
    )
    return await _shown(db, saved, models)


@router.post("/providers", summary="Connect an AI provider")
async def api_provider_create(
    org_id: int, body: ProviderCreateBody,
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    await _require_admin(db, user.id, org_id)
    row = await providers.create_provider(
        db, label=body.label, kind=body.kind, base_url=body.base_url, api_key=body.api_key, models=body.models
    )
    return providers.shown(row)


@router.patch("/providers/{provider_id}", summary="Change a provider's name, address, key or models")
async def api_provider_update(
    org_id: int, provider_id: int, body: ProviderUpdateBody,
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    await _require_admin(db, user.id, org_id)
    row = await providers.update_provider(
        db, await providers.get_provider(db, provider_id),
        label=body.label, base_url=body.base_url, api_key=body.api_key, models=body.models,
    )
    model_settings.invalidate_snapshot()
    return providers.shown(row)


@router.delete("/providers/{provider_id}", summary="Remove a provider and its key")
async def api_provider_delete(
    org_id: int, provider_id: int,
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    await _require_admin(db, user.id, org_id)
    await providers.delete_provider(db, await providers.get_provider(db, provider_id))
    model_settings.invalidate_snapshot()
    return {"deleted": True}


@router.post("/providers/{provider_id}/models", summary="Ask the provider which models its key can use")
async def api_provider_models(
    org_id: int, provider_id: int,
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    await _require_admin(db, user.id, org_id)
    return {"models": await providers.fetch_models(await providers.get_provider(db, provider_id))}


@router.post("/test", summary="Ask one tiny question on a provider and model, without saving anything")
async def api_test(
    org_id: int, body: TestBody,
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    await _require_admin(db, user.id, org_id)
    model = (body.model or "").strip()
    if not model and body.provider_id is None:
        from src.services.ai.llm.tiers import model_for_tier

        model = model_for_tier("standard")
    if not model:
        raise HTTPException(status_code=422, detail="Choose a model to test")
    return await connection_test.run_test(db, body.provider_id, model, requested_by=user.id)
