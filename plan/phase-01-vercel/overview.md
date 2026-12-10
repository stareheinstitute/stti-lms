# Phase 01 overview (completed by the implementing agent)

Fill this in after the Definition of Done is met. Every section is mandatory; write "None" rather than leaving one blank. The phase is not done while this is empty.

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 01.01 Serverless mode and scheduled work | Done | 2026-12-08 | `STTIHUB_SERVERLESS`, `POST /api/v1/internal/tick` with `STTIHUB_CRON_SECRET`, tables `job` and `job_schedule`. Run once against the local database: 8 jobs ran; the two search-index jobs failed there (no Redis running, no `vector`). Not yet run on Vercel. |
| 01.02 Database, Redis and file storage on free services | Done | 2026-12-08 | Steps 2 and 4 done early, with the owner's approval: `scripts/db/create-app-role.sql` applied to `stti-hub-test`; role `sttihub_app` lands in schema `sttihub` through the transaction pooler (role-level `search_path` is honoured); `vector` installed in schema `extensions`; old copy unchanged (`public` 21 tables / 7747 rows, `auth` 27 / 213, before and after) and unreadable to the app role. Connection string kept only in the untracked `.env.deploy.local`. `pg_cron` 1.6.4 and `pg_net` 0.20.4 are available, not installed. Upstash Redis answers a ping over TLS. R2 chosen; private bucket `sttihub-media` (Western Europe) created in the institute's Cloudflare account, where the owner added payment details; the owner created a key limited to that bucket. Checked 2026-12-03: upload, size read, ranged read, listing, signed link and delete work; a read without a key and listing all buckets are refused. The owner turned the Data API off (step 3); checked 2026-12-04 with the project's anon key: the old `profiles` table returns no rows (503, no schema cache) and the REST root answers 401. On 2026-12-08: `scripts/migrate-production.sh` migrated the empty `sttihub` schema to `j0b5t1c2k3q4` over the session port; the async driver works through the transaction pooler; the app's own code stored, read and deleted an object in R2 and pinged Upstash. |
| 01.03 Direct uploads to storage | Built, not verified on a preview | 2026-12-08 | `POST /api/v1/uploads/tickets`; web files over 4 MB go straight to storage. Still to do: set the bucket CORS rule to the app origin (needs the preview address and the owner's yes), then a 50 MB upload there. |
| 01.04 Turn off what cannot run there | Built, not verified on a preview | 2026-12-08 | Off in serverless mode: live co-editing (autosave stays), video transcoding, captions, course import and migration, live message and notification streams (the app polls), code tasks unless a runner is set. The web app reads `NEXT_PUBLIC_STTIHUB_SERVERLESS` (and `NEXT_PUBLIC_STTIHUB_CODE_RUNNER`). Client address on Vercel comes from `x-vercel-forwarded-for`; confirm it on the preview. |
| 01.05 Deploy, schedule and measure | Prepared, not deployed | 2026-12-08 | `vercel.json`, `.vercelignore`, `scripts/set-vercel-env.sh`, `scripts/setup-tick.sql`, Python range relaxed. Owner steps are in [deploy-steps.md](./deploy-steps.md). `vercel.json` has not been tried against Vercel. The usage probe is not written. |

## What was built

_Path, purpose, anything non-obvious._

## Work started beside a request (01.01 step 5)

| Work | In serverless mode |
|---|---|
| Activity record, push, MCP audit entry, IndexNow ping, collaboration kick, bulk inbox rows | finishes before the response does (`core/background.py`) |
| AI agent reply in a chat | same, although slower than a second: queued, it would answer up to a minute late |
| Webhook delivery, AI grading on hand-in, video chapters | queued (`services/jobs/queue.py`) |
| Smart user group sync after a change | not run; the 15-minute scheduled sync covers it |
| Mention emails, deleting a downloaded zip | still FastAPI `BackgroundTasks`: check on the preview that they run (01.05) |
| LMS course conversion | still in-process; it keeps files on one machine, so it must be switched off in 01.04 |
| Video transcoding and caption consumers | not started; switched off in 01.04 |

## Design decisions and rationale

- Recurring jobs are listed in one place, `services/jobs/schedules.py`; the old loops remain for local use and call the same `run_once`.
- Work is claimed with a row lock and a 330-second lease, so a function that dies leaves it to be retried.
- In serverless mode startup only checks that the database answers; migrations are run at deploy time.
- `vector` is installed in schema `extensions`. R2 asked for a payment method; the owner added one.
- Database dumps made before a migration go to `.backups/`, which git ignores.

- Usage probe numbers and monthly projection: ____
- Client address header: ____
- Messaging transport chosen: polling every 30 s. A held stream alone sends 360 Redis commands per tab per hour; 40 people for 4 hours a day is about 1.7M a month, over the 200K estimate in the step.
- pg_cron and pg_net availability: both offered on the current plan (checked 2026-12-03)
## Deviations from requirements

- Not every former scheduler got a new test of `run_once`; their existing tests run the same code. The owner asked on 2026-12-08 for testing only where needed.
- The AI agent reply is awaited rather than queued (see the table above).
- The embedded MCP server is not started at boot in serverless mode; each `/mcp` request runs its own stateless session manager.
- 01.03: there is no `finish_upload` endpoint. The usual form is sent with the ticket in place of the file and `attach_direct_uploads` hands the endpoint the file, so each endpoint keeps its own permission, type and content checks. The code is in `services/utils/direct_upload.py`, tickets are in Redis rather than a table.
- 01.03: a direct upload is limited to 200 MB, because the function copies it to its 500 MB temporary disk. Longer videos must be linked (YouTube) rather than uploaded.
- 01.03: the feedback form, course import and course migration still send files through the API.
- 01.03: no web test file; the type check passed and the preview upload is the real check.
- 01.04: without streams nobody shows as online and typing indicators do not appear.
- 01.04: the 'changed since you opened it' warning and message stream reconnects already existed; no new tests for them or for the code-task notice.
- 01.02: no smoke test yet (no preview), and no test named `anon_key_cannot_read_app_tables`; the Data API is off and the schema privilege test covers the role.
- The migration script runs the app's own schema step, not `alembic upgrade head`: an empty schema is created from the models and stamped.
- No row counts of the old copy were taken on 2026-12-08: the app role has no privileges on `public` or `auth`, so it cannot have changed them (tested). The counts of 2026-12-03 stand.
- Course import and migration still write under `content/`; they also keep files between requests, so 01.04 must switch them off.

## Issues and fixes

____

## Tests written

- `src/tests/services/test_tick.py`: overlapping and missed ticks, retries, time budget, secret, serverless startup, response waiting for background work.
- `src/tests/services/test_direct_upload.py`: single use, owner only, size mismatch, size limit, ticket-to-file swap, orphan cleanup.
- `src/tests/services/test_serverless_features.py`: client address on and off Vercel, features refused in serverless mode.

## How to run automated tests

```bash
# exact commands and prerequisites
```

## How to verify this phase by hand

1. Call the tick endpoint with the secret and see jobs recorded. Result: ____
2. Open the preview URL on a phone and sign in. Result: ____
3. Anything else you did: ____

## Known debt

_Each `DEBT(prudent-deliberate)` comment with file:line and remedy, or "None"._

## Handoff notes for phase 02

____
