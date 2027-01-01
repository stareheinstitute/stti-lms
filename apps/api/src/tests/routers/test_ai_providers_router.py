"""Connecting AI providers in the admin panel: keys stay secret, any OpenAI-compatible service works."""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from src.core.events.database import get_db_session
from src.db.users import PublicUser
from src.routers import ai_model_settings
from src.security.auth import get_authenticated_user
from src.services.ai.llm import model_settings, providers
from src.services.ai.llm.provider import _effective_provider


def _public(user) -> PublicUser:
    return PublicUser(
        id=user.id, username=user.username, first_name="A", last_name="B", email=user.email, user_uuid=user.user_uuid
    )


@pytest.fixture(autouse=True)
def _clean_snapshot(monkeypatch):
    monkeypatch.setattr(ai_model_settings, "_server_uses_openrouter", lambda: False)
    monkeypatch.setattr(providers, "_is_private_address", lambda host: host in ("localhost", "10.0.0.5"))
    model_settings._snapshot = model_settings.ModelChoices()
    yield
    model_settings._snapshot = model_settings.ModelChoices()


def _client(db, user):
    app = FastAPI()
    app.include_router(ai_model_settings.router, prefix="/ai_model_settings")
    app.dependency_overrides[get_db_session] = lambda: db
    app.dependency_overrides[get_authenticated_user] = lambda: _public(user)
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def test_a_learner_cannot_connect_a_provider(db, org, regular_user):
    async with _client(db, regular_user) as client:
        reply = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "OpenAI", "kind": "openai", "api_key": "sk-test-1234"},
        )

    assert reply.status_code == 403


async def test_a_saved_key_is_never_returned_only_its_last_four_characters(db, org, admin_user):
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "OpenAI", "kind": "openai", "api_key": "sk-secret-abcd", "models": ["gpt-4o-mini"]},
        )
        read = await client.get(f"/ai_model_settings?org_id={org.id}")

    assert created.status_code == 200
    assert "sk-secret-abcd" not in read.text
    assert read.json()["providers"][0]["has_key"] is True
    assert read.json()["providers"][0]["key_hint"] == "abcd"


async def test_any_openai_compatible_service_can_be_added_with_its_address(db, org, admin_user):
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={
                "label": "Inferway", "kind": "openai_compatible", "base_url": "https://api.inferway.example/v1/",
                "api_key": "iw-key-0001", "models": ["inferway-large"],
            },
        )

    assert created.status_code == 200
    assert created.json()["slug"] == "inferway"
    assert created.json()["base_url"] == "https://api.inferway.example/v1"


async def test_an_openai_compatible_service_without_an_address_is_refused(db, org, admin_user):
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "Inferway", "kind": "openai_compatible", "api_key": "iw-key-0001"},
        )

    assert created.status_code == 422


async def test_an_address_inside_a_private_network_is_refused(db, org, admin_user):
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "Sneaky", "kind": "openai_compatible", "base_url": "https://10.0.0.5/v1", "api_key": "k-123456"},
        )

    assert created.status_code == 422


async def test_choosing_a_saved_provider_makes_ai_run_on_its_key_and_model(db, org, admin_user):
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "Gemini", "kind": "google", "api_key": "g-key-9876", "models": ["gemini-3.5-flash"]},
        )
        saved = await client.put(
            f"/ai_model_settings?org_id={org.id}",
            json={"provider_id": created.json()["id"], "primary_model": "gemini-3.5-flash"},
        )

    kind, key, _ = _effective_provider()
    assert saved.status_code == 200
    assert (kind, key) == ("google", "g-key-9876")


async def test_deleting_the_chosen_provider_returns_ai_to_the_server_configuration(db, org, admin_user):
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "OpenAI", "kind": "openai", "api_key": "sk-secret-abcd"},
        )
        await client.put(f"/ai_model_settings?org_id={org.id}", json={"provider_id": created.json()["id"]})
        await client.delete(f"/ai_model_settings/providers/{created.json()['id']}?org_id={org.id}")
        model_settings._snapshot = await model_settings.load_settings(db)

    assert model_settings.active_settings().provider is None


async def test_a_new_key_replaces_the_old_and_an_omitted_key_is_kept(db, org, admin_user):
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "OpenAI", "kind": "openai", "api_key": "sk-first-1111"},
        )
        pid = created.json()["id"]
        renamed = await client.patch(f"/ai_model_settings/providers/{pid}?org_id={org.id}", json={"label": "OpenAI prod"})
        rekeyed = await client.patch(f"/ai_model_settings/providers/{pid}?org_id={org.id}", json={"api_key": "sk-second-2222"})

    assert renamed.json()["key_hint"] == "1111"
    assert rekeyed.json()["key_hint"] == "2222"


def test_gemini_model_names_lose_their_models_prefix():
    payload = {"models": [{"name": "models/gemini-3.5-flash"}, {"name": "models/gemini-3.1-pro-preview"}]}

    assert providers.model_names_from("google", payload) == ["gemini-3.1-pro-preview", "gemini-3.5-flash"]


def test_openai_style_model_lists_are_read_from_data():
    payload = {"data": [{"id": "gpt-4o-mini"}, {"id": "gpt-4o"}, {"id": "gpt-4o"}]}

    assert providers.model_names_from("openai", payload) == ["gpt-4o", "gpt-4o-mini"]


async def test_testing_a_model_reports_success_and_does_not_save_anything(db, org, admin_user, monkeypatch):
    from pydantic_ai.models.test import TestModel

    from src.services.ai.llm import connection_test

    seen = {}

    def fake_model(kind, key, base_url, name):
        seen.update(kind=kind, key=key, name=name)
        return TestModel(custom_output_text="OK")

    monkeypatch.setattr(connection_test, "_single_model", fake_model)
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "OpenAI", "kind": "openai", "api_key": "sk-secret-abcd"},
        )
        tested = await client.post(
            f"/ai_model_settings/test?org_id={org.id}",
            json={"provider_id": created.json()["id"], "model": "gpt-4o-mini"},
        )
        saved = await client.get(f"/ai_model_settings?org_id={org.id}")

    assert tested.json()["ok"] is True
    assert tested.json()["reply"] == "OK"
    assert seen == {"kind": "openai", "key": "sk-secret-abcd", "name": "gpt-4o-mini"}
    assert saved.json()["primary_model"] is None


async def test_a_failing_provider_comes_back_as_a_message_not_an_error(db, org, admin_user, monkeypatch):
    from src.services.ai.llm import connection_test

    def refuse(kind, key, base_url, name):
        raise RuntimeError("401 invalid API key")

    monkeypatch.setattr(connection_test, "_single_model", refuse)
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "OpenAI", "kind": "openai", "api_key": "sk-secret-abcd"},
        )
        tested = await client.post(
            f"/ai_model_settings/test?org_id={org.id}",
            json={"provider_id": created.json()["id"], "model": "gpt-4o-mini"},
        )

    assert tested.status_code == 200
    assert tested.json()["ok"] is False
    assert tested.json()["error"] == "401 invalid API key"
    assert tested.json()["response"]["error_type"] == "RuntimeError"


async def test_a_learner_cannot_run_the_test(db, org, regular_user):
    async with _client(db, regular_user) as client:
        tested = await client.post(f"/ai_model_settings/test?org_id={org.id}", json={"model": "x"})

    assert tested.status_code == 403


async def test_the_test_logs_and_returns_the_request_and_response_but_never_the_key(db, org, admin_user, monkeypatch, caplog):
    import logging

    from pydantic_ai.models.test import TestModel

    from src.services.ai.llm import connection_test

    monkeypatch.setattr(connection_test, "_single_model", lambda kind, key, base_url, name: TestModel(custom_output_text="OK sk-secret-abcd"))
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "OpenAI", "kind": "openai", "api_key": "sk-secret-abcd"},
        )
        with caplog.at_level(logging.INFO, logger=connection_test.logger.name):
            tested = await client.post(
                f"/ai_model_settings/test?org_id={org.id}",
                json={"provider_id": created.json()["id"], "model": "gpt-4o-mini"},
            )

    body = tested.json()
    assert body["request"]["prompt"] == "Reply with the single word: OK"
    assert body["request"]["provider"]["kind"] == "openai"
    assert body["response"]["messages"], "the model messages are returned"
    assert "sk-secret-abcd" not in tested.text
    assert "sk-secret-abcd" not in caplog.text
    assert "gpt-4o-mini" in caplog.text


async def test_a_provider_with_hundreds_of_models_such_as_openrouter_can_store_its_whole_list(db, org, admin_user):
    models = [f"vendor/model-{n}" for n in range(450)]
    async with _client(db, admin_user) as client:
        created = await client.post(
            f"/ai_model_settings/providers?org_id={org.id}",
            json={"label": "OpenRouter", "kind": "openrouter", "api_key": "or-key-1234"},
        )
        updated = await client.patch(
            f"/ai_model_settings/providers/{created.json()['id']}?org_id={org.id}", json={"models": models}
        )

    assert updated.status_code == 200
    assert len(updated.json()["models"]) == 450
