# Phase 04: Attendance

## Objective

Record attendance per session that graduation rules can trust, with class representatives, student views and reports.

## Read first

- [Phase 03 overview](../phase-03-live-classes/overview.md)
- `STTI Hub/stti-hub/actions/attendance.ts` and `class-reps.ts` (behaviour to match)
- [data-model.md](../data-model.md)

## Deliverables

| Path | Purpose | Step |
|---|---|---|
| `apps/api/src/db/attendance.py` | `AttendanceRecord` | 04.01 |
| `apps/api/src/services/attendance/marking.py` | `mark_session` | 04.01 |
| `apps/web` session attendance screen | roster with statuses | 04.01 |
| `apps/api/src/services/attendance/summary.py` | pure `attendance_summary(records, sessions, rules)` | 04.02 |
| `apps/web/app/orgs/[orgslug]/(withmenu)/attendance/page.tsx` | student view | 04.03 |
| `apps/web/app/orgs/[orgslug]/dash/classes/[classuuid]/attendance/` | grid and report | 04.03 |
| `apps/api/src/services/attendance/reports.py` | CSV | 04.03 |

## Implementation steps (do not reorder)

1. [04.01 Attendance records and marking](./04.01-attendance-records-and-marking.md) (L): One function marks a whole session's attendance atomically.
2. [04.02 Attendance rules and totals](./04.02-attendance-rules-and-totals.md) (M): Calculate each student's attendance rate once, from the rules snapshot.
3. [04.03 Views and reports](./04.03-views-and-reports.md) (M): Show students their attendance and give staff class reports with CSV and printable output.

## Edge cases

| Case | Required handling | Test | Step |
|---|---|---|---|
| Student marks attendance | 403 | `student_cannot_mark` | 04.01 |
| Representative marks another class or day | 403 | `rep_limited_to_own_class_and_day` | 04.01 |
| Two people save at once | last write per student wins, both recorded in history | `concurrent_marking_is_consistent` | 04.01 |
| Student not enrolled on that date | not listed and rejected | `only_enrolled_students_marked` | 04.01 |
| Cancelled session | cannot be marked | `cancelled_session_rejects_marks` | 04.01 |
| Partial failure | nothing saved | `marking_is_atomic` | 04.01 |
| No sessions yet | rate is 'not available', not 0 or 100 | `no_sessions_gives_no_rate` | 04.02 |
| Joined late | sessions before joining excluded | `late_joiner_counts_from_join` | 04.02 |
| All excused | not available | `all_excused_gives_no_rate` | 04.02 |
| Unmarked past session | counts as unmarked and shown to staff, not as absent | `unmarked_is_not_absent` | 04.02 |
| Rounding at the threshold | compare unrounded values | `threshold_uses_exact_value` | 04.02 |
| Name containing a formula | neutralised | `csv_neutralises_formulas` | 04.03 |
| Very large class and term | paged on screen, streamed CSV | `report_handles_large_classes` | 04.03 |
| Student requests another's report | 403 | `student_sees_own_only` | 04.03 |
| Print layout | headers repeat and no controls print | `print_view_has_no_controls` | 04.03 |

## Required tests

**04.01**

- `student_cannot_mark`: Student marks attendance
- `rep_limited_to_own_class_and_day`: Representative marks another class or day
- `concurrent_marking_is_consistent`: Two people save at once
- `only_enrolled_students_marked`: Student not enrolled on that date
- `cancelled_session_rejects_marks`: Cancelled session
- `marking_is_atomic`: Partial failure

**04.02**

- `no_sessions_gives_no_rate`: No sessions yet
- `late_joiner_counts_from_join`: Joined late
- `all_excused_gives_no_rate`: All excused
- `unmarked_is_not_absent`: Unmarked past session
- `threshold_uses_exact_value`: Rounding at the threshold

**04.03**

- `csv_neutralises_formulas`: Name containing a formula
- `report_handles_large_classes`: Very large class and term
- `student_sees_own_only`: Student requests another's report
- `print_view_has_no_controls`: Print layout


## Phase rules

- Attendance is calculated in exactly one place.
- Do not add geolocation or QR check-in.

## Definition of done

- [ ] Marking, totals and reports work
- [ ] All tests green
