# Phase 03: Timetables, sessions, Google Meet and Zoom

## Objective

Give each class a flexible timetable and holidays, and create real Google Meet or Zoom meetings or accept pasted links. Live classes are optional per course or path.

## Read first

- [Phase 02 overview](../phase-02-classes/overview.md)
- [data-model.md](../data-model.md)
- `apps/api/src/services/calendar/` (add a source here, do not build a second calendar)

## Deliverables

| Path | Purpose | Step |
|---|---|---|
| `apps/api/src/services/classes/timetable.py` | pure `expand_timetable` | 03.01 |
| `apps/api/src/db/class_sessions.py` | `TimetableRule`, `CalendarException`, `ClassSession` | 03.01 |
| `apps/api/src/services/calendar/sources/sessions.py` | calendar source | 03.01 |
| `apps/web` class timetable tab | rules, holidays, session list | 03.01 |
| `apps/api/src/services/meetings/provider.py` | `MeetingProvider.create/update/cancel` | 03.02 |
| `apps/api/src/services/meetings/manual.py` | pasted links | 03.02 |
| `apps/web` session editor | provider choice | 03.02 |
| `apps/api/src/services/meetings/google_meet.py` | provider | 03.03 |
| `apps/api/src/routers/integrations/google_meet.py` | connect the organiser account | 03.03 |
| `apps/api/src/db/integration_credentials.py` | encrypted refresh token | 03.03 |
| `apps/api/src/services/meetings/zoom.py` | provider | 03.04 |

## Implementation steps (do not reorder)

1. [03.01 Timetables, holidays and sessions](./03.01-timetables-holidays-and-sessions.md) (L): Generate class sessions from weekly rules, skipping holidays, and allow one-off, moved and cancelled sessions.
2. [03.02 Meeting links](./03.02-meeting-links.md) (S): One small interface for meeting providers, with pasted links as the first.
3. [03.03 Google Meet](./03.03-google-meet.md) (L): Create a Meet conference for a session from one organiser account.
4. [03.04 Zoom](./03.04-zoom.md) (M): Create Zoom meetings with a server-to-server app.

## Edge cases

| Case | Required handling | Test | Step |
|---|---|---|---|
| Session crosses midnight | end is the next day | `overnight_session_expands_correctly` | 03.01 |
| Daylight saving zone | local time stays the same | `local_time_is_stable_across_dst` | 03.01 |
| Rule changed after attendance was taken | past sessions untouched | `regeneration_keeps_attended_sessions` | 03.01 |
| Holiday added later | future sessions on it are cancelled, not deleted | `new_holiday_cancels_future_sessions` | 03.01 |
| Two rules produce the same start | one session | `duplicate_slots_merge` | 03.01 |
| Non-https or script link | rejected | `meeting_link_must_be_https` | 03.02 |
| Student outside the class asks for the link | 403 | `join_url_needs_enrollment` | 03.02 |
| Host link requested by a student | never included | `host_url_is_staff_only` | 03.02 |
| Session cancelled | link hidden | `cancelled_session_hides_link` | 03.02 |
| Conference still pending | show 'creating link'; job retries | `pending_conference_is_retried` | 03.03 |
| Refresh token revoked or expired | mark disconnected, notify admins, keep old links | `revoked_token_is_reported` | 03.03 |
| API quota or 5xx | retry with backoff, at most 3 | `provider_errors_back_off` | 03.03 |
| Session moved | event updated, same link | `reschedule_keeps_link` | 03.03 |
| Same job runs twice | one event | `meeting_creation_is_idempotent` | 03.03 |
| Token expired mid-run | fetch a new one once and retry | `zoom_token_refreshes_once` | 03.04 |
| Overlapping meetings for one host | warn staff before saving | `host_overlap_is_warned` | 03.04 |
| Meeting deleted in Zoom | recreate on request, flag session | `missing_meeting_is_reported` | 03.04 |
| Rate limited | backoff | `zoom_rate_limit_backs_off` | 03.04 |

## Required tests

**03.01**

- `overnight_session_expands_correctly`: Session crosses midnight
- `local_time_is_stable_across_dst`: Daylight saving zone
- `regeneration_keeps_attended_sessions`: Rule changed after attendance was taken
- `new_holiday_cancels_future_sessions`: Holiday added later
- `duplicate_slots_merge`: Two rules produce the same start

**03.02**

- `meeting_link_must_be_https`: Non-https or script link
- `join_url_needs_enrollment`: Student outside the class asks for the link
- `host_url_is_staff_only`: Host link requested by a student
- `cancelled_session_hides_link`: Session cancelled

**03.03**

- `pending_conference_is_retried`: Conference still pending
- `revoked_token_is_reported`: Refresh token revoked or expired
- `provider_errors_back_off`: API quota or 5xx
- `reschedule_keeps_link`: Session moved
- `meeting_creation_is_idempotent`: Same job runs twice

**03.04**

- `zoom_token_refreshes_once`: Token expired mid-run
- `host_overlap_is_warned`: Overlapping meetings for one host
- `missing_meeting_is_reported`: Meeting deleted in Zoom
- `zoom_rate_limit_backs_off`: Rate limited


## Phase rules

- All provider calls go through the job queue; no provider call inside a page request.
- Never log tokens or host links.
- No attendance here.

## Definition of done

- [ ] Classes have timetables and holidays; Meet, Zoom and pasted links work
- [ ] Calendar shows sessions
- [ ] All tests green
