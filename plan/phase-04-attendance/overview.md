# Phase 04 overview (completed by the implementing agent)

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 04.01 Attendance records and marking | Done | 2026-12-14 | Marking service, roster, representative rules, automatic marking. |
| 04.02 Attendance rules and totals | Done | 2026-12-14 | One pure function, `attendance_summary`. |
| 04.03 Views and reports | Done | 2026-12-14 | Student page, class grid, streamed CSV, print layout. |

## What was built

API (`apps/api`):

- `src/db/attendance.py`: `AttendanceRecord` (one current row per session and student) and `AttendanceChange` (append-only history of every write: who, from where, when). Migration `f3a9d1c7b2e5` (after `e8d2b3a9c6f1`), upgrade and downgrade run on a throwaway Postgres 17.
- `services/attendance/summary.py`: `attendance_summary(marks, sessions, rules, joined_at, now)` returns attended, absent, excused-left-out, unmarked and an exact `Fraction` rate (`None` = not available). `meets(minimum_percent)` compares the exact value. Nothing else divides attended by held.
- `services/attendance/marking.py`: `mark_session(db, user_id, class_uuid, session_uuid, entries, *, source=None, now=None)`. Everything is validated first, then saved in one transaction with the session row locked; a failure while saving rolls back all of it. It sets `class_session.has_attendance`, which stops regeneration of that session (Phase 3 hook).
- `services/attendance/roster.py`: who is listed (enrolled, not withdrawn, joined before the session ended) and who may mark (staff any time; a representative only when the class rule `attendance.rep_can_mark` is on and only on the session's day in the class time zone).
- `services/attendance/standings.py`: loads facts and calls the summary; paged students (100 per page), one student's view, and `my_classes` including today's sessions a representative may mark.
- `services/attendance/reports.py`: streamed CSV; cells starting with `=`, `+`, `-`, `@`, tab or carriage return get a leading apostrophe.
- `services/attendance/automatic.py` and schedule `attendance_auto_mark` (every 15 minutes): for classes with `auto_mark` on, students nobody marked are recorded present 30 minutes after a session ends, for sessions that ended within the last 7 days.
- Router `/attendance`: `GET /mine?org_id`, `GET|PUT /{class}/sessions/{session}`, `GET /{class}/summary?page`, `GET /{class}/report.csv`, `GET /{class}/students/{id}`.

Web (`apps/web`): `services/attendance/attendance.ts`; `components/Dashboard/Attendance/` (`SessionRoster`, `ClassAttendanceReport`); pages `dash/classes/[classuuid]/attendance` (grid, CSV, print) and `.../attendance/[sessionuuid]` (roster); student page `(withmenu)/attendance` and representative page `(withmenu)/attendance/mark/[classuuid]/[sessionuuid]`; links in the class page, the profile menu and the mobile sheet; English and Arabic text under `attendance_area`.

## Design decisions and rationale

- Late, excused and absent follow the class rules `attendance.counts_as_attended` and `attendance.excused` (excluded, attended or absent).
- The rate uses sessions that have ended, are not cancelled, are flagged to count and started after the student joined.
- A past session nobody marked is "unmarked": shown to staff, never counted as absent.
- The attendance rules are read from the class's current rules, not from the enrollment snapshot, because the snapshot only holds graduation, assessment and late-work rules. Graduation (phase 06) must call `attendance_summary` and compare with the snapshotted `graduation.min_attendance_percent`.
- Concurrent saves are serialised by the session row lock; the later write stands and both stay in `attendance_change`. On SQLite (tests) the lock is a no-op, so the test exercises the two writes in sequence.
- Automatic marking records "present" for unmarked students because no meeting provider reports who joined; staff or a representative can change any automatic mark.

## Deviations from requirements

- Imported attendance (source "imported") is accepted by the service but no import screen exists; it belongs to phase 08.
- Rate is by class, not by course; a student in two classes has two rates.

## Issues and fixes

- A refused save used to roll back and expire rows other code still held; refusals now happen before any write, and only a failure during the write rolls back.

## Tests written

- `src/tests/services/test_attendance.py` (24): all required names across 04.01 and 04.02, plus `csv_neutralises_formulas`, `report_handles_large_classes`, `student_sees_own_only`, the representative's session offer, automatic marking and a failure while saving.
- `src/tests/routers/test_phase_04_access.py` (12): every endpoint refuses visitors and members of another institute.
- `apps/web/tests/attendance-print-layout.test.mjs` (3): `print_view_has_no_controls` checks the controls are hidden for printing, the header row repeats and rows are not split.

## How to run automated tests

```bash
# from apps/api
python -m pytest -q -p no:cacheprovider src/tests/services/test_attendance.py src/tests/routers/test_phase_04_access.py src/tests/services/test_tick.py src/tests/core/test_migration_graph.py
# from apps/web
bun test --isolate ./tests/attendance-print-layout.test.mjs
```

## How to verify this phase by hand

1. Open a class, press Attendance, open a past session, tap statuses on a phone and Save. Result: not yet clicked through in a browser.
2. Make a student a class representative, switch `rep_can_mark` on, and check they see "Mark today's session" on their Attendance page only on the day of a session. Result: not yet tried.
3. Download the CSV and print the grid. Result: not yet tried.

## Known debt

None.

## Handoff notes for phase 05 and 06

- Call `services.attendance.summary.attendance_summary` through `standings.standing_of` for any attendance figure; compare with `AttendanceSummary.meets(minimum_percent)`.
- `class_session.counts_for_attendance` already removes a session from every figure.
