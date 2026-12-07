# Phase 00 overview (completed by the implementing agent)

Fill this in after the Definition of Done is met. Every section is mandatory; write "None" rather than leaving one blank. The phase is not done while this is empty.

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 00.01 Close the old system and start version control | Done | 2026-12-02 | Git started on `main`, repository test added. Owner decided on 2026-12-02 to fix the old live system; the hotfix was applied (see design decisions). |
| 00.02 Remove website references to missing modules | Done | 2026-12-02 | No website file refers to `@ee/`; the placeholder folder is gone. Type check clean; no web test fails that did not already fail on the untouched copy; smoke test 14/14; screenshots show no page errors. |
| 00.03 Remove backend references to the missing package | Done | 2026-12-02 | `ee_hooks` and every `ee` import are gone; the app imports cleanly. Full backend suite: 132 failed, 12496 passed, 45 skipped (13 min with 4 workers); the 129 baseline failures are unchanged and the 4 new ones were fixed afterwards. Guard tests in `src/tests/core/test_enterprise_package_removal.py`. |
| 00.04 Remove sales and multi-organisation features | Done | 2026-12-07 | Seven removal commits, listed in the inventory below; the drop migration refuses non-empty tables. |
| 00.05 Green test baseline and CI | Done | 2026-12-07 | All four CI jobs green on `abca7c2`: website 2052 passed, 0 failed, 0 skipped; backend 11,400 passed, 40 skipped with a stated reason, in 415 s with 4 workers; PostgreSQL step 21 passed, 1 skipped (`psycopg only`). |

## What was built

| Path | Purpose |
|---|---|
| `.github/workflows/ci.yml` | Four jobs: website types and tests; website production build; backend tests with PostgreSQL; lockfiles. No repository secret. |
| `apps/api/migrations/versions/r0s1a2l3e4s5_drop_sales_tables.py` | Drops the seven tables with no model left. Refuses if any holds rows. |
| `apps/web/services/features/availability.ts` | The one website list of features whose code is not in the app. Mirrors `UNAVAILABLE_FEATURES` in `apps/api/src/core/deployment_mode.py`. |
| `apps/web/components/Objects/Activities/Unavailable/UnavailableActivity.tsx` | Notice shown for a lesson type the app cannot run. |
| `apps/web/proxy.ts`, `apps/web/services/org/orgResolution.ts` | Serve the one institute whatever host the request names. |

The rest of the phase is removal; see the inventory.

## 00.04 inventory (taken 2026-12-04, before deleting)

Plan limits only apply when the configuration says `saas`. This app runs the other mode, where member, course, storage and AI credit limits are already off, so removing them changes nothing: **there is no plan cap**. What still limits use: rate limits, upload size limits, the on/off switch per feature, and the demo organisation's AI cap. AI use is counted but not capped.

Order of removal, one commit each:

1. Marketing sync (Loops): backend `services/marketing`, website `services/emails/loops.ts`, `api/loops`. **Done.**
2. Website billing: `app/(hub)`, `app/home`, `app/api/billing`, `services/billing`, `components/Billing`, `PlanPicker`, the plan usage screen, the unused org-creation helpers and the `stripe` dependency. `/home` and signed-in `/login` now lead to `/`. **Done.** `lib/payments` stays: landing pages use it. Upgrade states in `FeatureGate`, the sidebar's trial, plan and organisation-switcher blocks and the 'OSS' label went with it. Left for step 3: `getUpgradeUrl` and its callers, `getPlanPicker`, `managesAnyOrgFromSession`.
3. Website plan screens: `services/plans`, `services/packs`, `usePlan`, `PlanRestricted`, `useOrgTrial`. **Done 2026-12-05.** What survives is `services/features/availability.ts`, the list of features whose code is not in the app. A gate now answers 'unavailable' or 'disabled' only. The provisioning tab (it led to no page) is gone; the audit log tab is hidden until phase 07 removes `audit_logs` from that list and from the API's. Unused plan wording is still in the locale files.
4. Backend trials, downgrades and packs. **Done 2026-12-05.** Removed `services/plans`, `services/packs`, the plan, pack, plan-overview and cloud-internal routers, the plan picker and organisations-hub endpoints, the free-organisation cap, the trial scheduler and startup pack reconciliation, billing and plan emails, and the models `org_trial`, `org_downgrade` and `orgpack` (their tables go in step 7). Left for step 5: purchased AI credit balances, `plan_history`, the plan checks. Left over: `components/Onboarding/PendingInvites.tsx` lost its only caller when the hub went in step 2; the `/onboarding/invites` endpoints remain.
5. Backend limits: `security/features_utils/{plans,plan_check,usage,active_users}.py` (about 40 importers of `usage`, 28 of `plans`, 21 of `plan_check`), keeping the on/off switches, the unavailable-feature refusals and AI usage counting. **Done 2026-12-05.** `plans`, `plan_check`, the usage and plan-history services, the account-age rule and the `billing_usage` and `organization_plan_history` models are gone; so are seat and capacity wording on screens and the plan notification types. What caps use now: the institute's monthly AI credit cap, the demo visitor cap, rate and upload limits. Members, courses, admins and storage have no cap (`limits_still_enforced_where_needed`).
6. Multi-organisation: the `saas` mode (about 60 backend files mention it), `custom_domains`, subdomain resolution in `proxy.ts` and `orgResolution.ts`, the 'OSS' sidebar label. **Done 2026-12-07.** Tenancy, hosting mode, custom domains and the cookie domain are gone from the API and the website; a second organisation is refused (403).
7. Last, the drop migration for `usageevent`, `org_trial`, `org_downgrade`, `organization_plan_history`, `orgpack`, `customdomain`; it refuses non-empty tables. **Done 2026-12-07.** `migrations/versions/r0s1a2l3e4s5_drop_sales_tables.py`, which also drops `nudge_send`.

About 123 backend test files and 23 website test files touch these.

## 00.05 backend failures (2026-12-04)

The 129 baseline failures and one error were rerun and sorted by cause.

- Fixed in code: course files were refused on Windows because the content path check returned backslashes; archive imports stopped on a file and folder sharing a name.
- Fixed in tests: UTF-8 reading, a drip window that had expired with the calendar, a scheduler test that relied on a fixed sleep, and two path-separator assumptions.
- Skipped with a reason where the account cannot create symlinks (marker `needs_symlinks`); they run on Linux.
- Windows long-path support was turned on by the owner on 2026-12-04, which cleared the remaining path-length failures. Two more faults showed up then: imported library files got a backslash in their storage key (fixed), and `pytest` without a folder argument could not load the test setup (`testpaths` added).
- Full suite after the fixes: 12,589 passed, 57 skipped, 1 failed in 1107 s with 3 workers. The failure (a search-indexing test that depended on finishing within one second) was fixed and its file passes; the whole suite was not repeated after that.
- Skips: modules absent from this build, no local Ollama, no PostgreSQL test address, and the symlink cases. CI should set the PostgreSQL address; the tests for absent modules should be deleted.

## Design decisions and rationale

- The owner's decision on the old system: fix it (2026-12-02). Hotfix `STTI Hub/stti-hub/supabase/hotfixes/001_lock_open_policies.sql` was tested on the test project (17 database tests, which fail before the fix and pass after), then applied to production on 2026-12-02. Way back: `001_lock_open_policies.rollback.sql`; the 63 policies before the change are in `docs/runbooks/policies-before.md`. It closes attendance (A3), notifications and grading templates (A4), anonymous profile reads (A19), role/status self-promotion (A20), self-created admin profiles (A21) and student score edits (A22). Left open on purpose: signed-in users can still read all profiles (the groups and support pages need it); the 30 seeded logins are not deleted (needs the owner's approval, but they can no longer become admin); a support ticket may still insert a notification addressed to an admin; no database dump was taken because PostgreSQL client tools are not installed here. The old app's support-ticket action should move to the service client when that app is next deployed.
- Security checks that depended on a removed hook: now stricter, never looser. Impersonation tokens are always refused; features without code here (`UNAVAILABLE_FEATURES`) still answer 403; group email and manager digests answer 501; play activities are refused; paywall and lock-by-purchase checks are gone, so nothing can be locked by payment.
- Full backend suite duration and baseline failures: untouched copy 129 failed / 12635 passed / 45 skipped in 4071 s (single worker). After 00.03: 4 workers, 794 s. Baseline failures are Windows symlink/file-response, import hardening, sqlite storage, drip and course-copy tests.
- The app serves one organisation. The first one can be created; any further one is refused.
- Links in emails are built only from the configured hosts, never from the request's host.
- The drop migration checks every table before dropping any, so a refusal changes nothing. It has no downgrade: the code that read those tables is gone.
- CI uses a pgvector PostgreSQL service and no Redis service, because the tests use an in-memory stand-in for Redis. The PostgreSQL driver tests run in their own step, since they empty the database before each test.
- CI installs ffmpeg, as both production images do.

## Deviations from requirements

- Member activity is now always recorded. Before, it depended on the hosting mode.
- The Cloudflare Turnstile check on sign-up and verification now runs whenever its keys are configured.
- The website's disposable-email check was removed. The API has its own, off by default.
- CI has no Redis service (see design decisions).
- The first CI run, on the commit that added CI, was not green. 00.05 asked for green on that commit.
- `smoke_test.py` does not pass in full (13/14), because it still checks a page the owner removed. The phase's definition of done asks for a pass.
- The test file named `test_no_missing_package.py` in 00.03 is `src/tests/core/test_enterprise_package_removal.py`.
- Some required tests carry descriptive names instead of the plan's identifiers (`apps/web/tests/repository.test.mjs`, `removed-features.test.mjs`).
- The 00.01 and 00.02 tests for the old-system decision, the removed-activity notice, inlined placeholder constants and imports of missing files were only written on 2026-12-07, when the phase was closed.
- The notice reads "This kind of lesson is not available.", not the wording in 00.02.

## Issues and fixes

- Windows failures in the baseline: see "00.05 backend failures".
- CI run 1: the type check could not resolve image imports because `next-env.d.ts` is not committed (now generated with `next typegen`); one importer test failed because the runner had no ffmpeg (now installed).
- The local development database held 2 rows in `usageevent` (the old billing counter), so the drop migration refused and the API did not start. The rows were not deleted without the owner's approval; the migration was verified on a copy of the database.
- `sttihub-dev/smoke_test.py` still expects `credits.html`, which the owner removed. The script is outside this repository.

## Tests written

- `apps/web/tests/removed-sales.test.mjs`: no sales, plan, multi-organisation or custom-domain screen or request path remains.
- `apps/web/tests/removed-features.test.mjs`: removed pages stay gone, the removed-activity notice, placeholder constants, no test imports a missing file.
- `apps/web/tests/repository.test.mjs`: no secret or data file is tracked; the old-system decision is on record.
- `apps/api/src/tests/core/test_enterprise_package_removal.py`: no missing-package import or patch; audit emit points kept; security refusals unchanged.
- `apps/api/src/tests/core/test_removed_sales.py`: removed modules and routes stay gone; remaining limits still apply; a second organisation is refused.
- `apps/api/src/tests/core/test_migrations.py` (`TestDropSalesTables`): the new head on an empty and a current database; refusal on non-empty tables.
- `apps/api/src/tests/core/test_ci_workflow.py`: CI needs no secret, checks every lockfile, generates Next.js types and installs ffmpeg.
- `apps/api/src/tests/services/test_notifications.py`: the scheduler test no longer depends on test order.

Tests that only covered enterprise code absent from this repository were deleted.

## How to run automated tests

```bash
# website (Bun, version in .bun-version)
cd apps/web
bun install --frozen-lockfile && (cd ../collab && bun install --frozen-lockfile)
./node_modules/.bin/next typegen
NODE_OPTIONS=--max-old-space-size=6144 ./node_modules/.bin/tsc --noEmit --incremental false -p tsconfig.json
bun run test

# backend (uv; ffmpeg on PATH)
cd apps/api
uv sync --frozen
uv run pytest -q -n 4 -rs

# PostgreSQL driver tests, alone, against a database that may be emptied
TESTING=true STTIHUB_TEST_POSTGRES_URL=postgresql://... uv run pytest -q src/tests/integrations/test_postgres_drivers.py

# lockfiles
scripts/lockfiles.sh --check
```

Skips that remain, each with its reason in the test: no hosted database connection string, no local Ollama, a model price absorbed by the platform, and the PostgreSQL driver tests in the main run (they have their own). On Windows without symlink rights, the symlink cases skip too.

## How to verify this phase by hand

Run on 2026-12-07 against a throwaway copy of the local database.

1. Run `git status` and confirm no secrets are listed. Result: none; `repository.test.mjs` checks tracked files.
2. Start with `sttihub-dev/start.ps1`; run `smoke_test.py` and `screenshots.mjs`. Result: smoke test 13/14, the one failure being the removed `credits.html`; every screenshot page loaded with no page errors.
3. Sign in, create a course, enrol a second user. Result: done through the API (not by clicking through the screens): course created and published, second user signed up and enrolled, a second organisation refused with 403.
4. Open Organization settings and Developers; nothing mentions plans. Result: no plan, upgrade or licence wording; Developers shows four steps and no Domains.
5. Anything else you did: the drop migration ran on real PostgreSQL (`x4p1a2s3t4m5 -> r0s1a2l3e4s5`).

## Known debt

From 00.02:

- `PEOPLE_DATA_OFF`, `apps/web/components/Dashboard/Pages/Users/OrgUsers/OrgUsers.tsx:115`: per-person data is hidden until phase 08 rebuilds analytics.
- Empty badge lists in the certificates tab and profile builder: remove when certificates are rebuilt (phase 07).
- Landing-page builder blocks for live sessions and pricing offers return nothing, and the pricing block keeps default content: phase 05.
- Translations for removed features remain in the locale files (including the `billing`, `upgrade_modal` and most of the `backoffice` namespaces).
- Payment query keys remain in the shared query helpers.
- Playground, board and live-session names remain in `apps/api/src/services/ai/tools/discovery.py`, `fetch.py`, `library.py`.

From 00.04:

- `getDeploymentMode` (`apps/web/services/config/config.ts:268`) always answers `'oss'` but still guards hosted-only screens (view-as, audit log, product signals, some AI switches). Remove it with those branches.
- `getUriWithOrg` (`config.ts:208`) ignores its organisation argument.
- Multi-domain sign-in leftovers: `isCustomDomain` in `components/Contexts/AuthContext.tsx:165`, `isOnCustomDomain` (`config.ts:139`, also used by `lib/auth/oauthCookiesClient.ts` and `services/media/media.ts`), `returnOrigin` in `app/api/auth/google/authorize/route.ts`, and domain-scoped cookie clearing in the auth route.
- Unused parameters: `get_org_signup_base_url`, `tool_available`, `_org_may_host_scorm`, `resolve_model_for_org`.
- The localhost origin always passes CORS and CSRF checks: review before going live (phase 01).
- The backoffice console routes remain and always refuse.
- Learner insights stay gated by `analytics_advanced` (`services/ai/tools/learners.py:934`).
- Organisation configuration still stores `plan`.
- Unsubscribe and reply-to email support is unused; `EmailPreference.lifecycle_opt_out` is never set.
- `components/Security/EERequiredScreen.tsx` and `components/Onboarding/PendingInvites.tsx` have no caller; the `/onboarding/invites` endpoints remain.
- Wording and comments about limits remain (`dashboard.users.dash.signups.limit_reached`, a comment in the feature metadata).
- Course and assignment paths no longer answer 404 when the organisation configuration is missing.
- A test of the generic-header pipeline was removed with the custom-domain code.

## Handoff notes for phase 01

- Any database with rows in `usageevent`, `org_trial`, `org_downgrade`, `organization_plan_history`, `orgpack`, `customdomain` or `nudge_send` will stop the API at startup until the rows are exported or deleted. Deployed schemas were not checked.
- The local development database is in that state (2 rows in `usageevent`) until the owner decides.
- Set the real hosts in the API configuration before sending email: links are built only from them.
- If Turnstile keys are set, the check is enforced.
- Old system: the 30 seeded logins are still there (deleting them needs the owner's approval).
