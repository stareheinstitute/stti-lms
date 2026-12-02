# Phase 09: Hardening and launch

## Objective

Prove the whole system, within free limits and recoverable, meet the licence duties, and switch the institute over.

## Read first

- [Phase 08 overview](../phase-08-migration/overview.md)
- Every earlier overview
- [decisions.md](../decisions.md) open items

## Deliverables

| Path | Purpose | Step |
|---|---|---|
| `apps/e2e/features/stti/` | Playwright journeys | 09.01 |
| `docs/security-report.md` | findings and fixes | 09.02 |
| `apps/api/src/tests/security/test_new_routes_access.py` | access matrix | 09.02 |
| `scripts/usage_probe.py` | rerun at launch volume | 09.03 |
| `scripts/backup.sh` and a weekly workflow | encrypted database backup | 09.03 |
| `docs/runbooks/operations.md` | alerts, restore, incident steps | 09.03 |
| `scripts/move-database.sh` | dump, restore, verify | 09.04 |
| `docs/runbooks/release.md` | the move and its rollback | 09.04 |
| `LICENSE` | licence text, unless the owner holds a written exception | 09.05 |
| `apps/web/public/credits.html` | credits and a working source download link | 09.05 |
| `docs/runbooks/release.md` | deploy, migrate, verify, roll back | 09.05 |

## Implementation steps (do not reorder)

1. [09.01 End-to-end journeys](./09.01-end-to-end-journeys.md) (L): Automate the main journeys.
2. [09.02 Security and privacy review](./09.02-security-and-privacy-review.md) (L): Audit access control, secrets, uploads, AI data flow and the tick endpoint; write the report.
3. [09.03 Performance, limits and operations](./09.03-performance-limits-and-operations.md) (M): Prove capacity, set alerts and backups.
4. [09.04 Move the database to the production project](./09.04-move-the-database-to-the-production-project.md) (M): Move the new app's database from `stti-hub-test` to the production Supabase project, next to the old system, without touching the old tables.
5. [09.05 Licence gate and launch](./09.05-licence-gate-and-launch.md) (M): Meet the licence duties, write the release steps, and switch over.

## Edge cases

| Case | Required handling | Test | Step |
|---|---|---|---|
| Provider unavailable in CI | stubbed at the interface | `journeys_run_without_external_accounts` | 09.01 |
| Flaky wait | wait on visible state, no sleeps | `journeys_pass_ten_times` | 09.01 |
| Phone viewport | student journeys pass | `mobile_journeys_pass` | 09.01 |
| Endpoint missing from the matrix | test fails | `every_new_route_is_in_the_matrix` | 09.02 |
| Student data to another organisation or class | denied | `no_cross_scope_access` | 09.02 |
| Test credentials left in production | removed | `no_default_accounts_in_production` | 09.02 |
| Database project paused for inactivity | tick traffic keeps it active; alert if ticks stop | `missing_ticks_raise_alert` | 09.03 |
| Backup cannot be restored | launch blocked | `restore_drill_passes` | 09.03 |
| A limit nears 70% | owner notified | `usage_alert_fires` | 09.03 |
| A write happens during the dump | maintenance mode blocks writes; the dump is taken after it is on | `no_writes_during_move` | 09.04 |
| Row counts differ after restore | stop; keep using the test project | `move_stops_on_count_mismatch` | 09.04 |
| Restore touches the old tables | impossible: the role has no access to `public`; verified by counts | `old_tables_unchanged_by_move` | 09.04 |
| Sequences restart at one | reset to the maximum used value | `sequences_continue_after_move` | 09.04 |
| Move fails after the switch | switch the setting back; no data was removed from the test project | `move_can_be_rolled_back` | 09.04 |
| Free database size | restored size plus the old system stays under 500 MB or the move is refused | `move_checks_free_size` | 09.04 |
| No source link and no written exception | launch blocked | `credits_page_offers_a_working_source_link` | 09.05 |
| Migration succeeds but deploy fails | redeploy previous version; migrations are backward compatible for one release | `previous_release_runs_on_new_schema` | 09.05 |
| Old links to the previous system | redirect page explains the move | `old_address_points_to_new` | 09.05 |

## Required tests

**09.01**

- `journeys_run_without_external_accounts`: Provider unavailable in CI
- `journeys_pass_ten_times`: Flaky wait
- `mobile_journeys_pass`: Phone viewport

**09.02**

- `every_new_route_is_in_the_matrix`: Endpoint missing from the matrix
- `no_cross_scope_access`: Student data to another organisation or class
- `no_default_accounts_in_production`: Test credentials left in production

**09.03**

- `missing_ticks_raise_alert`: Database project paused for inactivity
- `restore_drill_passes`: Backup cannot be restored
- `usage_alert_fires`: A limit nears 70%

**09.04**

- `no_writes_during_move`: A write happens during the dump
- `move_stops_on_count_mismatch`: Row counts differ after restore
- `old_tables_unchanged_by_move`: Restore touches the old tables
- `sequences_continue_after_move`: Sequences restart at one
- `move_can_be_rolled_back`: Move fails after the switch
- `move_checks_free_size`: Free database size

**09.05**

- `credits_page_offers_a_working_source_link`: No source link and no written exception
- `previous_release_runs_on_new_schema`: Migration succeeds but deploy fails
- `old_address_points_to_new`: Old links to the previous system


## Phase rules

- No new features.
- A failed gate stops the launch.

## Definition of done

- [ ] Journeys, security report, restore drill, the database move and all sign-off gates complete
- [ ] Live site in use
