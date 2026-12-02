# Phase 00: A clean, testable, version-controlled base

## Objective

Finish removing code for features that do not exist, remove sales features, and give every later phase version control, a green test baseline and CI. No new features.

## Read first

- [decisions.md](../decisions.md)
- `apps/web/tests/removed-features.test.mjs` (what stage 1 of the removal already did)

## Deliverables

| Path | Purpose | Step |
|---|---|---|
| `.gitignore` | ignore env files, `.remember`, build output, `sttihub-dev` data | 00.01 |
| `apps/web/**` (files importing `@ee/`) | remove imports and the branches that used them | 00.02 |
| `apps/web/ee-stub/` | delete | 00.02 |
| `apps/web/next.config.js` | remove the `@ee/*` alias | 00.02 |
| `apps/web/tsconfig.json` | remove the alias | 00.02 |
| `apps/api/src/core/ee_hooks.py` | delete | 00.03 |
| `apps/api/src/services/audit/org_log.py` | becomes the home of `record_event` (a no-op until phase 07) | 00.03 |
| `apps/api/src/core/deployment_mode.py` | one mode; delete `EE_ONLY_FEATURES` | 00.03 |
| `apps/api/src/router.py`, `app.py`, `cli.py`, `config/config.py` | remove registration hooks | 00.03 |
| `apps/web/app/(hub)/`, `apps/web/app/payments` | delete | 00.04 |
| `apps/web/components/Dashboard/Shared/PlanRestricted/` | delete | 00.04 |
| `apps/api/src/services/plans/`, `services/packs/`, `services/marketing/` | delete | 00.04 |
| `apps/api/migrations/versions/<new>_drop_sales_tables.py` | drop unused tables | 00.04 |
| `.github/workflows/ci.yml` | type check, web tests, backend tests with Postgres and Redis, build | 00.05 |
| `apps/web/tests/*` | fix path separator, line ending and `python3` assumptions | 00.05 |

## Implementation steps (do not reorder)

1. [00.01 Close the old system and start version control](./00.01-close-the-old-system-and-start-version-control.md) (S): Protect the live old system, which still has open access holes, and put this app under git so every later change can be reviewed and undone.
2. [00.02 Remove website references to missing modules](./00.02-remove-website-references-to-missing-modules.md) (L): Delete the 63 modules that exist only as placeholders: remove their imports and usages from the 69 website files that reference them, then delete `ee-stub` and the `@ee/*` alias. Include the leftover pages `dash/customers`, `dash/plays`, `(withmenu)/play`, `(withmenu)/plays` and `(withmenu)/copilot` after confirming each only renders a placeholder.
3. [00.03 Remove backend references to the missing package](./00.03-remove-backend-references-to-the-missing-package.md) (L): Replace `src/core/ee_hooks.py` (83 files refer to it or import the absent `ee` package) with the behaviour it already has without that package, keeping every audit emit point for phase 07.
4. [00.04 Remove sales and multi-organisation features](./00.04-remove-sales-and-multi-organisation-features.md) (L): Delete billing, plans, trials, credit packs, upgrade screens, the multi-organisation hub, marketing sync and lifecycle sales emails. The app serves one institute.
5. [00.05 Green test baseline and CI](./00.05-green-test-baseline-and-ci.md) (M): Make the whole suite pass, fix the failures caused by Windows, and run everything automatically on each change.

## Edge cases

| Case | Required handling | Test | Step |
|---|---|---|---|
| An env file is staged | stop, unstage, extend `.gitignore` | `no_env_file_is_tracked` | 00.01 |
| Old system left exposed | record the owner's explicit decision; raise it again at each phase end until closed | `old_system_decision_recorded` | 00.01 |
| Large binary or database folder staged | keep out of git | `no_data_directory_is_tracked` | 00.01 |
| A placeholder returned a value that logic depends on (for example `available: false`) | replace the call with that constant and simplify the branch | `stub_constants_inlined_without_behaviour_change` | 00.02 |
| A parallel route slot (`@seo`) loses its sibling page | delete both; Next.js refuses to start otherwise | `every_seo_page_has_a_page` | 00.02 |
| A saved activity of a removed type | render 'This content is not available' | `removed_activity_type_renders_notice` | 00.02 |
| Tests that only covered a removed module | delete the test with the module | `no_test_imports_a_missing_file` | 00.02 |
| A hook guarded a security check | keep the stricter (current) result; list each such case in `overview.md` | `security_checks_unchanged_after_hook_removal` | 00.03 |
| A call passed through to audit | stays as `record_event` | `audit_emit_points_are_preserved` | 00.03 |
| Tests patching removed hooks | rewrite against the new function or delete with the feature | `no_test_patches_a_missing_module` | 00.03 |
| A plan limit was the only thing capping something (members, storage, AI use) | replace with an explicit institute setting or state there is no cap | `limits_still_enforced_where_needed` | 00.04 |
| A model imported by a kept service | keep until the service no longer needs it | `app_imports_without_removed_models` | 00.04 |
| Migration run on a database holding rows in a dropped table | migration refuses unless the tables are empty | `drop_migration_refuses_non_empty_tables` | 00.04 |
| A test is flaky (`test_scheduler_start_stop` failed once in a combined run) | find the shared state; do not retry it away | `scheduler_test_is_order_independent` | 00.05 |
| CI has no secrets | tests use only generated test values | `ci_needs_no_secret` | 00.05 |
| Lockfile changed by the rename | regenerate with `scripts/lockfiles.sh` and commit | `lockfiles_are_current` | 00.05 |

## Required tests

**00.01**

- `apps/web/tests/repository.test.mjs`: runs `git ls-files` and fails on any `.env`, `pgdata`, `.dump` or `.gpg` path
- `no_env_file_is_tracked`: An env file is staged
- `old_system_decision_recorded`: Old system left exposed
- `no_data_directory_is_tracked`: Large binary or database folder staged

**00.02**

- Extend `apps/web/tests/removed-features.test.mjs`: no source file contains `@ee/`; `ee-stub` does not exist
- `stub_constants_inlined_without_behaviour_change`: A placeholder returned a value that logic depends on (for example `available: false`)
- `every_seo_page_has_a_page`: A parallel route slot (`@seo`) loses its sibling page
- `removed_activity_type_renders_notice`: A saved activity of a removed type
- `no_test_imports_a_missing_file`: Tests that only covered a removed module

**00.03**

- `src/tests/core/test_no_missing_package.py`: no source file imports `ee.` or `ee_hooks`
- A count test: the number of `record_event` call sites equals the number of former `audit_event` call sites recorded in the step notes
- `security_checks_unchanged_after_hook_removal`: A hook guarded a security check
- `audit_emit_points_are_preserved`: A call passed through to audit
- `no_test_patches_a_missing_module`: Tests patching removed hooks

**00.04**

- `apps/web/tests/removed-sales.test.mjs`: no upgrade or plan component remains
- `src/tests/core/test_migrations.py`: new head applies to an empty and to a current database
- `limits_still_enforced_where_needed`: A plan limit was the only thing capping something (members, storage, AI use)
- `app_imports_without_removed_models`: A model imported by a kept service
- `drop_migration_refuses_non_empty_tables`: Migration run on a database holding rows in a dropped table

**00.05**

- `scheduler_test_is_order_independent`: A test is flaky (`test_scheduler_start_stop` failed once in a combined run)
- `ci_needs_no_secret`: CI has no secrets
- `lockfiles_are_current`: Lockfile changed by the rename


## Phase rules

- No new features.
- Removal is behaviour-preserving for everything that stays.
- One feature per commit; refactors never mixed with features.

## Definition of done

- [ ] Type check, web tests and backend tests all green in CI
- [ ] No source file refers to the missing package or the removed sales features
- [ ] The app starts and `smoke_test.py` passes
- [ ] Owner decision about the old system recorded
