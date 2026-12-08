"""Database behaviour that differs for a deployed function (plan step 01.02)."""

from datetime import datetime, timezone

import pytest

from src.core import migrate_production
from src.core.events import database
from src.services.jobs import schedules


@pytest.mark.parametrize("schema", ["public", "auth", None])
def test_migration_refuses_wrong_schema(schema):
    with pytest.raises(SystemExit, match="Refusing to migrate"):
        migrate_production.require_app_schema(schema)


def test_migration_uses_the_session_port():
    url = migrate_production.session_url("postgresql://u:p@x.pooler.supabase.com:6543/postgres")

    assert (url.port, url.drivername) == (5432, "postgresql+psycopg2")


async def test_cold_start_failure_is_reported(monkeypatch, caplog):
    attempts = []

    async def unreachable():
        attempts.append(1)
        raise OSError("connection refused")

    async def no_wait(seconds):
        return None

    class Engine:
        async def dispose(self):
            return None

    monkeypatch.setenv("STTIHUB_SERVERLESS", "true")
    monkeypatch.setattr(database, "_check_connection", unreachable)
    monkeypatch.setattr(database, "engine", Engine())
    monkeypatch.setattr(database.asyncio, "sleep", no_wait)

    with pytest.raises(OSError):
        await database.connect_to_db(object())

    assert len(attempts) == 2
    assert "STTI Hub cannot start" in caplog.text


async def test_missing_vector_extension_is_quiet(db, monkeypatch):
    # The test database, like a PostgreSQL without pgvector, has no vector table
    # unless the model could be created there.
    async def no_table(session):
        return False

    async def must_not_run(*args):
        raise AssertionError("search indexing ran without its table")

    monkeypatch.setattr(schedules, "_has_vector_table", no_table)
    monkeypatch.setattr("src.services.ai.rag.queue.drain_due", must_not_run)
    monkeypatch.setattr("src.services.ai.rag.scheduler.run_once", must_not_run)
    now = datetime(2026, 12, 8, tzinfo=timezone.utc)

    assert await schedules._search_index_queue(db, now) is None
    assert await schedules._search_index_backfill(db, now) is None
