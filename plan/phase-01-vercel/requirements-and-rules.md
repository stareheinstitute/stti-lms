# Phase 01: Run on Vercel and free services

> **Work slowly.** This phase decides whether the chosen free hosting is workable. Stop at the capacity gate if the numbers do not fit.

## Objective

Make the app run correctly as short-lived functions on Vercel, with Supabase Postgres, Upstash Redis and Cloudflare R2, and decide from measurements whether the free tiers are enough.

## Read first

- [Phase 00 overview](../phase-00-safe-base/overview.md)
- [decisions.md](../decisions.md) ADR-002 to ADR-005
- `docker/nginx.conf` (the routing to reproduce)
- `apps/api/src/core/events/events.py` (everything started at boot)

## Deliverables

| Path | Purpose | Step |
|---|---|---|
| `apps/api/src/services/jobs/tick.py` | `run_due_jobs(db, now)`: the single entry point | 01.01 |
| `apps/api/src/routers/internal_jobs.py` | `POST /api/v1/internal/tick` | 01.01 |
| `apps/api/src/db/scheduled_jobs.py` | tables `job` and `job_schedule` | 01.01 |
| `apps/api/src/core/events/events.py` | skip loops and auto-install when serverless | 01.01 |
| `apps/api/src/core/events/database.py` | pooler-safe engine | 01.02 |
| `apps/api/config/config.py` | settings for storage and pooling | 01.02 |
| `scripts/db/create-app-role.sql` | role `sttihub_app`, schema `sttihub`, privileges | 01.02 |
| `scripts/migrate-production.sh` | backup, then `alembic upgrade head` over the session pooler | 01.02 |
| `.env.example` files | names only | 01.02 |
| `apps/api/src/services/utils/upload_content.py` | `create_upload_ticket` and `finish_upload` | 01.03 |
| `apps/api/src/routers/uploads.py` | the two endpoints | 01.03 |
| `apps/web/services/utils/ts/requests.ts` | one `uploadFile` helper | 01.03 |
| `apps/web/tests/direct-upload.test.mjs` | client behaviour | 01.03 |
| `apps/api/src/core/serverless.py` | one function saying which features are off | 01.04 |
| `apps/api/src/services/security/rate_limiting.py` | client address on Vercel | 01.04 |
| `apps/api/src/services/messaging/realtime.py` | lighter heartbeat or polling | 01.04 |
| `apps/web` editor and settings | hide switched-off options | 01.04 |
| `vercel.json` | services `web` and `api` with rewrites | 01.05 |
| `apps/api/pyproject.toml` | allow any Python 3.14 | 01.05 |
| `scripts/setup-tick.sql` | pg_cron job calling the tick endpoint | 01.05 |
| `scripts/usage_probe.py` | scripted classroom usage | 01.05 |

## Implementation steps (do not reorder)

1. [01.01 Serverless mode and scheduled work](./01.01-serverless-mode-and-scheduled-work.md) (L): Replace the long-running loops started at boot with one authenticated tick endpoint that runs due jobs, and make startup cheap.
2. [01.02 Database, Redis and file storage on free services](./01.02-database-redis-and-file-storage-on-free-services.md) (M): Point the app at the Supabase project `stti-hub-test` (the owner's choice for now) through the transaction pooler, in its own schema and role so the public Data API cannot reach it, plus Upstash Redis and Cloudflare R2, with migrations run deliberately instead of at startup.
3. [01.03 Direct uploads to storage](./01.03-direct-uploads-to-storage.md) (L): Send files from the browser straight to storage, because requests through a function are limited to 4.5 MB.
4. [01.04 Turn off what cannot run there](./01.04-turn-off-what-cannot-run-there.md) (M): Switch off live co-editing, video transcoding, captions and code running in serverless mode, tune live messaging, and make rate limits see real client addresses.
5. [01.05 Deploy, schedule and measure](./01.05-deploy-schedule-and-measure.md) (M): Deploy web and backend together, start the minute tick, and measure usage against the free limits before building more.

## Edge cases

| Case | Required handling | Test | Step |
|---|---|---|---|
| Two ticks overlap | row lock plus `locked_until`; second one skips | `overlapping_ticks_run_a_job_once` | 01.01 |
| Tick misses for hours | each job processes what is due now, once, without replaying every missed run | `missed_ticks_do_not_flood` | 01.01 |
| Wrong or missing secret | 404, nothing runs | `tick_rejects_wrong_secret` | 01.01 |
| Job raises | record error, retry with delay, stop after 3 | `failed_job_retries_then_parks` | 01.01 |
| Function time nearly spent | stop claiming new jobs | `tick_stops_before_time_limit` | 01.01 |
| Prepared statement error from the pooler | statement cache off; covered by a test against a pooler | `queries_work_through_transaction_pooler` | 01.02 |
| `vector` extension unavailable | app starts; AI search stays off and says so, with no repeating error log | `missing_vector_extension_is_quiet` | 01.02 |
| Local file written on a read-only filesystem | every write goes to storage or `/tmp` | `no_write_outside_tmp` | 01.02 |
| Database unreachable at cold start | fail fast with a clear message | `cold_start_failure_is_reported` | 01.02 |
| Anyone holding the project's public (anon) key asks the Data API for an app table | no table is reachable | `anon_key_cannot_read_app_tables` | 01.02 |
| `search_path` ignored by the pooler | tables would land in `public`; the migration script refuses to run unless `current_schema()` is `sttihub` | `migration_refuses_wrong_schema` | 01.02 |
| App role used to read the old copy | denied: no privileges on `public` or `auth` | `app_role_cannot_read_old_copy` | 01.02 |
| Client lies about size or type | check the stored object, delete on mismatch | `finish_rejects_size_or_type_mismatch` | 01.03 |
| Ticket reused or expired | single use, 10 minute life | `ticket_is_single_use_and_expires` | 01.03 |
| User finishes another user's ticket | 403 | `ticket_belongs_to_its_creator` | 01.03 |
| Upload abandoned | a tick job deletes unfinished objects after 24 hours | `orphan_uploads_are_removed` | 01.03 |
| File over the institute limit | refused before the upload starts | `oversize_is_refused_up_front` | 01.03 |
| Two people edit one page | last save wins with a 'changed since you opened it' warning | `stale_page_save_is_warned` | 01.04 |
| All users appear as one address | rate limit keys use the real address | `rate_limit_uses_forwarded_client_address` | 01.04 |
| Forged forwarding header from a direct client | ignored | `forged_address_header_is_ignored` | 01.04 |
| Existing code task while code running is off | read-only with a clear message | `code_task_disabled_notice` | 01.04 |
| Streaming response cut at the time limit | client reconnects without duplicating messages | `message_stream_reconnects` | 01.04 |
| Services (beta) not available or rejects the layout | deploy as two Vercel projects with the web one rewriting to the api one | `routing_reaches_both_services` | 01.05 |
| Function bundle over the limit | remove unused dependencies; Python limit is 500 MB | `bundle_size_is_under_limit` | 01.05 |
| pg_net unavailable | use another free scheduler that can send a header every minute; record it | `tick_arrives_every_minute` | 01.05 |
| Projected CPU above the limit | stop; the owner chooses a paid plan or a single server | `capacity_gate_recorded` | 01.05 |

## Required tests

**01.01**

- Each former scheduler: `run_once` does its work for a seeded database
- Startup in serverless mode creates no background task
- `overlapping_ticks_run_a_job_once`: Two ticks overlap
- `missed_ticks_do_not_flood`: Tick misses for hours
- `tick_rejects_wrong_secret`: Wrong or missing secret
- `failed_job_retries_then_parks`: Job raises
- `tick_stops_before_time_limit`: Function time nearly spent

**01.02**

- Integration run of the smoke test against the preview services
- `queries_work_through_transaction_pooler`: Prepared statement error from the pooler
- `missing_vector_extension_is_quiet`: `vector` extension unavailable
- `no_write_outside_tmp`: Local file written on a read-only filesystem
- `cold_start_failure_is_reported`: Database unreachable at cold start
- `anon_key_cannot_read_app_tables`: Anyone holding the project's public (anon) key asks the Data API for an app table
- `migration_refuses_wrong_schema`: `search_path` ignored by the pooler
- `app_role_cannot_read_old_copy`: App role used to read the old copy

**01.03**

- `finish_rejects_size_or_type_mismatch`: Client lies about size or type
- `ticket_is_single_use_and_expires`: Ticket reused or expired
- `ticket_belongs_to_its_creator`: User finishes another user's ticket
- `orphan_uploads_are_removed`: Upload abandoned
- `oversize_is_refused_up_front`: File over the institute limit

**01.04**

- `stale_page_save_is_warned`: Two people edit one page
- `rate_limit_uses_forwarded_client_address`: All users appear as one address
- `forged_address_header_is_ignored`: Forged forwarding header from a direct client
- `code_task_disabled_notice`: Existing code task while code running is off
- `message_stream_reconnects`: Streaming response cut at the time limit

**01.05**

- `apps/e2e` smoke journey against the preview URL: sign in, open a course
- `routing_reaches_both_services`: Services (beta) not available or rejects the layout
- `bundle_size_is_under_limit`: Function bundle over the limit
- `tick_arrives_every_minute`: pg_net unavailable
- `capacity_gate_recorded`: Projected CPU above the limit


## Phase rules

- Local development with `sttihub-dev` must keep working.
- No secret in the repository, logs or SQL files.
- Do not build product features in this phase.
- Do not upgrade to a paid plan without the owner's written yes.

## Definition of done

- [ ] Preview deployment works end to end
- [ ] All scheduled and background work proven to run
- [ ] Capacity go/no-go accepted by the owner
- [ ] Owner's confirmation that the institute's use is allowed on the free plan's terms is on record (given 2026-12-02)
