"""Decides whether one enrollment meets its graduation rules, and says why not.

``evaluate`` is the only place the rules are applied. The checklist a student
sees, the staff eligibility table and certificate issuance all call it, so they
can never disagree. It is pure: the caller gathers ``Evidence`` (see
``services/classes/completion.py``) and nothing here touches the database, the
clock or the network.

Conventions that keep graduation from being blocked by the rules themselves:

* A rule with nothing to apply to (checkpoints required, none marked) counts as
  met and adds a warning for staff.
* An attendance rule in a class without live classes is ignored, with a warning.
* A rule that needs a number we do not have (attendance with no counted
  session, a minimum score with nothing graded) is NOT met, with the reason.
* Thresholds are inclusive; attendance is compared as an exact fraction.
"""

from dataclasses import dataclass, field
from typing import Optional

from src.services.attendance.summary import AttendanceSummary


@dataclass(frozen=True)
class Tally:
    """How many of a kind of work the learner has done, out of how many exist."""

    done: int
    total: int

    @property
    def complete(self) -> bool:
        return self.done >= self.total


@dataclass(frozen=True)
class ElectiveTally:
    """A path: every required course, plus ``electives_needed`` of the optional ones."""

    required: Tally
    electives_done: int
    electives_needed: int


@dataclass(frozen=True)
class Evidence:
    lessons: Tally
    checkpoints: Tally
    quizzes: Tally
    assignments: Tally
    finals: Tally
    #: Weighted course result in percent; None until a required project is graded.
    overall_percent: Optional[float] = None
    attendance: Optional[AttendanceSummary] = None
    #: Whether the class runs live sessions at all (``delivery.live_classes``).
    live_classes: bool = False
    electives: Optional[ElectiveTally] = None


@dataclass(frozen=True)
class ChecklistItem:
    #: Stable key a screen can link from: lessons, checkpoints, quizzes, assignments,
    #: final, overall, attendance, electives.
    key: str
    label: str
    met: bool
    #: What is missing, or what was achieved. Always written for a student.
    detail: str
    #: The rule does not apply here (counts as met).
    ignored: bool = False


@dataclass(frozen=True)
class Checklist:
    items: tuple[ChecklistItem, ...]
    #: For staff only: rules that could not be applied as written.
    warnings: tuple[str, ...] = field(default_factory=tuple)

    @property
    def eligible(self) -> bool:
        return all(item.met for item in self.items)

    @property
    def unmet(self) -> tuple[ChecklistItem, ...]:
        return tuple(item for item in self.items if not item.met)


def _count_rule(key: str, label: str, tally: Tally, warnings: list[str], nothing_marked: str) -> ChecklistItem:
    if tally.total == 0:
        warnings.append(nothing_marked)
        return ChecklistItem(key, label, True, "Nothing to do here", ignored=True)
    left = tally.total - tally.done
    detail = f"{tally.done} of {tally.total} done" if left <= 0 else f"{left} still to do ({tally.done} of {tally.total} done)"
    return ChecklistItem(key, label, tally.complete, detail)


def _lessons(rules: dict, e: Evidence) -> Optional[ChecklistItem]:
    if not rules.get("require_all_lessons"):
        return None
    if e.lessons.total == 0:
        # A course with no published lessons can never be "completed".
        return ChecklistItem("lessons", "Finish every lesson", False, "The course has no published lessons yet")
    left = e.lessons.total - e.lessons.done
    detail = f"{e.lessons.done} of {e.lessons.total} lessons done" + (f", {left} to go" if left > 0 else "")
    return ChecklistItem("lessons", "Finish every lesson", e.lessons.complete, detail)


def _overall(rules: dict, e: Evidence) -> Optional[ChecklistItem]:
    minimum = rules.get("min_overall_percent")
    if minimum is None:
        return None
    label = f"Reach an overall score of {minimum}%"
    if e.overall_percent is None:
        return ChecklistItem("overall", label, False, "No required project has been graded yet")
    return ChecklistItem("overall", label, e.overall_percent >= minimum, f"Your score is {e.overall_percent:g}%")


def _attendance(rules: dict, e: Evidence, warnings: list[str]) -> Optional[ChecklistItem]:
    minimum = rules.get("min_attendance_percent")
    if minimum is None:
        return None
    label = f"Attend at least {minimum}% of sessions"
    if not e.live_classes:
        warnings.append("The rules ask for attendance, but this class has no live classes, so the rule is ignored.")
        return ChecklistItem("attendance", label, True, "Not applicable: this class has no live sessions", ignored=True)
    if e.attendance is None or e.attendance.rate is None:
        return ChecklistItem("attendance", label, False, "No attendance could be counted yet")
    shown = f"{e.attendance.percent:.1f}%"
    return ChecklistItem("attendance", label, e.attendance.meets(minimum), f"Your attendance is {shown}")


def _electives(e: Evidence) -> Optional[ChecklistItem]:
    if e.electives is None:
        return None
    path = e.electives
    required_left = path.required.total - path.required.done
    elective_left = max(0, path.electives_needed - path.electives_done)
    met = required_left <= 0 and elective_left == 0
    parts = []
    if required_left > 0:
        parts.append(f"{required_left} required course{'s' if required_left != 1 else ''} to finish")
    if elective_left > 0:
        parts.append(f"{elective_left} more elective{'s' if elective_left != 1 else ''} to choose and finish")
    return ChecklistItem("electives", "Finish the required courses and your electives", met, ", ".join(parts) or "All done")


def evaluate(rules: dict, evidence: Evidence) -> Checklist:
    """Apply ``rules`` (the graduation group of an enrollment's snapshot) to ``evidence``.

    Returns every item that applies, met or not. ``allow_early`` is not judged
    here: it decides *when* a certificate may be issued (see
    ``completion.issue_allowed_now``), not whether the work is done.
    """
    warnings: list[str] = []
    items: list[Optional[ChecklistItem]] = [
        _lessons(rules, evidence),
        _count_rule("checkpoints", "Pass the checkpoints", evidence.checkpoints, warnings,
                    "The graduation rules require checkpoints, but this course has none marked.")
        if rules.get("require_checkpoints") else None,
        _count_rule("quizzes", "Complete the quizzes", evidence.quizzes, warnings,
                    "The graduation rules require quizzes, but this course has none.")
        if rules.get("require_quizzes") else None,
        _count_rule("assignments", "Hand in the assignments", evidence.assignments, warnings,
                    "The graduation rules require assignments, but this course has none required.")
        if rules.get("require_assignments") else None,
        _count_rule("final", "Complete the final project", evidence.finals, warnings,
                    "The graduation rules require a final project, but this course has none marked.")
        if rules.get("require_final") else None,
        _overall(rules, evidence),
        _attendance(rules, evidence, warnings),
        _electives(evidence),
    ]
    return Checklist(tuple(i for i in items if i is not None), tuple(warnings))
