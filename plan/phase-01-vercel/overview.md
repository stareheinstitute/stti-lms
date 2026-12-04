# Phase 01 overview (completed by the implementing agent)

Fill this in after the Definition of Done is met. Every section is mandatory; write "None" rather than leaving one blank. The phase is not done while this is empty.

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 01.01 Serverless mode and scheduled work | Not started |  |  |
| 01.02 Database, Redis and file storage on free services | In progress | 2026-12-03 | Steps 2 and 4 done early, with the owner's approval: `scripts/db/create-app-role.sql` applied to `stti-hub-test`; role `sttihub_app` lands in schema `sttihub` through the transaction pooler (role-level `search_path` is honoured); `vector` installed in schema `extensions`; old copy unchanged (`public` 21 tables / 7747 rows, `auth` 27 / 213, before and after) and unreadable to the app role. Connection string kept only in the untracked `.env.deploy.local`. `pg_cron` 1.6.4 and `pg_net` 0.20.4 are available, not installed. Upstash Redis answers a ping over TLS. R2 chosen; private bucket `sttihub-media` (Western Europe) created in the institute's Cloudflare account, where the owner added payment details; the owner created a key limited to that bucket. Checked 2026-12-03: upload, size read, ranged read, listing, signed link and delete work; a read without a key and listing all buckets are refused. The owner turned the Data API off (step 3); checked 2026-12-04 with the project's anon key: the old `profiles` table returns no rows (503, no schema cache) and the REST root answers 401. |
| 01.03 Direct uploads to storage | Not started |  |  |
| 01.04 Turn off what cannot run there | Not started |  |  |
| 01.05 Deploy, schedule and measure | Not started |  |  |

## What was built

_Path, purpose, anything non-obvious._

## Design decisions and rationale

- Usage probe numbers and monthly projection: ____
- Client address header: ____
- Messaging transport chosen: ____
- pg_cron and pg_net availability: both offered on the current plan (checked 2026-12-03)
- ____

## Deviations from requirements

____

## Issues and fixes

____

## Tests written

____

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
