# Phase 06 overview

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 06.01 Rules evaluator | Done | 2027-01-01 | `services/rules/graduation.py`, pure, 16 tests |
| 06.02 Student checklist and staff overview | Done (not clicked through) | 2027-01-01 | API, `/graduation` page, Graduation tab on the class page |
| 06.03 Issue certificates from rules | Done (not clicked through) | 2027-01-01 | One issuance path, soft revocation, exceptions, events and sweep |

Not migrated on the hosted database, not pushed. Branch `phase-06-graduation`, uncommitted at the time of writing.

## What was built

- `services/rules/graduation.py`: `evaluate(rules, evidence) -> Checklist`. Rules that cannot apply count as met and warn staff; rules that lack a number are not met; thresholds are inclusive (attendance is an exact fraction).
- `services/classes/completion.py`: batched evidence (`evidence_for`, `checklists_for`: a fixed number of queries per class), `issue_if_graduated`, `graduate_class`, `issue_now`, `sweep`, `queue_class_check`. The only code that certifies because of class rules.
- `services/classes/graduation_views.py`: a student's checklist (own only) and the staff overview (paged).
- `services/classes/graduation_overrides.py` and table `graduation_override`: graduation exceptions (see decisions).
- `routers/graduation.py` at `/graduation`.
- Certificates: `certificateuser` gained `class_enrollment_id`, `rules_snapshot`, `issued_by_exception`, `revoked_at`, `revoked_by`, `revoke_reason`, `review_flag`. Migration `f1a7c3e9b2d4`.
- Events: attendance marking and a class becoming `completed` queue a `graduation_check` job; the `graduation_sweep` schedule (hourly) covers classes whose end date passed, for 60 days.
- Web: `components/Graduation/Checklist.tsx`, page `/graduation` (menus link to it), `ClassGraduation` tab, revoked state on the certificate page and card. Each certificate keeps its own page (`/certificates/{id}/verify`) with copy link, LinkedIn and download, so each can be shared on its own.

## Design decisions and rationale

- Class rules replace the self-paced rule for a student in a class of the course; a self-paced learner keeps "every published activity done and every assignment passed".
- `allow_early` (default off): a student who met every rule is certified when the class ends (status completed, or end date passed); with it on, at once. Staff can certify an eligible student early with "Issue now". A class still in draft or archived never certifies.
- Certificates are never deleted. Revoking keeps the row and marks it; it is not reissued by itself; only an administrator restores it, with a reason. Turning a course certificate off when certificates exist switches it off (`config.disabled`) instead of deleting it.
- A grade changed after issue (regrade down, rejected hand-in, retry) never revokes: the certificate is flagged (`review_flag`) and the Graduation tab asks staff to keep or revoke it. **OVERRIDE** of the old behaviour that revoked and reissued by itself.
- Graduation exceptions are the only bypass. A teacher of the class asks, with a written reason (30+ characters), naming a student who has not met the rules. An administrator approves by retyping the student's username; the rules are re-read at that moment. Nobody can ask for or decide their own exception; a lone administrator may approve their own request only with a written note, and it is flagged `self_approved`. Requests expire after 14 days. One open request per student and course. A student who already meets the rules needs "Issue now", not an exception; a student with a revoked certificate needs a restore. The certificate records `issued_by_exception` and the unmet items. Every request is kept for good.
- Assignments count as passed by the self-paced rule (graded and passed; ungraded ones handed in; ones with no points vacuously).

## Deviations from requirements

- Classes of a path do not use these rules: the checklist and exceptions say so, and the path's own completion issues the path certificate. The evaluator already supports electives (`ElectiveTally`), ready for a later step.
- The checklist's "links to it" is text with the item's label only; items do not yet link to the lesson.
- Certificate and exception notifications to staff are not sent; staff see them in the Graduation tab. The exception list for administrators across classes is available at `GET /graduation/orgs/{org}/exceptions` but has no screen yet.
- Only the English texts were added; other languages fall back to English.

## Issues and fixes

- Five call sites revoked certificates from grading flows; they now flag for review. Tests that asserted deletion or revocation were updated.
- The AI tool that turns certificates off deleted the certification after revoking everyone; with rows now kept it would have failed, so it now disables.
- Counts and lists that treated any row as "earned" (admin summary, calendar, learner insights) now ignore revoked certificates.

## Tests written

`test_graduation_rules` (16), `test_graduation_completion` (31: issuance, timing, idempotency, revocation, restore, flags, privacy, batching, exceptions, events), `test_graduation_access` (36: visitors, other institutes, students). Updated: certification, retry, reconcile, AI grading and course-admin tool tests.

## How to run automated tests

```bash
cd apps/api && STTIHUB_AUTH_JWT_SECRET_KEY=any-long-test-value python -m pytest -q src/tests/services/test_graduation_rules.py src/tests/services/test_graduation_completion.py src/tests/routers/test_graduation_access.py src/tests/services/test_certifications_service.py
```

## How to verify this phase by hand

Not done by hand yet. Before going live: meet all rules for one student and open the certificate signed out; ask for, approve and reject an exception; revoke and restore; mark attendance and check the student is certified within a minute; run migration `f1a7c3e9b2d4` on a throwaway PostgreSQL (only checked on SQLite so far, and the partial unique index `uq_graduation_override_one_open` is PostgreSQL-only).

## Known debt

None marked `DEBT`. The sweep looks at classes that ended in the last 60 days (or 365 days after creation when they have no end date); older stragglers need "Issue now".

## Handoff notes for phase 07

The gradebook can read `checklists_for` (per class, batched) and `graduation_override` for exceptions. The audit log should record exception requests and decisions, certificate issue, revoke and restore (today they are in `graduation_override` and the certificate row only).
