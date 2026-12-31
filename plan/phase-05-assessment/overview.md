# Phase 05 overview (completed by the implementing agent)

Fill this in after the Definition of Done is met. Every section is mandatory; write "None" rather than leaving one blank. The phase is not done while this is empty.

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 05.01 Free models, fallback and redaction | Done (not clicked through) | 2026-12-15 | Redaction, shared daily budget (45/day, UTC), fallback model list wired for OpenRouter |
| 05.02 Repository submission task | Done (not clicked through) | 2026-12-15 | Safe GitHub reader, REPOSITORY task type |
| 05.03 Repository grading queue and rubric templates | Done (not clicked through) | 2026-12-15 | Job, retries, grading queue and rubric endpoints |
| 05.04 Group submissions | Done (not clicked through) | 2026-12-15 | Groups, one hand-in per group, shared grade |
| 05.05 Deadlines, late work and extensions | Done (not clicked through) | 2026-12-15 | due_at, penalties, extensions |
| 05.06 Checkpoints and capstones | Done (not clicked through) | 2026-12-15 | Flags, derived quiz kind, warnings |
| 05.07 Required exercises and mini projects | Done (not clicked through) | 2026-12-31 | Gate, result, overrides. Authoring switch on the assignment page and inline in the course editor; Required, Practice and weight badges in the editor, the course page and the lesson heading |

## What was built

All API work, in `apps/api/src`:

- `services/ai/{redaction,quota}.py`, `services/ai/llm/fallback.py`: personal data removed from prompts; one daily model budget shared across instances (table `ai_call_counter`); `STTIHUB_AI_FALLBACK_MODELS` builds a fallback chain for OpenRouter.
- `services/ai/grading/repository.py`, `queue.py`: reads a public GitHub repo (no execution), stores a pinned snapshot in the task submission, grades through the normal AI grader. Job kind `repository_grading`, 3 attempts 5 minutes apart, then a teacher is notified (`grading_needs_review`). Out of budget waits for the next UTC day; GitHub rate limits wait for the reset time.
- `services/ai/grading/rubrics.py`, `review_queue.py`, routers `rubric_templates`, `grading_queue`: templates are copied as text onto assignments; the queue lists hand-ins waiting for a grade and can retry them.
- `services/classes/project_groups.py`, router `project_groups`, tables `project_group`, `project_group_member`, `group_submission`: group work; the grade is copied to every member present at hand-in, in one commit. A teacher's change to one member is kept.
- `services/courses/activities/{lateness,deadlines}.py`, router `assignment_extensions`: `due_at`, late rules from the enrollment snapshot, extensions (must be later, need a reason). `_is_assignment_past_due` now delegates; every learner write uses `enforce_deadline`.
- `services/courses/{requirements,progress_gate,course_result,required_work}.py`, router `required_work`, table `gate_override`: required exercises lock later activities in the course tree and on single-activity reads (media, files, trail progress share that path).
- Migrations `a4c8e2f6b1d9`, `b5d9f3a7c2e8`, `c6e1a4b8d3f7`, `d7f2b5c9e4a8`, `e8a3c6d1f5b9`, `c6e0a4b8d2f7` (admin-chosen AI models and limits, table `ai_model_settings`).

## Design decisions and rationale

- Models: the administrator picks them in the admin panel (Settings > AI > Free AI models). The list is OpenRouter's live free catalogue (18 entries on 2026-12-22, 15 answering in text), so nothing is hard-coded and retired models drop out. One primary model serves every AI feature when the provider is OpenRouter, plus up to 5 ordered fallbacks. No model is chosen by default; record the pick and date here when automatic grading is switched on.
- AI limits: every call on a free model is counted when it is made (table `ai_call_counter`): a shared daily budget (default 45, UTC) and a per-person daily budget (default 15), both editable in the admin panel. Over a limit the call is refused with the usual "AI limit reached" message and queued grading waits for the next UTC day. The existing per-minute limits (30 per user, 120 per institute) still guard every AI route, and the chat routes enforce them in the service.
- Repository limits: 60,000 bytes in total, 12,000 per file, 40 files; dependencies, build output, binaries and lock files skipped; README and manifests first.
- A required exercise means "submitted", not "passed" (proposed in the plan; owner has not objected). Only assignments can be required. A quiz is an assignment of quiz tasks only; derived, never stored.
- Only required mini projects enter the course result; weight 1 to 100, default 10.
- Out-of-range model scores are clamped to the task maximum rather than rejected.

## Deviations from requirements

- A repository that is empty or unreadable is not given an automatic 0; it is left for a teacher, with the reason stored.
- Rubric templates are copied by the client from the `instructions` text; there is no server-side apply endpoint.
- `queue_claim_is_exclusive` is not a new test: the job claim (`FOR UPDATE SKIP LOCKED`) belongs to the phase 1 tick and is covered there.
- Added `GET /assignment_extensions/{assignment}/mine` (deadline verdict) so the learner screen follows late-work rules and extensions instead of the old client-side due-date check.

## Issues and fixes

- A repository link `github.com/../site` was accepted; the name pattern is now strict.
- A deadline check I moved was left inside a refused-access branch, so it never ran. The existing past-due test caught it; fixed.
- The required-work summary endpoint answered members of other institutes for a public course; it now requires organisation membership.

## Tests written

`test_ai_safety`, `test_repository_reader` (22), `test_rubric_templates`, `test_repository_grading_queue` (14), `test_ai_grading_safety`, one added to `test_assignment_ai_grading`, `test_project_groups` (16), `test_lateness` (13), `test_required_work` (19), `test_phase_05_access` (visitor and other-institute refusals for every new endpoint). Regression: all assignment, drip, chapter and activity tests pass. Migrations verified down and up on a throwaway PostgreSQL.

## How to run automated tests

```bash
cd apps/api && STTIHUB_AUTH_JWT_SECRET_KEY=any-long-test-value python -m pytest -q src/tests/services/test_required_work.py src/tests/services/test_project_groups.py src/tests/services/test_lateness.py src/tests/services/test_repository_grading_queue.py src/tests/routers/test_phase_05_access.py
```

## How to verify this phase by hand

Not done by hand yet. Before automatic AI grading is enabled: compare AI grades with the old system on a few anonymised submissions; test a real repository fetch with `STTIHUB_GITHUB_TOKEN`; click through required work, groups and late hand-ins in a browser.

## Known debt

Web screens are built (required-work card on the assignment Options tab, locked messages and result card on the course page, grading queue at /dash/grading, rubric templates on the AI tab, Groups tab on the class page, repository task type, due time, late notice, extension and release panel in the evaluate dialog) but none has been clicked through in a browser; typecheck and unit tests pass. The staff gradebook is the Results tab of the course editor (`GET /required_work/{course}/results`). It reads each learner with a few queries; page it before using it on a course with thousands of learners. No `DEBT` comments in code.

## Handoff notes for phase 06

Graduation should read `required_work.course_result_for`, `requirements.required_items` and `requirements.graduation_marks` (empty requirements count as met and warn).
