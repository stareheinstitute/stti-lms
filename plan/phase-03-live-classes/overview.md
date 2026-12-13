# Phase 03 overview (completed by the implementing agent)

## Status

| Step | State | Date | Notes |
|---|---|---|---|
| 03.01 Timetables, holidays and sessions | Done | 2026-12-13 | API, migration and screens built and tested. |
| 03.02 Meeting links | Done | 2026-12-13 | Pasted links, link access by role, `meeting_*` job handlers. |
| 03.03 Google Meet | Built, not tried against Google | 2026-12-13 | Needs the owner's OAuth client; tested against a stubbed Google only. |
| 03.04 Zoom | Built, not tried against Zoom | 2026-12-13 | Needs the owner's Server-to-Server app; tested against a stubbed Zoom only. |

## What was built

API (`apps/api`):

- `src/db/class_sessions.py`: `TimetableRule`, `CalendarException`, `ClassSession`, `ClassSessionPrivate` (host link and sync state, never sent to students). `src/db/integration_credentials.py`: `IntegrationCredential` (encrypted refresh token per institute and provider).
- Migration `e8d2b3a9c6f1` (after `d7c1a55e5b02`). Upgrade and downgrade were run on a throwaway local Postgres 17.
- `src/services/classes/timetable.py`: pure functions `expand_timetable(rules, zone_name, first_day, last_day)` and `days_off(exceptions, intake_id, class_id)`. Local wall-clock times become UTC per day, so daylight saving never shifts a class.
- `src/services/classes/sessions.py`: `sync_class_sessions(db, klass)` plus rule, holiday and session management and the read views `schedule_of` (staff and enrolled students) and `timetable_of` (staff).
- `src/services/meetings/`: `provider.py` (`MeetingProvider` protocol: create, update, fetch, cancel), `manual.py`, `links.py`, `google_meet.py`, `zoom.py`, `google_oauth.py`, `http.py` (retry with back-off), `service.py` (`request_meeting`, `session_changed`, job runners).
- Job kinds `meeting_sync` and `meeting_cancel` in `services/jobs/queue.py`. No provider call happens inside a page request.
- Routers `/class_sessions/*` and `/integrations/google_meet/*` (`status`, `connect`, `DELETE`, and an unauthenticated `callback` that trusts only its signed state).
- Calendar source `class_session`; notification type `meeting_provider_disconnected`.

Web (`apps/web`):

- `services/classes/sessions.ts` client.
- Class page: new **Timetable** tab (`components/Dashboard/Classes/ClassTimetable.tsx`, `SessionMeeting.tsx`, `zonedTime.ts`).
- Rules page: **Meeting services** card for administrators (`MeetingServices.tsx`).
- Calendar shows `class_session` events. English and Arabic text under `classes_area.timetable`, `classes_area.meeting_services`, `calendar.types.class_session`.

## Design decisions and rationale

- Verified Google and Zoom facts: none yet verified against the live services. Still to record after the owner's sandbox test: how long a Google refresh token lasts for an app still in testing, the free Meet length limit, the exact Zoom create-meeting body and granular scope (`meeting:write:meeting:admin` expected), and the free Zoom meeting limit.
- Provider interface signature: `MeetingProvider.create(request: MeetingRequest) -> Meeting`, `update(external_id, request) -> Meeting`, `fetch(external_id) -> Meeting`, `cancel(external_id) -> None`. `Meeting(external_id, join_url, host_url, state)`. Errors: `ProviderUnavailable` (retried by the queue), `ProviderNotConnected`, `MeetingMissing`, `ProviderRefused` (recorded as a failed sync with the old link kept).
- Sync only touches sessions that are in the future, came from a rule, were not edited by hand and have no attendance. Past sessions are never created retroactively. `has_attendance` is the hook phase 04 sets.
- Holidays exist at institute, intake and class level. A class-level "we meet" day overrides a holiday for that class only.
- Timetables need live classes switched on in the rules (409 otherwise).
- Google event id is the SHA-1 of the session uuid, so a retried create finds the same event instead of duplicating it. Zoom host overlap is a warning, not a block.
- Pasted links must be https, carry no user info and come from meet.google.com, zoom.us, teams.microsoft.com or teams.live.com unless staff tick "this link is from another site".

## Deviations from requirements

- Teams hosts are in the allow list (including teams.live.com); the plan named only Meet and Zoom.
- Google and Zoom were not exercised live because the owner has not yet created the Google Cloud OAuth client or the Zoom app.
- Students have no dedicated schedule page. They see sessions in the calendar and get the join link from `GET /class_sessions/{uuid}/schedule` and `/link`; a student-facing page can be added when the student dashboards are rebuilt.

## Issues and fixes

- `db/notifications.py` had two `join_request` entries in the type tables; the later one hid the Phase 2 link. Merged into one.
- The calendar source module was first imported under the wrong name, which broke the calendar tests; fixed.

## Tests written

- `src/tests/services/test_timetable.py` (6), `test_class_sessions.py` (18), `test_meeting_providers.py` (13).
- `src/tests/routers/test_phase_03_access.py` (33): every endpoint refuses visitors and another institute.
- `apps/web/tests/zoned-time.test.mjs` (3).

## How to run automated tests

```bash
# from apps/api, using the project virtual environment
python -m pytest -q -p no:cacheprovider src/tests/services/test_timetable.py src/tests/services/test_class_sessions.py src/tests/services/test_meeting_providers.py src/tests/routers/test_phase_03_access.py
# from apps/web
bun test --isolate ./tests/zoned-time.test.mjs
```

Result on 2026-12-13: 579 passed, 6 skipped across these, the notification, calendar, Phase 2 and core suites.

## How to verify this phase by hand

1. Owner setup: create a Google Cloud OAuth client with redirect URI `<site>/api/v1/integrations/google_meet/callback` and set `STTIHUB_GOOGLE_CALENDAR_CLIENT_ID` and `STTIHUB_GOOGLE_CALENDAR_CLIENT_SECRET`. For Zoom create a Server-to-Server app and set `STTIHUB_ZOOM_ACCOUNT_ID`, `STTIHUB_ZOOM_CLIENT_ID`, `STTIHUB_ZOOM_CLIENT_SECRET`, `STTIHUB_ZOOM_HOST_EMAIL`. Never paste these into chat.
2. Switch on live classes for a class, open its Timetable tab, add Monday and Wednesday slots and one day off. Result: not yet clicked through in a browser.
3. Connect Google on the Rules page, then press "Create Google Meet" on a session and open the link. Result: not yet tried.

## Known debt

None.

## Handoff notes for phase 04

- Set `class_session.has_attendance` when attendance is taken; sync and moving then leave that session alone.
- `counts_for_attendance` can be switched off per session.
- Session times are stored in UTC; the class timezone comes from the `delivery.timezone` rule.
