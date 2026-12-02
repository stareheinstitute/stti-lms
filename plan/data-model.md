# New and changed data

Existing tables are in `apps/api/src/db/`. Columns shown are the important ones; step files give constraints. Access: **A** administrators, **S** staff of that course or class, **O** the person, **E** enrolled students, **Sys** server only. All tables carry `org_id`.

| Table | Key columns | Read | Write | Phase |
|---|---|---|---|---|
| `job`, `job_schedule` | kind, payload, run_after, attempts, status; every_seconds, locked_until | A | Sys | 01 |
| `upload_ticket` | owner, purpose, key, size, mime, expires_at, used_at | O | Sys | 01 |
| `category`, `course_category`, `path_category` | name, slug, position, archived | all members | A; links by S | 02 |
| `intake` | name, starts_on, archived | S, A | A | 02 |
| `teaching_class` | course_id or path_id, intake_id, usergroup_id, status, dates, timezone, settings | E, S, A; open ones: members | S, A | 02 |
| `class_staff`, `class_rep` | class_id, user_id, role | E, S, A | S, A | 02 |
| `class_enrollment` | class_id, user_id, status, joined_at, rules_snapshot | O, S, A | enrollment service | 02 |
| settings columns | on organisation config, course, path, class | by scope | per ADR-008 | 02 |
| `org_join_request` | user_id, status, reason, decided_by | O, A | A | 02 |
| `class_timetable_rule`, `calendar_exception` | weekday, start, duration, validity; scope, dates | E, S, A | S, A | 03 |
| `class_session` | starts_at, ends_at, status, counts_for_attendance, provider, join_url | E (link only if enrolled) | S, A, Sys | 03 |
| `class_session_private` | external_id, host_url, sync state | S, A | Sys | 03 |
| `integration_credential` | provider, encrypted token, status | A | A, Sys | 03 |
| `attendance_record` | session_id, user_id, status, marked_by, source | O, S, rep, A | marking service | 04 |
| `rubric_template` | name, criteria | S, A | S, A | 05 |
| assignment changes | `due_at`, `group_mode`; task type `REPOSITORY`; submission `group_submission_id`, graded commit | as today | as today | 05 |
| `submission_extension` | assignment, user or group, due_at, reason | O, S, A | S, A | 05 |
| activity details | `is_checkpoint`, `is_final` | as today | S, A | 05 |
| certificate changes | `class_enrollment_id`, `rules_snapshot`, `revoked_at` | O, S, A; public lookup by code | issue service; revoke A | 06 |
| `audit_log_entry` | actor, action, target, before, after, outcome | A | Sys | 07 |
| `support_ticket`, `support_message` | subject, status; body, author | O, A | O, A | 07 |
| `migration_map` | source_table, source_id, new_id | Sys | Sys | 08 |

## Settings groups

| Group | Fields (default) | Edited by |
|---|---|---|
| delivery | live_classes (false), timezone (Africa/Nairobi) | S, A |
| attendance | counts_as_attended (present, late), excused (excluded), auto_mark (off), rep_can_mark (false) | S, A |
| assessment | pass_mark (50), grade_scale, ai_grading_mode (suggest) | S, A |
| late_work | allow_late (false), grace_minutes (1), penalty_percent_per_day (0), max_penalty_percent (100) | S, A |
| graduation | min_attendance_percent (none), require_all_lessons (true), require_checkpoints, require_quizzes, require_assignments (true), require_final, min_overall_percent (none), allow_early (false) | S, A |
| groups | min_size (2), max_size (6) | S, A |
| enrollment | self_enroll, capacity (none), opens_at, closes_at | A |
| certificate | enabled (true), template, signer_name | A |

## Migration mapping (old to new)

| Old table | New |
|---|---|
| `profiles` with logins | users and memberships (admin, instructor, student roles); pending ones become join requests |
| `programs`, `modules`, `topics` | courses, chapters, page activities |
| resources | library items |
| `cohorts`, `enrollments` | intakes, classes, class enrollments |
| `assignments`, `submissions` | assignments with repository tasks, submissions and grades |
| `grading_templates` | rubric templates |
| `attendance`, `calendar_exceptions` | sessions, attendance records, calendar exceptions |
| `student_groups` and members | project groups |
| `support_tickets` | support tickets |
| notifications, push subscriptions, preferences, passwords | not migrated |
