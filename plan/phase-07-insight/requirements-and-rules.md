# Phase 07: Dashboards, analytics, audit log and support

## Objective

Give students and staff the progress views of the old system, rebuild analytics and the audit log from this app's own data, and add support tickets.

## Read first

- [Phase 06 overview](../phase-06-graduation/overview.md)
- `STTI Hub/stti-hub/actions/analytics.ts`, `progress.ts`, `students.ts`, `features/support/actions.ts`
- `apps/api/src/services/audit/org_log.py` (emit points kept in phase 00)

## Deliverables

| Path | Purpose | Step |
|---|---|---|
| `apps/api/src/services/classes/gradebook.py` | `class_gradebook`, `student_progress` | 07.01 |
| `apps/web/app/orgs/[orgslug]/dash/classes/[classuuid]/gradebook/` | table and export | 07.01 |
| `apps/web/app/orgs/[orgslug]/(withmenu)/progress/page.tsx` | student view with rubric criteria averages | 07.01 |
| `apps/api/src/services/analytics/dashboards.py` | aggregations | 07.02 |
| `apps/web/app/orgs/[orgslug]/dash/page.tsx` and class overview | cards and tables | 07.02 |
| `apps/api/src/db/audit_log.py` | `AuditLogEntry` | 07.03 |
| `apps/api/src/services/audit/org_log.py` | `record_event` writes | 07.03 |
| `apps/web/app/orgs/[orgslug]/dash/org/audit/page.tsx` | filterable list | 07.03 |
| `apps/api/src/db/support.py` | `SupportTicket`, `SupportMessage` | 07.04 |
| `apps/api/src/services/support/tickets.py` | open, reply, close | 07.04 |
| `apps/web` help page and admin support queue | screens | 07.04 |

## Implementation steps (do not reorder)

1. [07.01 Gradebook and progress](./07.01-gradebook-and-progress.md) (L): One gradebook per class and one progress page per student.
2. [07.02 Dashboards and class analytics](./07.02-dashboards-and-class-analytics.md) (L): Staff see which classes and students need attention; administrators see institute totals.
3. [07.03 Audit log](./07.03-audit-log.md) (M): Store who changed grades, attendance, roles, certificates and settings.
4. [07.04 Support tickets and help](./07.04-support-tickets-and-help.md) (M): Students raise problems; administrators answer and close them.

## Edge cases

| Case | Required handling | Test | Step |
|---|---|---|---|
| Ungraded or unreleased work | excluded from student totals, marked for staff | `unreleased_grades_hidden_from_student` | 07.01 |
| Different grading scales | converted to percentage in one function | `scales_normalise_consistently` | 07.01 |
| Student with no work | 'no score' not zero | `empty_progress_shows_no_score` | 07.01 |
| Export with formula-like names | neutralised | `gradebook_csv_neutralises_formulas` | 07.01 |
| Instructor requests another class | 403 | `dashboards_scoped_to_own_classes` | 07.02 |
| Cache shared across roles | never | `cache_key_includes_scope` | 07.02 |
| Data changes | cache cleared on grade and attendance writes | `writes_invalidate_dashboard_cache` | 07.02 |
| Empty institute | helpful empty state | `empty_dashboard_renders` | 07.02 |
| Secret field in a change | removed | `audit_strips_secrets` | 07.03 |
| Logging fails | action succeeds, failure counted and shown | `audit_failure_does_not_block` | 07.03 |
| Non-admin reads | 403 | `audit_is_admin_only` | 07.03 |
| Actor later deleted | entry keeps the name label | `audit_survives_user_deletion` | 07.03 |
| Table growth | old entries removed by retention job | `audit_retention_runs` | 07.03 |
| Student reads another ticket | 403 | `ticket_is_private` | 07.04 |
| Script in a message | shown as text | `ticket_text_is_escaped` | 07.04 |
| Email limit near | digest instead of one per ticket | `support_email_is_batched` | 07.04 |
| Reply to closed ticket | reopens it | `reply_reopens_ticket` | 07.04 |

## Required tests

**07.01**

- `unreleased_grades_hidden_from_student`: Ungraded or unreleased work
- `scales_normalise_consistently`: Different grading scales
- `empty_progress_shows_no_score`: Student with no work
- `gradebook_csv_neutralises_formulas`: Export with formula-like names

**07.02**

- `dashboards_scoped_to_own_classes`: Instructor requests another class
- `cache_key_includes_scope`: Cache shared across roles
- `writes_invalidate_dashboard_cache`: Data changes
- `empty_dashboard_renders`: Empty institute

**07.03**

- `audit_strips_secrets`: Secret field in a change
- `audit_failure_does_not_block`: Logging fails
- `audit_is_admin_only`: Non-admin reads
- `audit_survives_user_deletion`: Actor later deleted
- `audit_retention_runs`: Table growth

**07.04**

- `ticket_is_private`: Student reads another ticket
- `ticket_text_is_escaped`: Script in a message
- `support_email_is_batched`: Email limit near
- `reply_reopens_ticket`: Reply to closed ticket


## Phase rules

- Numbers shown anywhere come from the functions of phases 04 to 07.01.
- No tracking of individuals beyond learning records.

## Definition of done

- [ ] Gradebook, dashboards, audit log and support work
- [ ] All tests green
