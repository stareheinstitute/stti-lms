# Phase 00 overview (completed by the implementing agent)

Fill this in after the Definition of Done is met. Every section is mandatory; write "None" rather than leaving one blank. The phase is not done while this is empty.

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 00.01 Close the old system and start version control | Done except the owner's decision | 2026-12-02 | Git started on `main`, repository test added. The decision to fix or pause the old live system is still open. |
| 00.02 Remove website references to missing modules | Done | 2026-12-02 | No website file refers to `@ee/`; the placeholder folder is gone. Type check clean; no web test fails that did not already fail on the untouched copy; smoke test 14/14; screenshots show no page errors. |
| 00.03 Remove backend references to the missing package | Done | 2026-12-02 | `ee_hooks` and every `ee` import are gone; the app imports cleanly. Full backend suite: 132 failed, 12496 passed, 45 skipped (13 min with 4 workers); the 129 baseline failures are unchanged and the 4 new ones were fixed afterwards. Guard tests in `src/tests/core/test_enterprise_package_removal.py`. |
| 00.04 Remove sales and multi-organisation features | Not started |  |  |
| 00.05 Green test baseline and CI | Not started |  |  |

## What was built

_Path, purpose, anything non-obvious._

## Design decisions and rationale

- The owner's decision on the old system: ____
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
