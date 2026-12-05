"""Feature switches as services see them, and the count of AI credits used."""

from unittest.mock import Mock, patch

import pytest
from fastapi import HTTPException

from src.db.organization_config import OrganizationConfig
from src.security.features_utils import usage


@pytest.fixture(autouse=True)
def _no_config_cache():
    with patch("src.services.orgs.cache.get_cached_org_config", return_value=None), \
         patch("src.services.orgs.cache.set_cached_org_config"):
        yield


async def _add_config(db, org_id: int, config: dict) -> None:
    db.add(OrganizationConfig(org_id=org_id, config=config))
    await db.commit()


def test_the_redis_client_comes_from_the_shared_pool():
    client = Mock()
    with patch("src.security.features_utils.usage._get_redis_pool_client", return_value=client):
        assert usage._get_redis_client() is client


def test_a_missing_redis_is_a_500():
    with patch("src.security.features_utils.usage._get_redis_pool_client", return_value=None):
        with pytest.raises(HTTPException) as refused:
            usage._get_redis_client()

    assert refused.value.status_code == 500


async def test_an_enabled_feature_passes(db, org):
    await _add_config(db, org.id, {"config_version": "2.0"})

    assert await usage.check_feature_enabled("podcasts", org.id, db) is True


async def test_a_switched_off_feature_is_a_403(db, org):
    await _add_config(db, org.id, {"config_version": "2.0", "admin_toggles": {"podcasts": {"disabled": True}}})

    with pytest.raises(HTTPException) as refused:
        await usage.check_feature_enabled("podcasts", org.id, db)

    assert refused.value.status_code == 403


async def test_an_org_without_a_config_is_a_404(db, org):
    with pytest.raises(HTTPException) as refused:
        await usage.check_feature_enabled("podcasts", org.id, db)

    assert refused.value.status_code == 404


async def test_reserving_a_credit_counts_it_without_a_balance(db, org):
    await _add_config(db, org.id, {"config_version": "2.0"})

    with patch("src.security.features_utils.usage._get_redis_client") as redis_client:
        redis_client.return_value.incrby.return_value = 5000

        assert await usage.reserve_ai_credit(org.id, db, amount=3) == 5000

    redis_client.return_value.incrby.assert_called_once_with(f"ai_credits_used:{org.id}", 3)


async def test_no_credit_is_reserved_when_ai_is_off(db, org):
    await _add_config(db, org.id, {"config_version": "2.0", "admin_toggles": {"ai": {"disabled": True}}})

    with patch("src.security.features_utils.usage._get_redis_client") as redis_client:
        with pytest.raises(HTTPException) as refused:
            await usage.reserve_ai_credit(org.id, db)

    assert refused.value.status_code == 403
    redis_client.return_value.incrby.assert_not_called()


async def test_no_credit_is_reserved_without_a_config(db, org):
    with pytest.raises(HTTPException) as refused:
        await usage.reserve_ai_credit(org.id, db)

    assert refused.value.status_code == 404


def test_a_refund_of_nothing_touches_nothing():
    with patch("src.security.features_utils.usage._get_redis_client") as redis_client:
        assert usage.refund_ai_credit(1, 0) == 0

    redis_client.assert_not_called()


def test_a_refund_takes_the_amount_back():
    with patch("src.security.features_utils.usage._get_redis_client") as redis_client:
        redis_client.return_value.register_script.return_value = Mock(return_value=4)

        assert usage.refund_ai_credit(1, 2) == 4

    redis_client.return_value.register_script.return_value.assert_called_once_with(
        keys=["ai_credits_used:1"], args=["2"]
    )


def test_resetting_starts_the_count_again():
    with patch("src.security.features_utils.usage._get_redis_client") as redis_client:
        assert usage.reset_ai_credits_usage(1) is True

    redis_client.return_value.set.assert_called_once_with("ai_credits_used:1", 0)


async def test_the_summary_reports_use_against_no_limit(db, org):
    await _add_config(db, org.id, {"config_version": "2.0"})

    with patch("src.security.features_utils.usage._get_redis_client") as redis_client:
        redis_client.return_value.get.return_value = b"3"
        summary = await usage.get_ai_credits_summary(org.id, db)

    assert summary == {
        "base_credits": "unlimited",
        "total_credits": "unlimited",
        "used_credits": 3,
        "remaining_credits": "unlimited",
    }


async def test_the_summary_says_when_there_is_no_config(db):
    assert await usage.get_ai_credits_summary(999, db) == {"error": "Organization has no config"}


async def test_a_cached_config_is_returned_without_the_database(db, org):
    cached = {"org_id": org.id, "config": {"config_version": "2.0"}}
    with patch("src.services.orgs.cache.get_cached_org_config", return_value=cached):
        assert isinstance(await usage._get_org_config(org.id, db), OrganizationConfig)


async def test_an_unreadable_cache_entry_falls_back_to_the_database(db, org):
    await _add_config(db, org.id, {"config_version": "2.0"})

    with patch("src.services.orgs.cache.get_cached_org_config", return_value={1: "bad-key"}):
        assert await usage._get_org_config(org.id, db) is not None


async def test_a_cache_write_failure_is_ignored(db, org):
    await _add_config(db, org.id, {"config_version": "2.0"})

    with patch("src.services.orgs.cache.set_cached_org_config", side_effect=RuntimeError("redis")):
        assert await usage._get_org_config(org.id, db) is not None
