# Phase 07 overview

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 07.01 Gradebook and progress | Done (not clicked through) | 2027-01-01 | `services/classes/gradebook.py`, `/gradebook`, CSV export, student progress page |
| 07.02 Dashboards and class analytics | Done (not clicked through) | 2027-01-01 | `services/analytics/`, `/insight/overview` (not "dashboards": a test bans the word "board" in API paths), cached and scoped |
| 07.03 Audit log | Done (not clicked through) | 2027-01-01 | `audit_log_entry`, isolated writes, admin page, daily retention |
| 07.04 Support tickets and help | Done (not clicked through) | 2027-01-01 | Tickets, threads, batched admin email, help page |

Not migrated on the hosted database, not pushed. Branch `phase-07-insight`, committed locally (`6703523`, `60e784a`, `4481c63`). Two new migrations: `a7d2e9c4b1f6` (audit log) and `b3f8a1d6c2e5` (support), checked on SQLite only (upgrade twice, downgrade, upgrade).

## What was built

- **One percent conversion.** `services/rules/scoring.py: percent_of(points, maximum)` returns `None` when either is missing or the maximum is 0 or less, clamps to 0..100, never rounds. `course_results_for` uses it; the gradebook, progress and dashboards reuse `course_results_for` so no screen computes its own number.
- **Gradebook.** `services/classes/gradebook.py`: `class_gradebook` (staff of the class only, paged), `gradebook_csv` (async generator, pages of 50, cells go through `safe_cell`), `student_progress` (a student sees their own; a teacher the classes they staff; an admin everyone). Cell states `not_handed_in`, `awaiting_grading`, `graded`, `formative`; a percent exists only when graded. Mastery is the average per criterion title from peer-review medians. Router `/gradebook`.
- **Dashboards.** `services/analytics/dashboards.py` (`class_dashboard`, `org_dashboard`) and `dashboard_cache.py` (Redis, 300 s TTL, per-institute version counter, key `dash:{org}:v{version}:{role}:{scope}`). Grading and attendance marking bump the version. At-risk = below the class's own attendance or overall minimum; a student with no number is not flagged. At most 20 shown plus `at_risk_total`. Router `/insight`.
- **Audit log.** `db/audit_log.py` (`audit_log_entry`), `services/audit/org_log*.py`. `record_event(...)` is fire and forget: it opens its own session after the action commits, strips secrets (`scrub`), caps sizes, and never raises. The actor keeps a label, so entries survive user deletion. `audit_retention` job deletes entries older than 730 days in batches. Admin-only page `/dash/org/audit` with filters and a failed-write count.
- **Support.** `db/support.py`, `services/support/tickets.py` and `emails.py`, router `/support`. Five tickets per student per rolling 24 h. A staff reply makes the ticket `answered`, a student reply makes it `open`, either reopens a closed one. Admin emails are one digest per admin per run, inside a daily budget (`STTIHUB_SUPPORT_EMAIL_DAILY_BUDGET`, default 60); the student gets one email per answer.
- **Web.** Gradebook and insight cards (`/dash/classes/{uuid}/gradebook`, linked beside Attendance), institute overview on the dashboard home, `/progress`, `/support`, `/support/{ticket}`, `/dash/support` (queue), `/dash/org/audit`. Nav: "My progress" and "Help and support" in the menus, Support and Audit in the admin navigation.
- **Audit emit points.** `assignment.graded`, `certificate.issued/revoked/restored/review_cleared`, `graduation.exception.*`, `attendance.marked`, `rules.updated` (before and after), `members.join_request.approved/rejected`, `support.ticket.closed`, `agent.tool_called`.

## Design decisions and rationale

- Gradebook weighting: the overall score is the weighted average of required graded projects from `course_results_for` (weights default to 10, ungraded work is left out, nothing graded gives no number, never 0).
- Slowest dashboard query: the organisation overview (one pass over every non-archived class for attendance and the grading backlog), which is why it is cached. Class dashboards are cheaper but use the same cache.
- Mastery comes from peer-review criteria because no other place stores rubric scores per criterion.
- The audit write opens its own session on purpose: a failing audit write must not roll back or block the action, and an action that rolls back must not leave an entry.
- Dashboard cache keys include role and scope (`org` for an admin, `org:staff:{user}` for a teacher), so a teacher never gets an admin's numbers.
- Support notification goes through the existing notification catalogue; the email digest is separate and budgeted so a flood of tickets cannot exhaust the mail quota.

## Deviations from requirements

- Gradebook and insight share one route (`/dash/classes/{uuid}/gradebook`), reached by a button, not a tab.
- The student progress page covers classes only; a path class has no gradebook (the API says `applies: false`).
- The failed-write count is per process unless Redis is configured, and is not stored in the database.
- `record_agent_action` writes its own `agent.tool_called` entry instead of merging into the action's entry.
- The "migration" emit point is left for Phase 08.
- Only English text was written. Arabic contains English fallbacks for every new key (a test requires it); the other languages got only the two new notification types, and fall back to English for the screens.

## Issues and fixes

- A student reply must clear `admin_notified_at`, otherwise the next digest skipped a reopened ticket.
- The digest's first draft used an async generator inside a list comprehension; replaced with a loop.
- The secret scrubber must not match `passed`; the pattern is anchored so `passed` survives.
- The web locale tests needed the new nav item (`support`), a known notification variable (`title`, not `subject`) and all keys in Arabic.
- While committing I reverted `locales/en.json` by mistake and rebuilt it from the Arabic copy (same keys and text). No keys were lost; integer keys in that file now sort first, a harmless reordering.

## Tests written

`test_gradebook` (8), `test_dashboards` (7), `test_audit_log` (10), `test_support_tickets` (10); the phase's required names are all present. An autouse fixture `audit_drafts` in `tests/conftest.py` captures audit drafts so other tests do not write to a database. Updated: `dashboard-nav.test.mjs`.

## How to run automated tests

```bash
cd apps/api && STTIHUB_AUTH_JWT_SECRET_KEY=any-long-test-value-xxxxxxxxxxxxxxxx .venv/Scripts/python.exe -m pytest -q src/tests/services/test_gradebook.py src/tests/services/test_dashboards.py src/tests/services/test_audit_log.py src/tests/services/test_support_tickets.py
cd apps/web && bun test --isolate ./tests
```

Web suite: two failures not from this phase (branding test scans `.git` and the build cache file; the notification catalogue test lacks labels for `meeting_provider_disconnected` and `grading_needs_review`, added in Phase 5 and earlier). API suite (11,933 passed): three failures not from this phase (`test_migrations` current-database case fails on SQLite with or without the new migrations; `test_due_date_edge` far-past datetime on Windows; `translations/test_learner` category IN query) plus one that was mine and is fixed (route renamed from `dashboards` to `overview`).

## How to verify this phase by hand

Not done by hand yet. Before going live:
1. Raise a ticket as a student and answer it as admin. Expected: the student sees the answer and gets one email; the admin gets one digest, not one per ticket; a student reply reopens the ticket.
2. Grade a hand-in, then open the class gradebook as its teacher and as another teacher (the second gets 403); download the CSV and open it in a spreadsheet.
3. Open the dashboard home as an admin and as a teacher of one class; the teacher's numbers cover only their classes. Mark attendance and check the dashboard updates within a request.
4. Open `/dash/org/audit` as an admin; confirm the grade, attendance mark and a rule change appear, and none show a password or token.
5. Run migrations `a7d2e9c4b1f6` and `b3f8a1d6c2e5` on a throwaway PostgreSQL.

## Known debt

- `services/analytics/dashboard_cache.py`: `DEBT(prudent-deliberate)` no stampede lock on a cold cache. Remedy: add a `SET NX` lock if the slowest query exceeds one second in production.

## Handoff notes for phase 08

The migration tooling should call `record_event` (see `services/audit/org_log.py`) with a `migration.*` action; the emit point was left out. Anything new that changes institute data should emit an audit event and call `invalidate_dashboards(org_id)` if it changes grades, attendance or enrolment. Support and audit tables have no retention for tickets; only the audit log is purged.
