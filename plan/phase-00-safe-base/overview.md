# Phase 00 overview (completed by the implementing agent)

Fill this in after the Definition of Done is met. Every section is mandatory; write "None" rather than leaving one blank. The phase is not done while this is empty.

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 00.01 Close the old system and start version control | Done | 2026-12-02 | Git started on `main`, repository test added. Owner decided on 2026-12-02 to fix the old live system; the hotfix was applied (see design decisions). |
| 00.02 Remove website references to missing modules | Done | 2026-12-02 | No website file refers to `@ee/`; the placeholder folder is gone. Type check clean; no web test fails that did not already fail on the untouched copy; smoke test 14/14; screenshots show no page errors. |
| 00.03 Remove backend references to the missing package | Done | 2026-12-02 | `ee_hooks` and every `ee` import are gone; the app imports cleanly. Full backend suite: 132 failed, 12496 passed, 45 skipped (13 min with 4 workers); the 129 baseline failures are unchanged and the 4 new ones were fixed afterwards. Guard tests in `src/tests/core/test_enterprise_package_removal.py`. |
| 00.04 Remove sales and multi-organisation features | In progress | 2026-12-05 | Inventory written below. Removed: the Loops marketing sync (backend and website); website billing, hub and plan usage screens (step 2); plan badges, upgrade prompts and plan helpers (step 3); backend trials, downgrades, packs and billing emails (step 4). |
| 00.05 Green test baseline and CI | In progress | 2026-12-04 | Backend part started early (see below). Website tests and CI not started. |

## What was built

_Path, purpose, anything non-obvious._

## 00.04 inventory (taken 2026-12-04, before deleting)

Plan limits only apply when the configuration says `saas`. This app runs the other mode, where member, course, storage and AI credit limits are already off, so removing them changes nothing: **there is no plan cap**. What still limits use: rate limits, upload size limits, the on/off switch per feature, and the demo organisation's AI cap. AI use is counted but not capped.

Order of removal, one commit each:

1. Marketing sync (Loops): backend `services/marketing`, website `services/emails/loops.ts`, `api/loops`. **Done.**
2. Website billing: `app/(hub)`, `app/home`, `app/api/billing`, `services/billing`, `components/Billing`, `PlanPicker`, the plan usage screen, the unused org-creation helpers and the `stripe` dependency. `/home` and signed-in `/login` now lead to `/`. **Done.** `lib/payments` stays: landing pages use it. Upgrade states in `FeatureGate`, the sidebar's trial, plan and organisation-switcher blocks and the 'OSS' label went with it. Left for step 3: `getUpgradeUrl` and its callers, `getPlanPicker`, `managesAnyOrgFromSession`.
3. Website plan screens: `services/plans`, `services/packs`, `usePlan`, `PlanRestricted`, `useOrgTrial`. **Done 2026-12-05.** What survives is `services/features/availability.ts`, the list of features whose code is not in the app. A gate now answers 'unavailable' or 'disabled' only. The provisioning tab (it led to no page) is gone; the audit log tab is hidden until phase 07 removes `audit_logs` from that list and from the API's. Unused plan wording is still in the locale files.
4. Backend trials, downgrades and packs. **Done 2026-12-05.** Removed `services/plans`, `services/packs`, the plan, pack, plan-overview and cloud-internal routers, the plan picker and organisations-hub endpoints, the free-organisation cap, the trial scheduler and startup pack reconciliation, billing and plan emails, and the models `org_trial`, `org_downgrade` and `orgpack` (their tables go in step 7). Left for step 5: purchased AI credit balances, `plan_history`, the plan checks. Left over: `components/Onboarding/PendingInvites.tsx` lost its only caller when the hub went in step 2; the `/onboarding/invites` endpoints remain.
5. Backend limits: `security/features_utils/{plans,plan_check,usage,active_users}.py` (about 40 importers of `usage`, 28 of `plans`, 21 of `plan_check`), keeping the on/off switches, the unavailable-feature refusals and AI usage counting. **Done 2026-12-05.** `plans`, `plan_check`, the usage and plan-history services, the account-age rule and the `billing_usage` and `organization_plan_history` models are gone; so are seat and capacity wording on screens and the plan notification types. What caps use now: the institute's monthly AI credit cap, the demo visitor cap, rate and upload limits. Members, courses, admins and storage have no cap (`limits_still_enforced_where_needed`).
6. Multi-organisation: the `saas` mode (about 60 backend files mention it), `custom_domains`, subdomain resolution in `proxy.ts` and `orgResolution.ts`, the 'OSS' sidebar label.
7. Last, the drop migration for `usageevent`, `org_trial`, `org_downgrade`, `organization_plan_history`, `orgpack`, `customdomain`; it refuses non-empty tables.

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
- ____

## Deviations from requirements

____

## Issues and fixes

____

## Tests written

____

## How to run automated tests

```bash
# exact commands and prerequisites
```

## How to verify this phase by hand

1. Run `git status` and confirm no secrets are listed. Result: ____
2. Start with `sttihub-dev/start.ps1`; run `smoke_test.py` and `screenshots.mjs`. Result: ____
3. Sign in, create a course, enrol a second user. Result: ____
4. Open Organization settings and Developers; nothing mentions plans. Result: ____
5. Anything else you did: ____

## Known debt

Recorded during 00.02 (fill in file:line when the phase closes):

- `PEOPLE_DATA_OFF` constant in the members list: per-person data is hidden until phase 08 rebuilds analytics.
- Empty badge lists in the certificates tab and profile builder: remove when certificates are rebuilt (phase 07).
- Landing-page builder blocks for live sessions and pricing offers return nothing; remove or replace in phase 05.
- Translations for removed features remain in 22 locale files.
- Payment query keys remain in the shared query helpers.
- Playground, board and live-session names remain in AI tool discovery, fetch and library mappings (`services/ai/tools/discovery.py`, `fetch.py`, `library.py`): harmless dead mappings to remove with the rebuilt features.
- Multi-organisation code remains in `proxy.ts` and `orgResolution.ts` until 00.04.

## Handoff notes for phase 01

____
