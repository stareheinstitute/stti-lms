#!/usr/bin/env bash
# Copy the deployment settings to the linked Vercel project (plan step 01.05).
# Run it yourself: it sends the secrets in the env file to Vercel. No value is
# printed. Run `vercel link` in the repository root first.
#
#   scripts/set-vercel-env.sh <host> [org-slug] [env-file]
#
# <host> is the production address without https://, e.g. sttihub.vercel.app.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
host="${1:?usage: set-vercel-env.sh <host> [org-slug] [env-file]}"
org_slug="${2:-default}"
env_file="${3:-$root/.env.deploy.local}"
cd "$root"

# Secrets the app needs that no service hands out: made once, kept in the file.
for name in STTIHUB_AUTH_JWT_SECRET_KEY STTIHUB_CRON_SECRET; do
  if ! grep -q "^$name=..*" "$env_file"; then
    printf '\n%s=%s\n' "$name" "$(openssl rand -hex 32)" >>"$env_file"
  fi
done

put() {
  printf '%s' "$2" | vercel env add "$1" production --force >/dev/null
  echo "set $1"
}

while IFS='=' read -r name value || [ -n "$name" ]; do
  value="${value%$'\r'}"
  value="${value%\"}"
  value="${value#\"}"
  case "$name" in
    STTIHUB_INITIAL_*) ;; # first-install values stay on this machine
    STTIHUB_*|AWS_*) [ -n "$value" ] && put "$name" "$value" ;;
  esac
done <"$env_file"

put STTIHUB_SERVERLESS true
put STTIHUB_CONTENT_DELIVERY_TYPE s3api
put STTIHUB_DOMAIN "$host"
put STTIHUB_FRONTEND_DOMAIN "$host"
put STTIHUB_SSL true
put STTIHUB_ALLOWED_ORIGINS "https://$host"
put NEXT_PUBLIC_STTIHUB_SERVERLESS true
put NEXT_PUBLIC_STTIHUB_BACKEND_URL "https://$host/"
put NEXT_PUBLIC_STTIHUB_DOMAIN "$host"
put NEXT_PUBLIC_STTIHUB_HTTPS true
put NEXT_PUBLIC_STTIHUB_DEFAULT_ORG "$org_slug"
