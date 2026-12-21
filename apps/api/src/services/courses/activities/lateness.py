"""When is a hand-in late, and what does that cost the learner?

Pure rules, no database. ``lateness`` compares the hand-in time with the
deadline (the later of the assignment's due time and the learner's extension),
forgives the grace period, and returns whether the hand-in is refused, or how
many minutes late it is and the percentage taken off. Rules come from the late
work rules the learner's enrollment was made under.

All times are timezone-aware UTC. Old deadlines were free text; ``legacy_deadline``
reads them with the same rules the system always used, and
``convert_legacy_due_dates`` lists the ones it cannot read so nobody is locked
out or silently given a different date.
"""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

MINUTES_PER_DAY = 24 * 60


@dataclass(frozen=True)
class LateRules:
    allow_late: bool = False
    grace_minutes: int = 1
    penalty_percent_per_day: int = 0
    max_penalty_percent: int = 100

    @classmethod
    def from_snapshot(cls, snapshot: Optional[dict]) -> "LateRules":
        known = {k: v for k, v in (snapshot or {}).items() if k in cls.__dataclass_fields__}
        return cls(**known)


@dataclass(frozen=True)
class Lateness:
    refused: bool = False
    late_minutes: int = 0
    penalty_percent: int = 0

    @property
    def on_time(self) -> bool:
        return not self.refused and self.late_minutes == 0


def lateness(
    submitted_at: datetime, due_at: Optional[datetime], rules: LateRules, extension_until: Optional[datetime] = None
) -> Lateness:
    """The verdict for a hand-in made at ``submitted_at``. No deadline means never late."""
    if due_at is None:
        return Lateness()
    deadline = max(due_at, extension_until) if extension_until else due_at
    minutes_over = (submitted_at - deadline).total_seconds() / 60
    if minutes_over <= rules.grace_minutes:
        return Lateness()
    if not rules.allow_late:
        return Lateness(refused=True)
    late_minutes = math.ceil(minutes_over)
    days_started = math.ceil(late_minutes / MINUTES_PER_DAY)
    penalty = min(rules.max_penalty_percent, rules.penalty_percent_per_day * days_started, 100)
    return Lateness(late_minutes=late_minutes, penalty_percent=penalty)


def deadline_state(
    now: datetime, due_at: Optional[datetime], rules: LateRules, extension_until: Optional[datetime] = None
) -> dict:
    """What a learner is told about the deadline right now.

    ``state`` is ``no_deadline``, ``open`` (on time), ``late`` (still accepted,
    at ``penalty_percent`` off if handed in now) or ``closed`` (refused). The
    learner screen follows this verdict instead of re-deriving the rules.
    """
    verdict = lateness(now, due_at, rules, extension_until)
    state = "no_deadline" if due_at is None else "closed" if verdict.refused else "open" if verdict.on_time else "late"
    effective = max(due_at, extension_until) if due_at and extension_until else due_at
    return {
        "state": state,
        "due_at": due_at.isoformat() if due_at else None,
        "extended_until": extension_until.isoformat() if extension_until else None,
        "deadline": effective.isoformat() if effective else None,
        "late_minutes": verdict.late_minutes,
        "penalty_percent": verdict.penalty_percent,
        "max_penalty_percent": rules.max_penalty_percent if rules.allow_late else 0,
    }


def apply_penalty(score: int, penalty_percent: int) -> int:
    """``score`` less ``penalty_percent`` percent, never below zero."""
    return max(0, round(score * (100 - min(max(penalty_percent, 0), 100)) / 100))


def validate_extension(due_at: Optional[datetime], extended_until: datetime) -> None:
    """An extension only ever moves the deadline later. Raises ``ValueError``."""
    if due_at is not None and extended_until <= due_at:
        raise ValueError("An extension must be later than the original deadline")


def legacy_deadline(raw: Optional[str]) -> Optional[datetime]:
    """Read an old free-text due date. ``None`` for empty or unreadable text.

    A date with no time means the end of that day. A time with no zone is read
    in the server's local zone, as it always was.
    """
    if not raw or not str(raw).strip():
        return None
    text = str(raw).strip()
    try:
        parsed = datetime.fromisoformat(text)
    except (ValueError, TypeError):
        return None
    if "T" not in text and ":" not in text:
        parsed = parsed + timedelta(days=1)
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed.astimezone(timezone.utc)


def convert_legacy_due_dates(rows: Iterable[tuple[int, Optional[str]]]) -> tuple[dict[int, datetime], list[tuple[int, str]]]:
    """(assignment id -> due time, [(assignment id, text that could not be read)])."""
    converted: dict[int, datetime] = {}
    unreadable: list[tuple[int, str]] = []
    for assignment_id, raw in rows:
        if not raw or not str(raw).strip():
            continue
        due = legacy_deadline(raw)
        if due is None:
            unreadable.append((assignment_id, str(raw)))
        else:
            converted[assignment_id] = due
    return converted, unreadable


def deadline_of(assignment) -> Optional[datetime]:
    """The assignment's deadline: its due time, else its readable old due date."""
    due_at = getattr(assignment, "due_at", None)
    if due_at is not None:
        return due_at if due_at.tzinfo else due_at.replace(tzinfo=timezone.utc)
    return legacy_deadline(getattr(assignment, "due_date", None))


def is_past_due(assignment, now: Optional[datetime] = None) -> bool:
    """For readers (calendars, reports) that only need yes or no, without a learner."""
    due = deadline_of(assignment)
    return due is not None and due < (now or datetime.now(timezone.utc))
