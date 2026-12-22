"""Admin panel endpoints: pick the free OpenRouter models and set the AI limits."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.security.org_auth import is_org_admin, require_org_membership
from src.services.ai.llm import catalog, model_settings
from src.services.ai.quota import DEFAULT_DAILY_LIMIT, DEFAULT_USER_DAILY_LIMIT

router = APIRouter()


class ModelSettingsBody(BaseModel):
    primary_model: Optional[str] = Field(default=None, max_length=200)
    fallback_models: list[str] = Field(default_factory=list, max_length=20)
    daily_call_limit: Optional[int] = None
    per_user_daily_limit: Optional[int] = None


async def _require_admin(db: AsyncSession, user_id: int, org_id: int) -> None:
    await require_org_membership(user_id, org_id, db)
    if not await is_org_admin(user_id, org_id, db):
        raise HTTPException(status_code=403, detail="Only administrators can choose AI models")


def _shown(choices: model_settings.ModelChoices, models: list[catalog.FreeModel]) -> dict:
    return {
        "primary_model": choices.primary_model,
        "fallback_models": list(choices.fallback_models),
        "daily_call_limit": choices.daily_call_limit,
        "per_user_daily_limit": choices.per_user_daily_limit,
        "default_daily_call_limit": DEFAULT_DAILY_LIMIT,
        "default_per_user_daily_limit": DEFAULT_USER_DAILY_LIMIT,
        "models": catalog.as_dicts(models),
    }


@router.get("", summary="Free OpenRouter models and the saved AI choices")
async def api_read(
    org_id: int, refresh: bool = False,
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    await _require_admin(db, user.id, org_id)
    models = await catalog.free_models(force_refresh=refresh)
    return _shown(await model_settings.load_settings(db), models)


@router.put("", summary="Save the AI model choices and limits")
async def api_save(
    org_id: int, body: ModelSettingsBody,
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    await _require_admin(db, user.id, org_id)
    models = await catalog.free_models()
    if not models:
        raise HTTPException(status_code=503, detail="OpenRouter's model list could not be read; try again shortly")
    saved = await model_settings.save_settings(
        db, primary_model=body.primary_model, fallback_models=body.fallback_models,
        daily_call_limit=body.daily_call_limit, per_user_daily_limit=body.per_user_daily_limit,
        listed_models={m.id for m in models},
    )
    return _shown(saved, models)
