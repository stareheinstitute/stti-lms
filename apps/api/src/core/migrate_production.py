"""Bring a deployed database to this version, deliberately.

Deployed functions never migrate at startup, so this is run by a person before
a release, through ``scripts/migrate-production.sh``. It connects over the
pooler's session port, refuses any schema but the app's own, and dumps that
schema before changing it.
"""

import argparse
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

APP_SCHEMA = "sttihub"
_TRANSACTION_POOLER_PORT = 6543
_SESSION_POOLER_PORT = 5432
BACKUP_DIR = Path(__file__).resolve().parents[4] / ".backups"


def session_url(connection_string: str) -> URL:
    """The same database over the pooler's session port, which migrations need."""
    url = make_url(connection_string).set(drivername="postgresql+psycopg2")
    if url.port == _TRANSACTION_POOLER_PORT:
        url = url.set(port=_SESSION_POOLER_PORT)
    return url


def require_app_schema(current_schema: Optional[str]) -> None:
    """Raise unless unqualified table names land in the app's schema. Anywhere
    else they could be written among another system's tables."""
    if current_schema != APP_SCHEMA:
        raise SystemExit(
            f"Refusing to migrate: this connection's schema is {current_schema!r}, "
            f"not {APP_SCHEMA!r}."
        )


def backup(url: URL, pg_dump: str) -> Path:
    """Dump the app's schema. The password goes in the environment, so it never
    shows in a process list."""
    BACKUP_DIR.mkdir(exist_ok=True)
    target = BACKUP_DIR / f"{APP_SCHEMA}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.dump"
    subprocess.run(
        [pg_dump, "--format=custom", f"--schema={APP_SCHEMA}", f"--file={target}",
         f"--host={url.host}", f"--port={url.port}", f"--username={url.username}", url.database],
        env={**os.environ, "PGPASSWORD": url.password or ""},
        check=True,
    )
    return target


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("env_file", help="File holding STTIHUB_SQL_CONNECTION_STRING.")
    parser.add_argument("--pg-dump", default="pg_dump", help="Path to pg_dump.")
    args = parser.parse_args(argv)

    connection_string = dotenv_values(args.env_file).get("STTIHUB_SQL_CONNECTION_STRING")
    if not connection_string:
        raise SystemExit(f"{args.env_file} has no STTIHUB_SQL_CONNECTION_STRING")
    url = session_url(connection_string)

    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            require_app_schema(connection.execute(text("select current_schema()")).scalar())
            has_tables = connection.execute(
                text("select count(*) from information_schema.tables where table_schema = :s"),
                {"s": APP_SCHEMA},
            ).scalar()
    finally:
        engine.dispose()

    print(f"Database: {url.host}:{url.port}/{url.database}, schema {APP_SCHEMA}")
    if has_tables:
        print(f"Backup written to {backup(url, args.pg_dump)}")
    else:
        print("The schema is empty; nothing to back up.")

    from src.core.migrations import ensure_schema

    report = ensure_schema(url.render_as_string(hide_password=False))
    print(f"Schema {report.state}: {report.before or 'none'} -> {report.after}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
