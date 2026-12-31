"""The admin panel's model picker: administrators only, checked against OpenRouter's free list."""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from src.core.events.database import get_db_session
from src.db.users import PublicUser
from src.routers import ai_model_settings
from src.security.auth import get_authenticated_user
from src.services.ai.llm import catalog, model_settings


def _public(user) -> PublicUser:
    return PublicUser(
        id=user.id, username=user.username, first_name="A", last_name="B", email=user.email, user_uuid=user.user_uuid
    )


@pytest.fixture(autouse=True)
def _free_list_and_clean_snapshot(monkeypatch):
    async def listed(*, force_refresh=False):
        return [catalog.free_model_from({
            "id": "vendor/free-chat:free", "name": "Free Chat", "context_length": 262144,
            "pricing": {"prompt": "0", "completion": "0"},
            "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
            "supported_parameters": ["tools"],
        })]

    monkeypatch.setattr(catalog, "free_models", listed)
    monkeypatch.setattr(ai_model_settings, "_server_uses_openrouter", lambda: True)
    model_settings._snapshot = model_settings.ModelChoices()
    yield
    model_settings._snapshot = model_settings.ModelChoices()


def _client(db, user):
    app = FastAPI()
    app.include_router(ai_model_settings.router, prefix="/ai_model_settings")
    app.dependency_overrides[get_db_session] = lambda: db
    app.dependency_overrides[get_authenticated_user] = lambda: _public(user)
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def test_a_learner_cannot_read_or_change_the_model_choices(db, org, regular_user):
    async with _client(db, regular_user) as client:
        read = await client.get(f"/ai_model_settings?org_id={org.id}")
        save = await client.put(f"/ai_model_settings?org_id={org.id}", json={"primary_model": "vendor/free-chat:free"})

    assert read.status_code == 403
    assert save.status_code == 403


async def test_an_administrator_sees_the_free_models_and_saves_a_choice(db, org, admin_user):
    async with _client(db, admin_user) as client:
        saved = await client.put(
            f"/ai_model_settings?org_id={org.id}",
            json={"primary_model": "vendor/free-chat:free", "fallback_models": [], "daily_call_limit": 40},
        )
        read = await client.get(f"/ai_model_settings?org_id={org.id}")

    assert saved.status_code == 200
    assert read.json()["primary_model"] == "vendor/free-chat:free"
    assert read.json()["daily_call_limit"] == 40
    assert [m["id"] for m in read.json()["models"]] == ["vendor/free-chat:free"]


async def test_a_model_that_is_not_free_is_refused(db, org, admin_user):
    async with _client(db, admin_user) as client:
        saved = await client.put(f"/ai_model_settings?org_id={org.id}", json={"primary_model": "vendor/paid-chat"})

    assert saved.status_code == 422
