# Phase 06: Graduation rules and certificates

> **Work slowly.** Certificates are formal records. Test revocation and duplicates carefully.

## Objective

Let instructors set what it takes to graduate a class, show students their checklist, and issue certificates from those rules while self-paced learning keeps working.

## Read first

- [Phase 05 overview](../phase-05-assessment/overview.md)
- `apps/api/src/services/courses/certifications.py` (`is_course_fully_completed`, `check_course_completion_and_create_certificate`)
- `apps/api/src/db/paths.py`
- Phase 04 and 05 overviews

## Deliverables

| Path | Purpose | Step |
|---|---|---|
| `apps/api/src/services/rules/graduation.py` | `evaluate(rules, evidence) -> Checklist` | 06.01 |
| `apps/web/components/Graduation/Checklist.tsx` | learner view | 06.02 |
| `apps/web` class graduation tab | eligibility table and manual approval | 06.02 |
| `apps/api/src/services/courses/certifications.py` | consult the evaluator | 06.03 |
| `apps/api/src/db/courses/certifications.py` | link to class enrollment and rules snapshot | 06.03 |
| `apps/api/src/services/classes/completion.py` | on events and on tick | 06.03 |

## Implementation steps (do not reorder)

1. [06.01 Rules evaluator](./06.01-rules-evaluator.md) (L): One pure function decides whether an enrollment meets its rules and why not.
2. [06.02 Student checklist and staff overview](./06.02-student-checklist-and-staff-overview.md) (M): Show progress towards graduation and who is eligible.
3. [06.03 Issue certificates from rules](./06.03-issue-certificates-from-rules.md) (L): Certificates are issued when the rules are met, once, and a student can hold many.

## Edge cases

| Case | Required handling | Test | Step |
|---|---|---|---|
| Attendance required but no rate available | not met, reason shown | `missing_attendance_is_not_met` | 06.01 |
| Exactly 85 percent | met | `threshold_is_inclusive` | 06.01 |
| Live classes off but attendance rule set | rule ignored and flagged to staff | `attendance_rule_ignored_without_live_classes` | 06.01 |
| Content added after completion | an issued certificate stays | `later_content_does_not_revoke` | 06.01 |
| Path with electives | required plus the set number of electives | `electives_count_is_enforced` | 06.01 |
| Override without a reason | rejected | `override_needs_reason` | 06.02 |
| Student views another's checklist | 403 | `checklist_is_private` | 06.02 |
| Large class | evaluated in batches without one query per student per rule | `class_evaluation_is_batched` | 06.02 |
| Two events fire together | one certificate | `issue_is_idempotent` | 06.03 |
| Self-paced course then a class of it | no second certificate | `no_duplicate_across_class_and_self_paced` | 06.03 |
| Student in a class with stricter rules finishes all lessons | no certificate until class rules are met | `class_rules_override_self_paced` | 06.03 |
| Revoked | verification says revoked; not reissued automatically | `revoked_certificate_stays_visible` | 06.03 |
| Grade corrected downward after issue | certificate stays; staff warned | `downgrade_warns_not_revokes` | 06.03 |

## Required tests

**06.01**

- Table-driven tests for every rule alone and combined
- `missing_attendance_is_not_met`: Attendance required but no rate available
- `threshold_is_inclusive`: Exactly 85 percent
- `attendance_rule_ignored_without_live_classes`: Live classes off but attendance rule set
- `later_content_does_not_revoke`: Content added after completion
- `electives_count_is_enforced`: Path with electives

**06.02**

- `override_needs_reason`: Override without a reason
- `checklist_is_private`: Student views another's checklist
- `class_evaluation_is_batched`: Large class

**06.03**

- `issue_is_idempotent`: Two events fire together
- `no_duplicate_across_class_and_self_paced`: Self-paced course then a class of it
- `class_rules_override_self_paced`: Student in a class with stricter rules finishes all lessons
- `revoked_certificate_stays_visible`: Revoked
- `downgrade_warns_not_revokes`: Grade corrected downward after issue


## Phase rules

- One evaluator, one issuance path.
- Never delete a certificate row.

## Definition of done

- [ ] Rules, checklist and issuance work for class and self-paced learners
- [ ] All tests green
