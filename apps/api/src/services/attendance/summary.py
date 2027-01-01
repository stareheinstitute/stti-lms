"""The one place an attendance rate is worked out.

Every screen, report and graduation rule calls ``attendance_summary``; nothing
else may divide attended by held. The function is pure: it takes facts already
loaded and returns a verdict, so it can be tested without a database.

A student's rate is ``attended / counted`` over the sessions that have ended,
were not cancelled, are flagged to count and began after the student joined.
A session nobody marked is *unmarked*: it is shown to staff but is neither
attended nor absent, so a forgotten roster never counts against students.
The rate is ``None`` ("not available") when nothing is counted, never 0 or 100.
"""

from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction
from typing import Iterable, Mapping, Optional


@dataclass(frozen=True)
class SessionFact:
    session_id: int
    starts_at: datetime
    ends_at: datetime
    cancelled: bool
    counts_for_attendance: bool


@dataclass(frozen=True)
class AttendanceRules:
    """The ``attendance`` rule group. ``excused`` is excluded | attended | absent."""

    counts_as_attended: tuple[str, ...] = ("present", "late")
    excused: str = "excluded"

    @staticmethod
    def from_settings(group: Mapping) -> "AttendanceRules":
        return AttendanceRules(tuple(group["counts_as_attended"]), group["excused"])


@dataclass(frozen=True)
class AttendanceSummary:
    attended: int
    absent: int
    excused_excluded: int
    unmarked: int
    #: Exact fraction, or None when no session could be judged.
    rate: Optional[Fraction]

    @property
    def counted(self) -> int:
        return self.attended + self.absent

    @property
    def percent(self) -> Optional[float]:
        """For display only. Decide with ``meets`` so rounding never changes a verdict."""
        return None if self.rate is None else float(self.rate * 100)

    def meets(self, minimum_percent: Optional[int]) -> bool:
        """Whether the exact rate reaches ``minimum_percent``; no minimum is always met."""
        if minimum_percent is None:
            return True
        return self.rate is not None and self.rate * 100 >= minimum_percent


def judge_mark(status: str, rules: AttendanceRules) -> Optional[bool]:
    """True attended, False absent, None left out of the rate."""
    if status == "excused":
        return {"attended": True, "absent": False}.get(rules.excused)
    return status in rules.counts_as_attended


def attendance_summary(
    marks: Mapping[int, str],
    sessions: Iterable[SessionFact],
    rules: AttendanceRules,
    *,
    joined_at: datetime,
    now: datetime,
) -> AttendanceSummary:
    """``marks`` maps session id to the student's recorded status."""
    attended = absent = excluded = unmarked = 0
    for session in sessions:
        if session.cancelled or not session.counts_for_attendance:
            continue
        if session.ends_at > now or session.starts_at < joined_at:
            continue
        status = marks.get(session.session_id)
        if status is None:
            unmarked += 1
            continue
        verdict = judge_mark(status, rules)
        if verdict is None:
            excluded += 1
        elif verdict:
            attended += 1
        else:
            absent += 1
    counted = attended + absent
    return AttendanceSummary(attended, absent, excluded, unmarked, Fraction(attended, counted) if counted else None)
