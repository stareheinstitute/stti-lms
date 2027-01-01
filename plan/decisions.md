# Audit findings and decisions

Read on 2026-12-01 from this repository and from the old system in `STTI Hub/stti-hub`. Findings come from reading and searching code; "none found" means a search found nothing, so confirm in the step that builds it.

## Findings, by severity

| ID | Kind | Finding | Phase |
|---|---|---|---|
| B2 | Business, security | The old system is live and open: anyone can read profiles and students can make themselves admin | 00.01 |
| B3 | Business | The app expects a long-running server; the owner chose Vercel, whose free limits may not fit | 01 gate |
| S1 | Security | Rate limits trust forwarded addresses only from private peers; behind Vercel everyone may look like one client | 01.04 |
| S2 | Security | Repository grading fetches a user-given address; it must not reach other hosts | 05.02 |
| S3 | Security | A new scheduler endpoint must not be callable by outsiders | 01.01 |
| S4 | Security | 30 old logins without a profile share a password pattern and must not be migrated | 08.01 |
| S5 | Security | Tables created by migrations in a Supabase `public` schema are reachable through its public Data API unless access is removed; the app must live in its own schema and role with the Data API off | 01.02 |
| G1 | Gap | No categories (only tags) | 02.01 |
| G2 | Gap | No classes or intakes; user groups and drip dates exist | 02.02 |
| G3 | Gap | No admission approval (only open or invite only) | 02.05 |
| G4 | Gap | No timetables, holidays, sessions or meeting providers | 03 |
| G5 | Gap | No attendance or class representatives | 04 |
| G6 | Gap | No repository submissions, group submissions, late rules, extensions or checkpoints | 05 |
| G7 | Gap | A course certificate needs every activity; no configurable graduation rules | 06 |
| G8 | Gap | No gradebook screen, class analytics, stored audit log or support tickets | 07 |
| G9 | Gap | No path to move old data | 08 |
| D1 | Drift | Assignment due dates are free text | 05.05 |
| D2 | Drift | 63 missing enterprise modules are still referenced by 69 web files; 83 backend files refer to the absent package | 00.02, 00.03 |
| D3 | Drift | Python is pinned to exactly 3.14.7 | 01.05 |
| D4 | Drift | Audit events are emitted and dropped | 00.03, 07.03 |
| D5 | Drift | Course certificates are deleted on revoke; path certificates are kept | 06.03 |

## Already present: do not rebuild

Courses, chapters and activities; paths with required and elective courses and certificates; several certificates per person and public verification; block editor, media and library; timed release; assignments (file, quiz, form, code, short answer, number) with automatic, manual and AI grading (off, suggest, automatic); peer review; user groups with managers, join codes and schedules; calendar; in-app and push notifications; announcements, communities, discussions and messaging; invitations, roles, two-factor sign-in and password reset; CSV import of members; podcasts; search; MCP; Resend email; OpenRouter as an AI provider.

## Decisions

Format: decision, reason, consequence. **OVERRIDE** marks a deliberate change to earlier behaviour or plans.

| ID | Decision | Reason | Consequence |
|---|---|---|---|
| ADR-001 | Build on this app and retire the old system after migration. **OVERRIDE** of `STTI Hub/stti-hub/plan/` | Owner, 2026-12-01 | The old plan is reference only |
| ADR-002 | Host on Vercel (web and API as two services), Supabase Postgres, Upstash Redis, Cloudflare R2 | Owner chose Vercel; free tiers | Phase 01 ends in a go or no-go on measured limits; a paid plan or a single server is the fallback |
| ADR-003 | No always-on processes: scheduled work runs from a minute tick (database cron calling the API); other background work uses a job table. **OVERRIDE** of in-process schedulers | Functions end after a request; free cron runs daily only | Up to a minute of delay |
| ADR-004 | Live co-editing, video transcoding, captions and in-app code running are off in production. **OVERRIDE** of app defaults | They need long-running processes or an extra service | Autosave stays; videos are embedded or served as files |
| ADR-005 | Large files go straight to storage | 4.5 MB request limit | Two-step uploads |
| ADR-006 | A class runs exactly one course or one path and owns a user group for membership | Reuses join codes, managers and access | Class groups are edited only through the class |
| ADR-007 | Rules are data: institute, then course or path, then class; copied onto the enrollment. No formula builder | Flexible without hidden changes | Changes reach current students only on request |
| ADR-008 | Instructors edit teaching rules for their classes; administrators control enrollment, certificates, defaults and categories | Owner, 2026-11-30 | Two permission levels |
| ADR-009 | Pending people have an account and no membership | Every existing check denies them | A separate request table |
| ADR-010 | Google Meet (one organiser account, OAuth) and Zoom (server-to-server) behind one interface, plus pasted links | Owner asked for both | Provider limits apply |
| ADR-011 | Free OpenRouter models with fallbacks, on redacted text, students told | Owner decision | Redaction is imperfect; daily caps |
| ADR-012 | Repository grading is a new assignment task type | Fits the existing grading pipeline | No execution of student code |
| ADR-013 | The audit log stores events at the existing emit points | Little new wiring | Emit points must survive the cleanup |
| ADR-014 | Migrate all old records; people set new passwords | Owner chose full migration with password reset; avoids importing weak shared passwords | Reset emails are batched within the daily limit |
| ADR-015 | Remove billing, plans, trials, packs, marketing sync and multi-organisation features. **OVERRIDE** of app capability | Owner: scrap organisation and sales | One institute per installation |
| ADR-016 | Rebuild only dashboards with analytics and the audit log from the removed features; live classes use Meet and Zoom | Owner, 2026-12-01 | See the table below |
| ADR-018 | The interface says "Path"; renaming to "Track" is an open item | Avoids a change across 22 languages now | Owner may decide later |
| ADR-019 | The Supabase project `stti-hub-test` holds the new app for now, in schema `sttihub` under role `sttihub_app`, beside the anonymised old copy in `public`. Near the end the schema moves to the production project (step 09.04). Owner, 2026-12-02 | Both free slots are in use; no extra project is needed | The test project holds real data after migration; the old copy must not be wiped; the old repository's reset command is forbidden against it |

## Not planned

Shared boards, interactive playgrounds and plays, newsletters, payments, single sign-on, SCORM, LTI, xAPI, user provisioning, companies, live in-app video rooms, and the old fixed three pillars, module-order capstones and offline mode.

## Resolved by the owner

| Item | Answer | Date |
|---|---|---|
| Is the institute's use allowed on the hosting plan's terms? | Yes, confirmed by the owner | 2026-12-02 |
| Which Supabase project holds the new app? | `stti-hub-test` for now; the production project at the end | 2026-12-02 |

## Open items for the owner

| Item | Needed by |
|---|---|
| Fix or pause the old system | 00.01 |
| Name of the private git remote | 00.01 |
| Domain name and sending domain for email | 01.05 |
| Google organiser account; Zoom account and its meeting limits | 03 |
| Accept third-party AI processing of redacted student work | 05.01 |
| Migration date | 08.03 |

## Phase 06 decisions

| ID | Decision | Reason | Consequence |
|---|---|---|---|
| ADR-020 | Certificates are never deleted; revoking marks them and only an administrator restores. **OVERRIDE** of delete-on-revoke | Formal records; verification links must keep working | Counts and lists ignore revoked rows |
| ADR-021 | A grade change after issue flags the certificate, never revokes it | A machine must not withdraw a formal record | Staff decide in the class Graduation tab. **OVERRIDE** of automatic revoke and reissue |
| ADR-022 | The only bypass of graduation rules is an exception: requested by class staff with a reason, approved by an administrator who retypes the student's username, expiring after 14 days | Owner, 2027-01-01: strict, confirmed, checked | Self-approval only by a lone administrator with a note, flagged |
