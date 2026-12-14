# Phase 05: Repository grading, group work, deadlines and checkpoints

> **Work slowly.** Grades are affected. Compare AI results with the old system on a handful of anonymised submissions before enabling automatic mode.

## Objective

Add the assessment features of the old system: GitHub submissions graded by AI, rubric templates, group submissions, late rules, checkpoints and capstones, using free models safely.

## Read first

- [Phase 04 overview](../phase-04-attendance/overview.md)
- `STTI Hub/stti-hub/supabase/functions/process-grading-queue/grading.ts` and `index.ts` (behaviour to match)
- `apps/api/src/services/ai/grading/grader.py`
- `apps/api/src/db/courses/assignments.py`

## Deliverables

| Path | Purpose | Step |
|---|---|---|
| `apps/api/src/services/ai/llm/provider.py` | fallback list | 05.01 |
| `apps/api/src/services/ai/redaction.py` | pure `redact(text, known_names)` | 05.01 |
| `apps/api/src/services/ai/quota.py` | daily counter | 05.01 |
| `apps/api/src/db/courses/assignments.py` | task type `REPOSITORY` | 05.02 |
| `apps/api/src/services/ai/grading/repository.py` | `fetch_repository(url) -> RepositoryMaterial \| RepositoryProblem` | 05.02 |
| `apps/web` assignment tools | link input and status | 05.02 |
| `apps/api/src/services/ai/grading/queue.py` | claim, retry, park | 05.03 |
| `apps/api/src/db/rubric_templates.py` | reusable criteria | 05.03 |
| `apps/web/app/orgs/[orgslug]/dash/grading/page.tsx` | queue with retry | 05.03 |
| `apps/api/src/services/classes/project_groups.py` | groups inside a class, random allocation | 05.04 |
| `apps/api/src/db/courses/assignments.py` | `group_mode`, `group_submission_id` | 05.04 |
| `apps/web` groups tab and student group page | manage and view | 05.04 |
| `apps/api/migrations/versions/<new>_assignment_due_at.py` | `due_at` timestamp, converted from `due_date` | 05.05 |
| `apps/api/src/services/courses/activities/lateness.py` | pure `lateness(submitted_at, due_at, rules, extension)` | 05.05 |
| `apps/web` assignment settings and gradebook | show penalties | 05.05 |
| `apps/api/src/db/courses/activities.py` details | `is_checkpoint`, `is_final` | 05.06 |
| `apps/api/src/services/courses/requirements.py` | `required_items(course)` | 05.06 |
| `apps/web` activity settings and capstone list | flags and view | 05.06 |

## Implementation steps (do not reorder)

1. [05.01 Free models, fallback and redaction](./05.01-free-models-fallback-and-redaction.md) (M): Use free OpenRouter models with an ordered fallback list, remove personal data and secrets before sending, and respect daily limits.
2. [05.02 Repository submission task](./05.02-repository-submission-task.md) (L): A new task type where the student submits a GitHub repository link and the server reads it safely.
3. [05.03 Repository grading queue and rubric templates](./05.03-repository-grading-queue-and-rubric-templates.md) (L): Grade repository submissions through the existing AI grading pipeline with retries, and let staff reuse rubrics.
4. [05.04 Group submissions](./05.04-group-submissions.md) (L): Let one submission belong to a project group and give every member the result.
5. [05.05 Deadlines, late work and extensions](./05.05-deadlines-late-work-and-extensions.md) (M): Replace free-text due dates with real times, add late penalties and per-student extensions.
6. [05.06 Checkpoints and capstones](./05.06-checkpoints-and-capstones.md) (M): Mark activities as checkpoints, quizzes or the final project so graduation rules can require them.
7. [05.07 Required exercises and mini projects](./05.07-required-exercises-and-mini-projects.md) (L): Required quizzes and mini projects must be handed in before later material opens; only mini projects count toward the course result.

## Edge cases

| Case | Required handling | Test | Step |
|---|---|---|---|
| All models fail | submission stays awaiting grading; staff see why | `all_models_failing_keeps_submission_pending` | 05.01 |
| Daily limit reached | queued, not failed | `quota_exhaustion_defers` | 05.01 |
| A listed model disappears | skipped; admin warned | `unknown_model_is_skipped` | 05.01 |
| Secret in a file | redacted | `redaction_removes_keys` | 05.01 |
| Name that is also a common word | redacted only as a whole word | `redaction_matches_whole_words` | 05.01 |
| Link to another host or with credentials | rejected before any request | `only_github_https_links_accepted` | 05.02 |
| Private or missing repository | student told to fix; no grade | `private_repo_allows_resubmission` | 05.02 |
| Empty repository | zero with reason | `empty_repo_scores_zero` | 05.02 |
| Huge repository | truncated by documented priority; note added | `large_repo_is_truncated_with_note` | 05.02 |
| Redirect to another host | not followed | `redirects_are_not_followed_off_host` | 05.02 |
| API rate limit | defer to reset time | `github_rate_limit_defers` | 05.02 |
| Push after submission | grade the recorded commit | `grading_uses_submitted_commit` | 05.02 |
| Submission text tells the model to give full marks | treated as data and noted for the teacher | `injection_attempt_does_not_change_score` | 05.03 |
| Model returns scores outside the rubric | rejected, retried | `out_of_range_scores_rejected` | 05.03 |
| Two workers claim one item | one wins | `queue_claim_is_exclusive` | 05.03 |
| Teacher grades while AI is running | teacher's grade stands | `manual_grade_is_not_overwritten` | 05.03 |
| Template edited later | existing assignments unchanged | `template_copy_is_independent` | 05.03 |
| Student with no group | told to ask staff; cannot submit | `ungrouped_student_cannot_submit` | 05.04 |
| Member moves group after submitting | keeps the grade from the group that submitted | `moved_member_keeps_grade` | 05.04 |
| Two members submit at once | one submission | `concurrent_group_submit_makes_one` | 05.04 |
| Odd class size for random groups | sizes within the allowed range, or an explanation | `allocation_respects_size_limits` | 05.04 |
| Member of another group reads it | 403 | `group_work_is_private` | 05.04 |
| Unparseable old value | listed in the migration report | `bad_due_date_is_reported` | 05.05 |
| Within grace period | on time | `grace_period_is_on_time` | 05.05 |
| Penalty larger than score | floor at zero and cap from rules | `penalty_is_capped` | 05.05 |
| Late not allowed | submission refused | `late_refused_when_disallowed` | 05.05 |
| Extension shorter than original | rejected | `extension_cannot_shorten` | 05.05 |
| Flagged activity unpublished | ignored until published | `unpublished_items_do_not_block` | 05.06 |
| No checkpoint exists but rules require all | rule counts as met and staff are warned | `empty_requirement_warns` | 05.06 |
| Flag removed after students completed | history kept | `unflagging_keeps_history` | 05.06 |

## Required tests

**05.01**

- `all_models_failing_keeps_submission_pending`: All models fail
- `quota_exhaustion_defers`: Daily limit reached
- `unknown_model_is_skipped`: A listed model disappears
- `redaction_removes_keys`: Secret in a file
- `redaction_matches_whole_words`: Name that is also a common word

**05.02**

- `only_github_https_links_accepted`: Link to another host or with credentials
- `private_repo_allows_resubmission`: Private or missing repository
- `empty_repo_scores_zero`: Empty repository
- `large_repo_is_truncated_with_note`: Huge repository
- `redirects_are_not_followed_off_host`: Redirect to another host
- `github_rate_limit_defers`: API rate limit
- `grading_uses_submitted_commit`: Push after submission

**05.03**

- `injection_attempt_does_not_change_score`: Submission text tells the model to give full marks
- `out_of_range_scores_rejected`: Model returns scores outside the rubric
- `queue_claim_is_exclusive`: Two workers claim one item
- `manual_grade_is_not_overwritten`: Teacher grades while AI is running
- `template_copy_is_independent`: Template edited later

**05.04**

- `ungrouped_student_cannot_submit`: Student with no group
- `moved_member_keeps_grade`: Member moves group after submitting
- `concurrent_group_submit_makes_one`: Two members submit at once
- `allocation_respects_size_limits`: Odd class size for random groups
- `group_work_is_private`: Member of another group reads it

**05.05**

- `bad_due_date_is_reported`: Unparseable old value
- `grace_period_is_on_time`: Within grace period
- `penalty_is_capped`: Penalty larger than score
- `late_refused_when_disallowed`: Late not allowed
- `extension_cannot_shorten`: Extension shorter than original

**05.06**

- `unpublished_items_do_not_block`: Flagged activity unpublished
- `empty_requirement_warns`: No checkpoint exists but rules require all
- `unflagging_keeps_history`: Flag removed after students completed


## Phase rules

- Never send unredacted student work to a model.
- No code execution of student repositories.
- AI never overrides a human grade.

## Definition of done

- [ ] Repository, group, deadline, checkpoint and required-exercise features work
- [ ] AI grading proven on free models with limits
- [ ] All tests green
