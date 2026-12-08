"""The app's database role and schema (plan step 01.02).

The static test always runs. The live tests need ``STTIHUB_SQL_CONNECTION_STRING``
for the hosted project, from the environment or the untracked
``.env.deploy.local``; without it they are skipped.
"""

import os
import pathlib
import re

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[5]
ROLE_SCRIPT = REPO_ROOT / "scripts" / "db" / "create-app-role.sql"


def _hosted_connection_string() -> str | None:
    deploy_env = REPO_ROOT / ".env.deploy.local"
    if deploy_env.exists():
        for line in deploy_env.read_text(encoding="utf-8").splitlines():
            if line.startswith("STTIHUB_SQL_CONNECTION_STRING=") and "pooler.supabase" in line:
                return line.split("=", 1)[1].strip()
    from_environment = os.environ.get("STTIHUB_SQL_CONNECTION_STRING", "")
    return from_environment if "pooler.supabase" in from_environment else None


needs_hosted_database = pytest.mark.skipif(
    _hosted_connection_string() is None, reason="no hosted database connection string"
)


def test_role_script_holds_no_password_and_leaves_the_old_copy_alone():
    statements = "\n".join(
        line for line in ROLE_SCRIPT.read_text(encoding="utf-8").lower().splitlines()
        if not line.lstrip().startswith("--")
    )

    assert re.findall(r"password\s+'([^']*)'", statements) == ["__app_password_verifier__"]
    assert not re.search(r"\b(public|auth)\.", statements)
    assert not re.search(r"\b(on|in)\s+schema\s+(public|auth)\b", statements)
    assert "drop " not in statements


@needs_hosted_database
def test_app_role_lands_in_its_own_schema_through_the_transaction_pooler():
    import psycopg

    with psycopg.connect(_hosted_connection_string(), prepare_threshold=None) as connection:
        schema, user = connection.execute("select current_schema(), current_user").fetchone()

    assert (schema, user) == ("sttihub", "sttihub_app")


@needs_hosted_database
@pytest.mark.parametrize("old_table", ["public.profiles", "public.submissions", "auth.users"])
def test_app_role_cannot_read_old_copy(old_table):
    import psycopg

    with psycopg.connect(_hosted_connection_string(), prepare_threshold=None) as connection:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(f"select 1 from {old_table} limit 1")


@needs_hosted_database
def test_visitor_roles_have_no_access_to_the_app_schema():
    import psycopg

    with psycopg.connect(_hosted_connection_string(), prepare_threshold=None) as connection:
        allowed = connection.execute(
            "select has_schema_privilege('anon', 'sttihub', 'usage'),"
            " has_schema_privilege('authenticated', 'sttihub', 'usage')"
        ).fetchone()

    assert allowed == (False, False)


@needs_hosted_database
async def test_queries_work_through_transaction_pooler():
    import asyncio

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from src.core.db_driver import async_connect_args, async_database_url

    engine = create_async_engine(
        async_database_url(_hosted_connection_string(), "asyncpg"),
        connect_args=async_connect_args("asyncpg"),
        pool_size=2,
    )

    async def ask(number):
        # The same statement again and again, on whichever backend the pooler gives.
        async with engine.connect() as connection:
            return (await connection.execute(text("select cast(:n as int)"), {"n": number})).scalar()

    try:
        answers = await asyncio.gather(*(ask(n) for n in range(12)))
    finally:
        await engine.dispose()

    assert answers == list(range(12))

