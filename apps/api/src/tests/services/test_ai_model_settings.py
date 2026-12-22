"""Free-model catalogue, saved model choices, and the daily free-call budget."""

from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from pydantic_ai.exceptions import ModelRateLimitError

from src.services.ai.llm import model_settings
from src.services.ai.llm.catalog import free_models_from
from src.services.ai.llm.fallback import model_chain
from src.services.ai.quota import MemoryCounterStore, charge_free_call


@pytest.fixture(autouse=True)
def _reset_snapshot():
    model_settings._snapshot = model_settings.ModelChoices()
    yield
    model_settings._snapshot = model_settings.ModelChoices()


def _entry(model_id, *, prompt="0", completion="0", inputs=("text",), outputs=("text",), params=("tools",), context=128000):
    return {
        "id": model_id, "name": model_id, "context_length": context,
        "pricing": {"prompt": prompt, "completion": completion},
        "architecture": {"input_modalities": list(inputs), "output_modalities": list(outputs)},
        "supported_parameters": list(params), "description": "",
    }


def test_catalogue_keeps_only_free_models_that_answer_in_text():
    payload = {"data": [
        _entry("vendor/free-chat:free"),
        _entry("vendor/paid-chat", prompt="0.000001", completion="0.000002"),
        _entry("google/music-maker", outputs=("text", "audio")),
    ]}

    ids = [m.id for m in free_models_from(payload)]

    assert ids == ["vendor/free-chat:free"]


def test_catalogue_puts_models_that_suit_grading_first():
    payload = {"data": [
        _entry("vendor/tiny:free", params=(), context=8000),
        _entry("vendor/capable:free", params=("tools", "structured_outputs"), context=262144),
    ]}

    models = free_models_from(payload)

    assert [m.id for m in models] == ["vendor/capable:free", "vendor/tiny:free"]
    assert models[0].suits_grading is True
    assert models[1].suits_grading is False


def test_fallback_chain_lists_saved_fallbacks_after_the_primary():
    model_settings._snapshot = model_settings.ModelChoices(fallback_models=("b/two:free", "c/three:free"))

    assert model_chain("a/one:free", "") == ["a/one:free"]
    assert model_chain("a/one:free") == ["a/one:free", "b/two:free", "c/three:free"]


async def test_saving_refuses_a_model_openrouter_does_not_list_for_free(db):
    with pytest.raises(HTTPException) as refused:
        await model_settings.save_settings(
            db, primary_model="vendor/paid-chat", fallback_models=[],
            daily_call_limit=None, per_user_daily_limit=None, listed_models={"vendor/free-chat:free"},
        )

    assert refused.value.status_code == 422


async def test_saving_stores_choices_and_refreshes_the_snapshot(db):
    saved = await model_settings.save_settings(
        db, primary_model="vendor/free-chat:free",
        fallback_models=["vendor/other:free", "vendor/free-chat:free", "vendor/other:free"],
        daily_call_limit=40, per_user_daily_limit=10,
        listed_models={"vendor/free-chat:free", "vendor/other:free"},
    )

    assert saved.primary_model == "vendor/free-chat:free"
    assert saved.fallback_models == ("vendor/other:free",)
    assert (await model_settings.load_settings(db)) == saved
    assert model_settings.active_settings() == saved


async def test_saving_refuses_a_limit_of_zero(db):
    with pytest.raises(HTTPException) as refused:
        await model_settings.save_settings(
            db, primary_model=None, fallback_models=[], daily_call_limit=0,
            per_user_daily_limit=None, listed_models=set(),
        )

    assert refused.value.status_code == 422


async def test_free_calls_stop_when_the_shared_daily_budget_is_spent():
    model_settings._snapshot = model_settings.ModelChoices(daily_call_limit=2, per_user_daily_limit=50)
    store = MemoryCounterStore()
    clock = lambda: datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)

    await charge_free_call("vendor/free-chat:free", 1, store, clock)
    await charge_free_call("vendor/free-chat:free", 2, store, clock)
    with pytest.raises(ModelRateLimitError):
        await charge_free_call("vendor/free-chat:free", 3, store, clock)


async def test_one_person_cannot_spend_the_whole_free_budget():
    model_settings._snapshot = model_settings.ModelChoices(daily_call_limit=100, per_user_daily_limit=2)
    store = MemoryCounterStore()
    clock = lambda: datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)

    await charge_free_call("vendor/free-chat:free", 7, store, clock)
    await charge_free_call("vendor/free-chat:free", 7, store, clock)
    with pytest.raises(ModelRateLimitError):
        await charge_free_call("vendor/free-chat:free", 7, store, clock)
    await charge_free_call("vendor/free-chat:free", 8, store, clock)


async def test_paid_models_are_not_counted():
    model_settings._snapshot = model_settings.ModelChoices(daily_call_limit=1, per_user_daily_limit=1)
    store = MemoryCounterStore()

    for _ in range(3):
        await charge_free_call("anthropic/claude-sonnet-4-5", 1, store)

    assert await store.peek("ai-calls:2026-12-22") == 0


async def test_a_database_without_the_settings_table_keeps_the_defaults_and_stays_usable(db):
    from sqlalchemy import text

    await db.execute(text("DROP TABLE ai_model_settings"))
    model_settings._loaded_at = None

    await model_settings.refresh_if_stale(db)

    assert model_settings.active_settings() == model_settings.ModelChoices()
    assert (await db.execute(text("SELECT 1"))).scalar() == 1


async def test_a_saved_choice_is_picked_up_by_the_next_refresh(db):
    await model_settings.save_settings(
        db, primary_model="vendor/free-chat:free", fallback_models=[], daily_call_limit=None,
        per_user_daily_limit=None, listed_models={"vendor/free-chat:free"},
    )
    model_settings._snapshot, model_settings._loaded_at = model_settings.ModelChoices(), None

    await model_settings.refresh_if_stale(db)

    assert model_settings.active_settings().primary_model == "vendor/free-chat:free"


def _provider_config(monkeypatch, provider):
    from types import SimpleNamespace

    from src.services.ai.llm import tiers

    config = SimpleNamespace(ai_config=SimpleNamespace(provider=provider, model_standard=None, model_fast=None, model_pro=None))
    monkeypatch.setattr(tiers, "get_sttihub_config", lambda: config)


def test_the_chosen_free_model_answers_every_tier_when_openrouter_is_the_provider(monkeypatch):
    from src.services.ai.llm.tiers import model_for_tier

    _provider_config(monkeypatch, "openrouter")
    model_settings._snapshot = model_settings.ModelChoices(primary_model="vendor/free-chat:free")

    assert [model_for_tier(t) for t in ("fast", "standard", "pro")] == ["vendor/free-chat:free"] * 3


def test_the_chosen_model_is_ignored_for_other_providers(monkeypatch):
    from src.services.ai.llm.tiers import model_for_tier

    _provider_config(monkeypatch, "google")
    model_settings._snapshot = model_settings.ModelChoices(primary_model="vendor/free-chat:free")

    assert model_for_tier("standard") == "gemini-3.5-flash"
