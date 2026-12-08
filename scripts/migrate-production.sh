#!/usr/bin/env bash
# Back up and migrate the deployed database (plan step 01.02).
#
#   scripts/migrate-production.sh [env-file] [-- extra options]
#
# The env file (default: .env.deploy.local) holds STTIHUB_SQL_CONNECTION_STRING.
# Set PG_DUMP if pg_dump is not on PATH. See apps/api/src/core/migrate_production.py.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
env_file="$(realpath "${1:-$root/.env.deploy.local}")"

cd "$root/apps/api"
exec uv run python -m src.core.migrate_production "$env_file" --pg-dump "${PG_DUMP:-pg_dump}"
