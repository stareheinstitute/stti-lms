# Global rules: binding for every phase

You are a mid-level implementing agent. These decisions are already made. If reality contradicts the plan, take the safest route, write it under "Deviations" in the phase's `overview.md`, and say so. Never change course silently.

## 0. Read before writing code

1. The repository owner's engineering rules in their `CLAUDE.md` files.
2. [decisions.md](./decisions.md) and [data-model.md](./data-model.md).
3. The previous phase's `overview.md`.

## 1. Mindset and architecture

- Every change must leave the system simpler to change. Refactoring commits never mix with feature commits.
- Deep modules: one service folder per business concept (`classes`, `attendance`, `meetings`, `rules`, `support`), with one entry function per user intention.
- Business calculations are pure functions with table-driven tests. Routers authorise, validate, call one service function and return.
- New backend code: `apps/api/src/{db,services,routers}`, registered in `src/router.py`, with an Alembic migration in `apps/api/migrations/versions`. Never edit an old migration.
- New web code: pages under `apps/web/app/orgs/[orgslug]/`, calls in `apps/web/services/`, text in `apps/web/locales/en.json` (and `ar.json`, which has a coverage test).
- Colours and fonts come from `apps/web/styles/brand.css` and the design tokens; never hard-code brand colours.

## 2. Lexicon

| Term | Meaning | Never call it |
|---|---|---|
| Course | Content made of chapters and activities | program, module (for a course) |
| Path | An ordered set of courses with its own certificate (the owner calls this a track) | bundle |
| Class | One run of one course or one path with members and rules (`TeachingClass` in code) | cohort, section |
| Intake | A named period that groups classes | batch |
| Session | One scheduled meeting of a class (`ClassSession`) | lesson |
| Enrollment | A person's membership of a class (`ClassEnrollment`) or of a course or path | registration |
| Join request | A request to be admitted to the institute | application |

## 3. Domain values

- Times are stored as timezone-aware UTC; a class has a time zone (default `Africa/Nairobi`).
- Scores are normalised to percentages in one function; attendance is calculated only by `attendance_summary`.
- Rules are resolved only by `resolve_settings` and judged only by `evaluate`.

## 4. Security (non-negotiable)

1. The caller's identity comes from the server session or API token, never from a request field.
2. Every query is scoped to the organisation and, where relevant, the class. Use the existing helpers in `src/security/` (`is_org_member`, `require_org_admin`, resource access checks).
3. Responses are explicit read models, never raw table rows.
4. Every new endpoint has tests for anonymous, wrong organisation or class, and each role.
5. Secrets live only in environment settings or encrypted columns; never in code, logs, SQL files or chat.
6. Outbound requests use fixed hosts built from validated parts.
7. Student work is redacted before it reaches an AI model, and is treated as data, not instructions.
8. Destructive or irreversible actions on real data need a fresh backup and the owner's yes.

## 5. Testing (after every change)

| Layer | Tool | Command (from the folder shown) |
|---|---|---|
| Backend | pytest (SQLite in tests) | `apps/api`: `uv run pytest -q <files>`; locally `.venv/Scripts/python.exe -m pytest -q <files>` |
| Web logic and components | Bun test | `apps/web`: `bun test --isolate ./tests` |
| Types | TypeScript | `apps/web`: `node node_modules/typescript/bin/tsc --noEmit -p tsconfig.json` |
| Journeys | Playwright | `apps/e2e` |
| Running app | local scripts | `sttihub-dev/start.ps1`, `smoke_test.py`, `screenshots.mjs` |

- Tests are self-contained, with their values written in the test.
- After removing or moving pages, start the app: route conflicts appear only there.
- A phase is not done with failing or unexplained skipped tests.

## 6. Technical debt

A forced shortcut gets `DEBT(prudent-deliberate): <compromise>, <why now>, <remedy>` at the site and an entry in `overview.md`.

## 7. Git

Small, single-purpose commits. No AI attribution in commits or pull requests. Nothing is pushed or deployed without the owner's go-ahead.

## 8. Environment variable registry

| Variable | Where set | Phase | Purpose |
|---|---|---|---|
| `STTIHUB_SQL_CONNECTION_STRING` | API | 01 | Database (transaction pooler in production) |
| `STTIHUB_AUTO_MIGRATE` | API | 01 | `false` in production |
| `STTIHUB_REDIS_CONNECTION_STRING` | API | 01 | Redis |
| `STTIHUB_SERVERLESS` | API | 01 | Turns off in-process loops and unsupported features |
| `STTIHUB_CRON_SECRET` | API and database vault | 01 | Authenticates the tick |
| `STTIHUB_CONTENT_DELIVERY_TYPE` | API | 01 | `s3api` |
| `STTIHUB_S3_API_BUCKET_NAME` | API | 01 | R2 bucket |
| `STTIHUB_S3_API_ENDPOINT_URL` | API | 01 | R2 endpoint (access keys use the standard AWS variables) |
| `STTIHUB_HLS_ENABLED` | API | 01 | `false` |
| `STTIHUB_JUDGE0_API_URL` | API | 01 | Unset unless a code runner exists |
| `COLLAB_INTERNAL_KEY` | API | 01 | Unset in production |
| `NEXT_PUBLIC_COLLAB_URL` | Web | 01 | Unset in production |
| `STTIHUB_GOOGLE_CALENDAR_CLIENT_ID` | API | 03 | Google OAuth client |
| `STTIHUB_GOOGLE_CALENDAR_CLIENT_SECRET` | API | 03 | Google OAuth secret |
| `STTIHUB_ZOOM_ACCOUNT_ID` | API | 03 | Zoom app |
| `STTIHUB_ZOOM_CLIENT_ID` | API | 03 | Zoom app |
| `STTIHUB_ZOOM_CLIENT_SECRET` | API | 03 | Zoom app |
| `STTIHUB_ZOOM_HOST_EMAIL` | API | 03 | Meeting host |
| `STTIHUB_AI_PROVIDER` | API | 05 | `openrouter` |
| `STTIHUB_AI_API_KEY` | API | 05 | OpenRouter key |
| `STTIHUB_AI_MODEL_STANDARD` | API | 05 | First free model |
| `STTIHUB_AI_FALLBACK_MODELS` | API | 05 | Ordered fallbacks |
| `STTIHUB_GITHUB_TOKEN` | API | 05 | Read public repositories |
| `STTIHUB_RESEND_API_KEY` | API | 01 | Email |
| `MIGRATION_SOURCE_DB_URL` | Operator machine only | 08 | Old database, read-only |

Keep each `.env.example` in step (names only).

## 9. Definition of done, every phase

Deliverables behave as specified; required tests are green; types check; the app starts; no unrecorded debt; `overview.md` is complete, including manual checks someone can follow cold.
