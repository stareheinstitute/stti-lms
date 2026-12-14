"""Redaction, the daily budget and the model fallback list (05.01)."""

from datetime import datetime, timezone

from src.services.ai.llm.fallback import model_chain, usable_models
from src.services.ai.quota import DailyQuota, DatabaseCounterStore, MemoryCounterStore
from src.services.ai.redaction import redact


def test_redaction_removes_keys():
    text = (
        "OPENAI_API_KEY=sk-abcdefghijklmnopqrstuvwxyz123456\n"
        "token = 'ghp_abcdefghijklmnopqrstuvwxyz1234567890'\n"
        "aws AKIAABCDEFGHIJKLMNOP\n"
        "-----BEGIN RSA PRIVATE KEY-----\nMIIabc\n-----END RSA PRIVATE KEY-----\n"
        "contact ada@example.com or +254 712 345 678, Student No: 2024/1234"
    )

    cleaned = redact(text)

    for leaked in ("sk-abcdef", "ghp_abcdef", "AKIAABCDEF", "MIIabc", "ada@example.com", "712 345", "2024/1234"):
        assert leaked not in cleaned
    assert "[REDACTED KEY]" in cleaned and "[EMAIL]" in cleaned and "[PHONE]" in cleaned and "[ID]" in cleaned


def test_redaction_matches_whole_words():
    text = "Grace wrote a graceful function. Will it work? The willing student. Grace Hopper."

    cleaned = redact(text, known_names=["Grace Hopper", "Will"])

    assert cleaned == "[NAME] wrote a graceful function. [NAME] it work? The willing student. [NAME] [NAME]."


def test_very_short_names_are_left_alone():
    assert redact("Al and Bo met", known_names=["Al", "Bo"]) == "Al and Bo met"


def test_ordinary_code_is_not_damaged():
    code = "def total(items):\n    return sum(i.price for i in items)  # 3 + 4 = 7\n"

    assert redact(code, known_names=["Ada Lovelace"]) == code


async def test_quota_exhaustion_defers():
    now = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)
    quota = DailyQuota(MemoryCounterStore(), limit=2, clock=lambda: now)

    first, second, third = await quota.reserve(), await quota.reserve(), await quota.reserve()

    assert (first, second, third) == (True, True, False)
    assert quota.next_reset() == datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc)


async def test_a_new_day_has_a_fresh_budget():
    store = MemoryCounterStore()
    today = DailyQuota(store, limit=1, clock=lambda: datetime(2026, 12, 14, 23, 0, tzinfo=timezone.utc))
    tomorrow = DailyQuota(store, limit=1, clock=lambda: datetime(2026, 12, 15, 0, 5, tzinfo=timezone.utc))

    assert await today.reserve() is True
    assert await today.reserve() is False
    assert await tomorrow.reserve() is True


def test_unknown_model_is_skipped():
    chain = model_chain("vendor/primary:free", " vendor/second:free, vendor/gone:free ,vendor/second:free,")

    kept, dropped = usable_models(chain, available={"vendor/primary:free", "vendor/second:free"})

    assert chain == ["vendor/primary:free", "vendor/second:free", "vendor/gone:free"]
    assert kept == ["vendor/primary:free", "vendor/second:free"]
    assert dropped == ["vendor/gone:free"]


async def test_the_shared_counter_survives_across_sessions(db):
    clock = lambda: datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)

    first = DailyQuota(DatabaseCounterStore(db), limit=2, clock=clock)
    second_worker = DailyQuota(DatabaseCounterStore(db), limit=2, clock=clock)

    assert [await first.reserve(), await second_worker.reserve(), await first.reserve()] == [True, True, False]
