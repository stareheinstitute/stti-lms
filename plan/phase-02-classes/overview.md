# Phase 02 overview (completed by the implementing agent)

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 02.01 Categories | Built, not deployed | 2026-12-10 | API, management screen, picker on course and path editors, filter chips in the catalogue |
| 02.02 Classes and intakes | Built, not deployed | 2026-12-10 | API and screens |
| 02.03 Class enrollment and class representatives | Built, not deployed | 2026-12-10 | API and roster screen; no student-facing "join" button (see deviations) |
| 02.04 Rules and settings | Built, not deployed | 2026-12-10 | Engine, API, editor on class, course, path and institute |
| 02.05 Admission approval | Built, not deployed | 2026-12-11 | Signup mode "approval", requests screen, waiting screen |

"Not deployed": the hosted database has not had the two new migrations applied, and nothing is pushed to `stare main`. Neither is done without the owner's go-ahead. Nothing in this phase has been clicked through in a browser; it is covered by automated tests and the type checker only.

## What was built

**API (`apps/api/src`)**
- `db/categories.py`, `services/categories/`, `routers/categories.py`: `/categories/` (list, create), `PUT /categories/order`, `PATCH` and `DELETE /categories/{id}` (delete archives when in use), `GET` and `PUT /categories/resource/{uuid}`. The course list takes `?category=` (repeatable, matches any) and still applies the viewer's access rules.
- `db/classes.py`: `Intake`, `TeachingClass` (exactly one of course or path, enforced by a check constraint and the service), `ClassStaff`, `ClassRep`, `ClassEnrollment`. Each class owns one user group (`CLASS_GROUP_KIND = "class"`), so membership reuses user groups.
- `services/classes/`: `classes.py` (create, update, status table, staff by email), `enrollment.py`, `reps.py`, `members.py` (add by address, CSV import, at most 500 addresses), `access.py`.
- `routers/classes.py` under `/classes`: intakes, list, create, detail, update, status, delete, `join`, students, `students/import`, `students/{id}`, `staff`, `reps/{id}`.
- `db/rules.py`, `services/rules/settings.py` (pure) and `store.py`, `routers/rules.py`: settings at four scopes, copied onto each enrollment.
- `db/join_requests.py`, `services/orgs/join_requests.py`, `routers/join_requests.py`, plus signup mode `approval` through the org config, signup and Google sign-in.
- Migrations `c4t3g0r1e5a6` (categories) and `d7c1a55e5b02` (classes, rules, join requests). Alembic head is `d7c1a55e5b02`.

**Web (`apps/web`)**
- `services/classes/classes.ts`: one client for all of the above.
- `components/Dashboard/Classes/` (`useClassApi`, `ClassStudents`, `ClassPeople`, `CategoryPicker`), `components/Dashboard/Rules/` (`RulesEditor`, `ruleFields`), `components/Objects/Courses/CategoryFilter.tsx`.
- Screens: `dash/org/categories`, `dash/classes` (list, new class, intakes), `dash/classes/[classuuid]` (status, roster, staff, join codes, rules), `dash/classes/rules` (institute, course and path defaults), `dash/users/requests`, `(withmenu)/waiting`.
- Wiring: sidebar entries (Classes, Categories, Join requests), "Approval needed" as a third way to join in Signups and invite, a message after signing up under approval, category chips in the course catalogue and pickers in the course and path editors.
- All text is under `classes_area` in `en.json` and `ar.json`. The other 20 locale files fall back to English.

## Design decisions and rationale

- Final settings schema (`services/rules/settings.py`): groups `delivery` (live_classes, timezone), `attendance` (excused, auto_mark, rep_can_mark), `assessment` (pass_mark, grade_scale, ai_grading_mode), `late_work` (allow_late, grace_minutes, penalty_percent_per_day, max_penalty_percent), `graduation` (min_attendance_percent, require_all_lessons, require_checkpoints, require_quizzes, require_assignments, require_final, min_overall_percent, allow_early), `groups` (min_size, max_size), `enrollment` (self_enroll, capacity, opens_at, closes_at), `certificate` (enabled, signer_name). `enrollment` and `certificate` are `ADMIN_ONLY_GROUPS`. `SNAPSHOT_GROUPS` are copied onto the enrollment as `rules_snapshot`.
- Resolution order, lowest to highest: built-in defaults, institute, course or path, class. A blank value inherits and the screen shows what it inherits. An empty group `{}` clears the layer.
- Exact `enroll` signature the next phases import: `enroll(db, klass, user_id, source, *, actor_id=None, now=None)` in `services/classes/enrollment.py`. `source` is one of staff, self, code, import, approval. It locks the class row (`FOR UPDATE`) to count capacity, applies the enrolment window to self and code sources only, returns the existing enrollment when there is one, and enrols the student in the course or path content.
- The class's user group is linked to the content only when the content is already restricted to groups. Open content stays open; linking it would have made it private to the class.
- Class groups are read-only under user groups. `require_not_class_group` guards every edit path (members, groups, bulk, access, sync, join codes, invitations).
- Join requests go to the admins once per day as one notification, not one per request. Approving is idempotent, and a class that refuses the person (full, closed) does not undo the approval; the reason comes back as `class_error`.
- Staff are added by email, not by a numeric id, so the screen needs no user search.

## Deviations from requirements

- Rules are stored in one `rule_settings` table (scope, scope id, JSON values), not as columns on each of institute, course, path and class. The values are validated by typed models on every write, and the layers resolve in one place.
- Category filtering is in the catalogue (chips) only. The search page does not filter by category.
- There is no student-facing "join this class" button. The endpoint `POST /classes/{uuid}/join` exists and join codes work; a catalogue-side button was not built.
- Join codes on the class screen are shown to administrators only, because the existing user-group code API requires an organisation administrator.
- Only English and Arabic text was written for the new screens (the repository's rule is that Arabic must be complete; the other languages fall back).
- No timetable and no attendance, as the phase rules say.

## Issues and fixes

- A person who was not a member of the institute could join a class through `/classes/{uuid}/join` (got a 422). The route now requires institute membership.
- The first migration check failed to create an index because the inspector cached an earlier state. The helper now returns whether it created the object.
- `bulk.py` had CRLF line endings in the working copy while the repository uses LF, which made a small change look like 500 lines. Restored to LF.
- The staff endpoint first took a numeric id. Changed to `POST /classes/{uuid}/staff` with `{email}`.
- Two navigation tests listed the exact destinations and were updated for the new Classes entry.

## Tests written

- `tests/services/test_categories.py`, `test_classes.py`, `test_rules.py`, `test_join_requests.py` (API, in memory).
- `tests/routers/test_phase_02_access.py`: every new endpoint answers 401 without a login and 403 or 404 for a user of another institute.
- `apps/web/tests/rule-fields.test.mjs`: an emptied input is removed from the stored group while settings the form does not show are kept; a stored `false` is not shown as "inherited".
- Not covered: browser behaviour of the new screens, and two simultaneous enrolments into the last place of a class (the lock relies on PostgreSQL and the tests run on SQLite).

## How to run automated tests

```bash
cd apps/api
./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --no-header --tb=short \
  src/tests/services/test_categories.py src/tests/services/test_classes.py \
  src/tests/services/test_rules.py src/tests/services/test_join_requests.py \
  src/tests/routers/test_phase_02_access.py

cd ../web
NODE_OPTIONS=--max-old-space-size=8192 node node_modules/typescript/bin/tsc --noEmit -p tsconfig.json
bun test --isolate ./tests
```

Results on 2026-12-10 and 2026-12-11: the classes tests (68) and the wider API tests around user groups, joining, email, notifications, paths and courses (1,256) passed; the web type check is clean; the web suite passed except the two navigation tests, which were then updated and pass.

## How to verify this phase by hand

Needs the two migrations applied first (`scripts/migrate-production.sh` backs up before it runs).

1. Open Organization, Categories, add the starter list, then edit a course and tick two categories. In the catalogue the chips narrow the list to courses in either one.
2. Classes, create an intake, then two classes in it, each for a course. Open one, open it for enrolment, add a student by email, make them class rep, and change their status.
3. In Signups and invite choose "Approval needed". In a private window sign up, then open Users, Join requests and approve with a class chosen. The person should land in the class.
4. In Classes, Rules, set a pass mark for the institute, override it on a course, and check the class screen shows both as inherited.

## Known debt

None marked `DEBT(prudent-deliberate)`. Open items are the deviations above.

## Handoff notes for phase 03

- Import `enroll` and `find_enrollment` from `services/classes/enrollment.py`; do not insert into `ClassEnrollment` directly.
- Read teaching settings with `effective_for_class` (live) or the enrollment's `rules_snapshot` (what the student joined under). `apply_to_current_students` is the only thing that rewrites snapshots.
- Use `CLASS_GROUP_KIND` to tell a class's user group from an ordinary one.
- Before deploying: run the two migrations on the hosted database, then push to `stare main`. The `stare` branch already carries other work that this branch does not, so merge it first.
