"""Tests for recording and counting the days members were active."""

from contextlib import ExitStack
from datetime import date
from unittest.mock import patch

import pytest

from src.db.user_activity import UserActivityDay
from src.db.user_organizations import UserOrganization
from src.security.features_utils.active_users import get_visit_days_for_users

ORG = 1
OTHER_ORG = 2


def _mode(mode: str):
    """Patch the deployment mode."""
    stack = ExitStack()
    stack.enter_context(
        patch("src.core.deployment_mode.get_deployment_mode", return_value=mode)
    )
    return stack


def _saas():
    return _mode("saas")


def _oss():
    return _mode("oss")


async def _add_days(db, org_id, user_id, days: list[date]):
    for d in days:
        db.add(UserActivityDay(org_id=org_id, user_id=user_id, activity_date=d))
    await db.commit()


async def _add_member(db, org_id, user_id, creation_date="2026-01-01"):
    db.add(
        UserOrganization(
            user_id=user_id, org_id=org_id, role_id=1,
            creation_date=creation_date, update_date=creation_date,
        )
    )
    await db.commit()


class TestMemberActiveStatus:

    async def test_visit_days_for_users_targeted(self, db):
        await _add_days(db, ORG, 200, [date(2026, 7, 1), date(2026, 7, 2), date(2026, 7, 3)])
        await _add_days(db, ORG, 201, [date(2026, 7, 1)])
        result = await get_visit_days_for_users(ORG, [200, 201, 999], 2026, 7, db)
        assert result == {200: 3, 201: 1}  # 999 absent (no activity)


class TestRecordActivity:
    async def test_oss_is_noop(self):
        """Plain OSS has no consumer for the rows, so it must not write them."""
        from src.services.security import activity
        called = {"db": False}

        async def _fail_insert(*a, **k):
            called["db"] = True

        with _oss(), patch.object(activity, "_insert_activity_row", _fail_insert):
            await activity.record_user_activity(1, org_id=ORG)
        assert called["db"] is False

    async def test_no_org_ref_is_noop(self):
        from src.services.security import activity
        called = {"db": False}

        async def _fail_insert(*a, **k):
            called["db"] = True

        # No org id/slug/uuid resolvable -> nothing recorded.
        with _saas(), patch.object(activity, "_insert_activity_row", _fail_insert):
            await activity.record_user_activity(1)
        assert called["db"] is False

    async def test_never_raises_on_failure(self):
        from src.services.security import activity

        async def _boom(*a, **k):
            raise RuntimeError("db down")

        # Even if the DB insert path explodes, the caller must not see it.
        with _saas(), patch.object(activity, "_insert_activity_row", _boom):
            await activity.record_user_activity(1, org_id=ORG)  # must not raise


# ---------------------------------------------------------------------------
# Activity capture internals (src/services/security/activity.py)
# ---------------------------------------------------------------------------

from types import SimpleNamespace  # noqa: E402
import asyncio  # noqa: E402

from sqlmodel import select, func as _func  # noqa: E402


class _FactoryCM:
    """Async CM that yields the test session without closing it."""
    def __init__(self, session):
        self.session = session

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, *a):
        return False


def _patch_session_factory(db):
    # activity.py imports _async_session_factory from this module per-call.
    return patch("src.core.events.database._async_session_factory", lambda: _FactoryCM(db))


class _FakeRedis:
    def __init__(self, set_result):
        self._set_result = set_result
        self.store = {}

    def set(self, key, value, **kwargs):
        self.store[key] = value
        return self._set_result

    def get(self, key):
        return self.store.get(key)


class _BrokenRedis:
    """Redis whose get and/or set raise. The cache is an optimisation; a dead
    Redis must never break org resolution or activity capture."""

    def __init__(self, fail_get=False, fail_set=False):
        self.fail_get = fail_get
        self.fail_set = fail_set
        self.store = {}

    def get(self, key):
        if self.fail_get:
            raise RuntimeError("redis down")
        return self.store.get(key)

    def set(self, key, value, **kwargs):
        if self.fail_set:
            raise RuntimeError("redis down")
        self.store[key] = value
        return True


async def _count_rows(db, org_id):
    stmt = select(_func.count()).select_from(UserActivityDay).where(
        UserActivityDay.org_id == org_id
    )
    return int((await db.execute(stmt)).scalar_one())


class TestActivityCapture:
    def test_seconds_until_utc_midnight_in_range(self):
        from src.services.security import activity
        secs = activity._seconds_until_utc_midnight()
        assert 1 <= secs <= 86400

    async def test_records_a_row_when_redis_absent(self, db, org):
        from src.services.security import activity
        with _saas(), _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client", return_value=None
        ):
            await _add_member(db, ORG, 55)
            await activity.record_user_activity(55, org_id=ORG)
        assert await _count_rows(db, ORG) == 1

    async def test_redis_guard_skips_db_when_already_touched(self, db, org):
        from src.services.security import activity
        with _saas(), _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client",
            return_value=_FakeRedis(set_result=False),  # key already set today
        ):
            await activity.record_user_activity(56, org_id=ORG)
        assert await _count_rows(db, ORG) == 0

    async def test_non_member_is_not_recorded_and_rechecked_soon(self, db, org):
        from src.services.security import activity
        redis = _FakeRedis(set_result=True)
        with _saas(), _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client", return_value=redis
        ):
            await activity.record_user_activity(59, org_id=ORG)
        assert await _count_rows(db, ORG) == 0
        # The day guard is downgraded so a same-day join still counts.
        assert list(redis.store.values()) == ["0"]

    async def test_non_member_guard_downgrade_failure_is_swallowed(self, db, org):
        from src.services.security import activity

        class _GuardThenFail(_FakeRedis):
            def set(self, key, value, **kwargs):
                if value == "0":
                    raise RuntimeError("redis down")
                return super().set(key, value, **kwargs)

        redis = _GuardThenFail(set_result=True)
        with _saas(), _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client", return_value=redis
        ), patch.object(activity.logger, "debug") as debug:
            await activity.record_user_activity(60, org_id=ORG)
        assert await _count_rows(db, ORG) == 0
        # The day guard stays as first written; only the downgrade failed.
        assert list(redis.store.values()) == ["1"]
        assert [c.args[0] for c in debug.call_args_list] == ["activity Redis guard update failed"]

    async def test_redis_guard_allows_first_touch(self, db, org):
        from src.services.security import activity
        with _saas(), _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client",
            return_value=_FakeRedis(set_result=True),  # first touch of the day
        ):
            await _add_member(db, ORG, 57)
            await activity.record_user_activity(57, org_id=ORG)
        assert await _count_rows(db, ORG) == 1

    async def test_duplicate_same_day_is_idempotent(self, db, org):
        from src.services.security import activity
        with _saas(), _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client", return_value=None
        ):
            await _add_member(db, ORG, 58)
            await activity.record_user_activity(58, org_id=ORG)
            await activity.record_user_activity(58, org_id=ORG)  # second insert -> no-op
        assert await _count_rows(db, ORG) == 1

    async def test_resolve_org_id_passthrough(self):
        from src.services.security import activity
        assert await activity._resolve_org_id(42, None, None) == 42

    async def test_resolve_org_id_from_slug(self, db, org):
        from src.services.security import activity
        with _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client", return_value=None
        ):
            resolved = await activity._resolve_org_id(None, "test-org", None)
        assert resolved == org.id

    async def test_resolve_org_id_from_uuid(self, db, org):
        from src.services.security import activity
        with _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client", return_value=None
        ):
            resolved = await activity._resolve_org_id(None, None, "org_test")
        assert resolved == org.id

    async def test_resolve_org_id_none_when_no_ref(self):
        from src.services.security import activity
        assert await activity._resolve_org_id(None, None, None) is None

    async def test_resolve_org_id_served_from_cache(self):
        """A cached slug -> id mapping short-circuits the DB lookup entirely."""
        from src.services.security import activity
        cache = _FakeRedis(set_result=True)
        cache.store["org_id_by_ref:slug:acme"] = "77"
        with patch(
            "src.services.security.activity.get_redis_client", return_value=cache
        ):
            # No session factory patched: a DB lookup here would blow up.
            assert await activity._resolve_org_id(None, "acme", None) == 77

    async def test_resolve_org_id_falls_back_when_cache_read_fails(self, db, org):
        from src.services.security import activity
        with _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client",
            return_value=_BrokenRedis(fail_get=True),
        ):
            assert await activity._resolve_org_id(None, "test-org", None) == org.id

    async def test_resolve_org_id_caches_the_lookup(self, db, org):
        from src.services.security import activity
        cache = _FakeRedis(set_result=True)
        with _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client", return_value=cache
        ):
            assert await activity._resolve_org_id(None, None, "org_test") == org.id
        assert cache.store["org_id_by_ref:uuid:org_test"] == str(org.id)

    async def test_resolve_org_id_survives_cache_write_failure(self, db, org):
        from src.services.security import activity
        with _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client",
            return_value=_BrokenRedis(fail_set=True),
        ):
            assert await activity._resolve_org_id(None, "test-org", None) == org.id

    async def test_anonymous_user_is_noop(self, db, org):
        """No user id (anonymous request) -> nothing recorded, even in SaaS."""
        from src.services.security import activity
        with _saas(), _patch_session_factory(db), patch(
            "src.services.security.activity.get_redis_client", return_value=None
        ):
            await activity.record_user_activity(0, org_id=ORG)
        assert await _count_rows(db, ORG) == 0


# ---------------------------------------------------------------------------
# Auth hook helpers (src/security/auth.py)
# ---------------------------------------------------------------------------

class TestAuthActivityHooks:
    def test_org_ref_from_path_id(self):
        from src.security.auth import _org_ref_from_request
        req = SimpleNamespace(path_params={"org_id": "7"}, query_params={})
        assert _org_ref_from_request(req) == (7, None, None)

    def test_org_ref_from_query_id(self):
        from src.security.auth import _org_ref_from_request
        req = SimpleNamespace(path_params={}, query_params={"org_id": "9"})
        assert _org_ref_from_request(req) == (9, None, None)

    def test_org_ref_from_slug_and_uuid(self):
        from src.security.auth import _org_ref_from_request
        req = SimpleNamespace(path_params={"org_slug": "acme", "org_uuid": "u1"}, query_params={})
        assert _org_ref_from_request(req) == (None, "acme", "u1")

    def test_org_ref_invalid_id_is_none(self):
        from src.security.auth import _org_ref_from_request
        req = SimpleNamespace(path_params={"org_id": "notint"}, query_params={})
        assert _org_ref_from_request(req) == (None, None, None)

    async def test_record_activity_from_request_schedules_touch(self):
        from src.security import auth
        captured = {}

        async def _fake_record(user_id, org_id=None, org_slug=None, org_uuid=None):
            captured["args"] = (user_id, org_id, org_slug, org_uuid)

        req = SimpleNamespace(path_params={"org_id": "3"}, query_params={})
        with patch("src.services.security.activity.record_user_activity", _fake_record):
            auth._record_activity_from_request(req, 88)
            await asyncio.sleep(0.02)  # let the fire-and-forget task run
        assert captured["args"] == (88, 3, None, None)

    async def test_record_activity_no_user_is_noop(self):
        from src.security import auth
        req = SimpleNamespace(path_params={"org_id": "3"}, query_params={})
        # Must not raise and must not schedule anything.
        auth._record_activity_from_request(req, None)
        await asyncio.sleep(0.01)

    async def test_record_activity_without_org_ref_is_noop(self):
        """Non org-scoped routes carry no org reference, so there is nothing to record."""
        from src.security import auth
        scheduled = []

        async def _fake_record(user_id, org_id=None, org_slug=None, org_uuid=None):
            scheduled.append(user_id)

        req = SimpleNamespace(path_params={}, query_params={})
        with patch("src.services.security.activity.record_user_activity", _fake_record):
            auth._record_activity_from_request(req, 88)
            await asyncio.sleep(0.02)
        assert scheduled == []

    async def test_record_activity_swallows_scheduling_failure(self):
        """Auth must never fail because activity capture did."""
        from src.security import auth
        # A request object missing path_params raises inside the helper.
        req = SimpleNamespace(query_params={})
        auth._record_activity_from_request(req, 88)  # must not raise
        await asyncio.sleep(0.01)


class TestEdgeBranches:
    async def test_december_month_bounds(self, db):
        # Exercises the December branch of _month_bounds (year rollover).
        await _add_member(db, ORG, 900)
        await _add_days(db, ORG, 900, [date(2026, 12, 3), date(2026, 12, 20)])
        await _add_days(db, ORG, 901, [date(2027, 1, 2)])  # next year, excluded
        assert await get_visit_days_for_users(ORG, [900, 901], 2026, 12, db) == {900: 2}

    async def test_visit_days_empty_user_list(self, db):
        assert await get_visit_days_for_users(ORG, [], 2026, 7, db) == {}
