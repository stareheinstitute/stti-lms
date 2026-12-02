# Phase 08: Move the old data

> **Work slowly.** Irreversible records and real accounts. Back up first, rehearse until clean, and stop at any mismatch.

## Objective

Move accounts, courses, work, grades, attendance and tickets from the old system into the new one, proven on the anonymised copy before touching real data.

## Read first

- [Phase 07 overview](../phase-07-insight/overview.md)
- `STTI Hub/stti-hub/docs/runbooks/backup-restore.md`
- [data-model.md](../data-model.md) migration mapping
- Phase 02 to 07 overviews

## Deliverables

| Path | Purpose | Step |
|---|---|---|
| `apps/api/scripts/migrate_old_hub/` | readers, mappers, writer, report | 08.01 |
| `apps/api/src/db/migration_map.py` | `(source_table, source_id) -> new id` | 08.01 |
| `apps/api/scripts/migrate_old_hub/reconcile.py` | comparisons | 08.02 |
| `docs/migration-runbook.md` | exact commands | 08.02 |
| `docs/migration-runbook.md` | cutover and rollback | 08.03 |
| `apps/api/scripts/migrate_old_hub/invite.py` | password set-up emails in batches | 08.03 |

## Implementation steps (do not reorder)

1. [08.01 Mapping and dry run](./08.01-mapping-and-dry-run.md) (L): A migration tool that reads the old database and reports exactly what it would create.
2. [08.02 Rehearsal and reconciliation](./08.02-rehearsal-and-reconciliation.md) (L): Run the full migration into a fresh database and prove the numbers match.
3. [08.03 Cutover and passwords](./08.03-cutover-and-passwords.md) (M): Migrate the real data once, invite people to set passwords, and make the old system read-only.

## Edge cases

| Case | Required handling | Test | Step |
|---|---|---|---|
| A column with no mapping decision | stop and name it | `unmapped_column_stops_the_run` | 08.01 |
| Seeded login without a profile (30 exist) | skipped and listed | `profileless_logins_are_skipped` | 08.01 |
| Duplicate email ignoring case | stop and list | `duplicate_emails_are_reported` | 08.01 |
| Orphaned submission or record | skipped with reason | `orphans_are_reported` | 08.01 |
| Several attendance rows for one student and date | one record by documented priority | `duplicate_attendance_is_resolved` | 08.01 |
| Source equals destination | refuse | `migration_refuses_same_database` | 08.01 |
| Run interrupted halfway | rerun completes without duplicates | `migration_resumes_cleanly` | 08.02 |
| Second run | no new rows | `migration_is_idempotent` | 08.02 |
| Grade total differs | reconciliation fails and names the student | `reconcile_detects_grade_mismatch` | 08.02 |
| Time zone of attendance dates | same calendar day | `attendance_dates_do_not_shift` | 08.02 |
| More than 100 people in a day | batch across days | `invitations_respect_daily_limit` | 08.03 |
| Link expired | self-service request works | `expired_link_can_be_requested_again` | 08.03 |
| Reconciliation fails on the day | roll back, do not patch live | `cutover_rolls_back_on_mismatch` | 08.03 |
| Bounced address | listed for staff | `bounces_are_listed` | 08.03 |

## Required tests

**08.01**

- `unmapped_column_stops_the_run`: A column with no mapping decision
- `profileless_logins_are_skipped`: Seeded login without a profile (30 exist)
- `duplicate_emails_are_reported`: Duplicate email ignoring case
- `orphans_are_reported`: Orphaned submission or record
- `duplicate_attendance_is_resolved`: Several attendance rows for one student and date
- `migration_refuses_same_database`: Source equals destination

**08.02**

- `migration_resumes_cleanly`: Run interrupted halfway
- `migration_is_idempotent`: Second run
- `reconcile_detects_grade_mismatch`: Grade total differs
- `attendance_dates_do_not_shift`: Time zone of attendance dates

**08.03**

- `invitations_respect_daily_limit`: More than 100 people in a day
- `expired_link_can_be_requested_again`: Link expired
- `cutover_rolls_back_on_mismatch`: Reconciliation fails on the day
- `bounces_are_listed`: Bounced address


## Phase rules

- Read-only on the source, always.
- Never rehearse with real data; use the anonymised copy and a scratch database.
- No manual edits to migrated rows: fix the mapper and rerun.

## Definition of done

- [ ] Real data migrated and reconciled with the owner's sign-off
- [ ] All tests green
