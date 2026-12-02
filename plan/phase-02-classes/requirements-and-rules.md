# Phase 02: Categories, classes, intakes and admission

## Objective

Add categories, flexible classes of a course or path, rules that staff set on screen, and approval of people who ask to join.

## Read first

- [Phase 01 overview](../phase-01-vercel/overview.md)
- [data-model.md](../data-model.md)
- [decisions.md](../decisions.md) ADR-006 to ADR-009
- `apps/api/src/db/usergroups.py`, `usergroup_extras.py` (membership, managers, join codes to reuse)

## Deliverables

| Path | Purpose | Step |
|---|---|---|
| `apps/api/src/db/categories.py` | `Category`, `CourseCategory`, `PathCategory` | 02.01 |
| `apps/api/src/services/categories/categories.py` | create, reorder, archive, assign, list | 02.01 |
| `apps/api/src/routers/categories.py` | routes under `/api/v1/categories` | 02.01 |
| `apps/web/app/orgs/[orgslug]/dash/org/categories/page.tsx` | management screen | 02.01 |
| `apps/web/app/orgs/[orgslug]/(withmenu)/courses/courses.tsx` | filter chips | 02.01 |
| `apps/api/src/db/classes.py` | `Intake`, `TeachingClass`, `ClassStaff`, `ClassRep`, `ClassEnrollment` | 02.02 |
| `apps/api/src/services/classes/classes.py` | `create_class`, `update_class`, `set_status` | 02.02 |
| `apps/api/src/routers/classes.py` | `/api/v1/classes` | 02.02 |
| `apps/web/app/orgs/[orgslug]/dash/classes/` | list, create, detail | 02.02 |
| `apps/api/src/services/classes/enrollment.py` | `enroll`, `withdraw`, `complete` | 02.03 |
| `apps/api/src/services/classes/reps.py` | add and remove representatives | 02.03 |
| `apps/web` class members tab | roster, add, import, status | 02.03 |
| `apps/api/src/services/rules/settings.py` | pure `resolve_settings(layers)` and schemas | 02.04 |
| `apps/api/src/db/rules.py` | settings columns | 02.04 |
| `apps/web/components/Dashboard/Rules/` | one form per group, showing inherited values | 02.04 |
| `apps/api/src/db/join_requests.py` | `OrgJoinRequest` | 02.05 |
| `apps/api/src/services/orgs/join.py` | signup mode `approval` | 02.05 |
| `apps/web/app/orgs/[orgslug]/(withmenu)/waiting/page.tsx` | waiting screen | 02.05 |
| `apps/web/app/orgs/[orgslug]/dash/users/requests/page.tsx` | approve or reject | 02.05 |

## Implementation steps (do not reorder)

1. [02.01 Categories](./02.01-categories.md) (M): Let administrators define categories (Mathematics, Accounting, Technology, AI, Sciences, Languages and more) and assign several to a course or path.
2. [02.02 Classes and intakes](./02.02-classes-and-intakes.md) (L): A class is one run of exactly one course or one path, optionally inside an intake, with its own staff, dates and members.
3. [02.03 Class enrollment and class representatives](./02.03-class-enrollment-and-class-representatives.md) (L): Enrol students into classes (by staff, join code or self-enrolment), track their status, and appoint class representatives.
4. [02.04 Rules and settings](./02.04-rules-and-settings.md) (L): One settings engine: institute defaults, overridden by course or path, overridden by class, copied onto each enrollment.
5. [02.05 Admission approval](./02.05-admission-approval.md) (M): Let the institute require approval before a new person gets access, replacing the old waiting room.

## Edge cases

| Case | Required handling | Test | Step |
|---|---|---|---|
| Duplicate name differing only by case or spaces | rejected with a message | `category_name_is_unique_ignoring_case` | 02.01 |
| Category in use is deleted | archive instead; assignments stay but it is hidden from filters | `used_category_archives` | 02.01 |
| Author without admin rights creates one | 403 | `only_admin_manages_categories` | 02.01 |
| Filter by two categories | courses matching either | `filter_matches_any_selected` | 02.01 |
| Private course in a filtered list | never shown to people without access | `filter_respects_course_access` | 02.01 |
| Both or neither of course and path | rejected by the database and the service | `class_targets_exactly_one_thing` | 02.02 |
| Course deleted while a class exists | deletion refused with the class names | `course_with_classes_cannot_be_deleted` | 02.02 |
| End date before start date | rejected | `class_dates_are_ordered` | 02.02 |
| Illegal status change | rejected | `status_moves_follow_the_table` | 02.02 |
| Group edited directly under user groups | class groups are read-only there | `class_group_is_managed_by_the_class` | 02.02 |
| Already enrolled | no duplicate; return the existing record | `enroll_is_idempotent` | 02.03 |
| Class full | refused, with waiting list not offered | `capacity_is_enforced_under_concurrency` | 02.03 |
| Outside enrollment window | self-enrolment refused, staff allowed | `window_applies_to_self_enrolment_only` | 02.03 |
| Same student in two classes of one course | allowed; progress is shared, rules are per class | `student_can_join_two_classes` | 02.03 |
| Representative withdrawn | representative role removed | `withdrawal_removes_rep_role` | 02.03 |
| Value unset at every layer | documented default | `defaults_fill_missing_values` | 02.04 |
| Instructor edits an admin-only group | 403 | `admin_only_groups_are_protected` | 02.04 |
| Rules change mid-class | current students keep their snapshot | `snapshot_does_not_change_silently` | 02.04 |
| Apply to current students | snapshots replaced and recorded with who and when | `apply_to_current_is_recorded` | 02.04 |
| Impossible value (attendance above 100, negative penalty) | rejected | `rules_reject_out_of_range` | 02.04 |
| Pending person calls any organisation API | 403 | `pending_user_has_no_access` | 02.05 |
| Approved twice concurrently | one membership | `approval_is_idempotent` | 02.05 |
| Invitation holder in approval mode | joins directly | `invitation_skips_approval` | 02.05 |
| Rejected person registers again | can request again; history kept | `rejected_user_can_reapply` | 02.05 |
| Mode switched from approval to open with requests waiting | they stay pending until decided | `mode_change_keeps_pending` | 02.05 |

## Required tests

**02.01**

- `category_name_is_unique_ignoring_case`: Duplicate name differing only by case or spaces
- `used_category_archives`: Category in use is deleted
- `only_admin_manages_categories`: Author without admin rights creates one
- `filter_matches_any_selected`: Filter by two categories
- `filter_respects_course_access`: Private course in a filtered list

**02.02**

- `class_targets_exactly_one_thing`: Both or neither of course and path
- `course_with_classes_cannot_be_deleted`: Course deleted while a class exists
- `class_dates_are_ordered`: End date before start date
- `status_moves_follow_the_table`: Illegal status change
- `class_group_is_managed_by_the_class`: Group edited directly under user groups

**02.03**

- `enroll_is_idempotent`: Already enrolled
- `capacity_is_enforced_under_concurrency`: Class full
- `window_applies_to_self_enrolment_only`: Outside enrollment window
- `student_can_join_two_classes`: Same student in two classes of one course
- `withdrawal_removes_rep_role`: Representative withdrawn

**02.04**

- Table-driven unit tests for `resolve_settings` covering all three layers
- `defaults_fill_missing_values`: Value unset at every layer
- `admin_only_groups_are_protected`: Instructor edits an admin-only group
- `snapshot_does_not_change_silently`: Rules change mid-class
- `apply_to_current_is_recorded`: Apply to current students
- `rules_reject_out_of_range`: Impossible value (attendance above 100, negative penalty)

**02.05**

- `pending_user_has_no_access`: Pending person calls any organisation API
- `approval_is_idempotent`: Approved twice concurrently
- `invitation_skips_approval`: Invitation holder in approval mode
- `rejected_user_can_reapply`: Rejected person registers again
- `mode_change_keeps_pending`: Mode switched from approval to open with requests waiting


## Phase rules

- Reuse user groups for membership; never create a second membership system.
- No timetable or attendance yet.
- Every new endpoint has unauthenticated and wrong-organisation tests.

## Definition of done

- [ ] Categories, classes, enrollment, rules and approval work on the preview deployment
- [ ] Migrations apply to empty and current databases
- [ ] All tests green
