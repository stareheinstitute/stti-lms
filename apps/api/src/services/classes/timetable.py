"""Turning weekly rules into dated meetings. Pure: no database, no clock.

Rules are written in the class's local time ("Tuesdays at 09:00"), so the
meeting stays at 09:00 on the wall clock when the zone changes its offset for
daylight saving. Results are UTC.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable, Optional, Protocol
from zoneinfo import ZoneInfo

# No rule or exception may reach further than this from a date.
MAX_SPAN_DAYS = 400


class RuleLike(Protocol):
    id: Optional[int]
    weekday: int
    starts_at_local: time
    duration_minutes: int
    valid_from: Optional[date]
    valid_until: Optional[date]


class ExceptionLike(Protocol):
    scope: str
    kind: str
    intake_id: Optional[int]
    class_id: Optional[int]
    starts_on: date
    ends_on: date


@dataclass(frozen=True)
class Slot:
    """One meeting a timetable produces. ``starts_at`` and ``ends_at`` are UTC."""

    starts_at: datetime
    ends_at: datetime
    rule_id: Optional[int]


def _utc(local_day: date, local_time: time, zone: ZoneInfo) -> datetime:
    return datetime.combine(local_day, local_time, tzinfo=zone).astimezone(timezone.utc)


def expand_timetable(rules: Iterable[RuleLike], zone_name: str, first_day: date, last_day: date) -> list[Slot]:
    """Every meeting the rules produce on local dates ``first_day`` to ``last_day``
    inclusive, earliest first.

    A meeting that runs past midnight ends on the next day. Two rules that start
    at the same moment make one meeting, which runs until the later of the two
    ends and keeps the lower rule id.
    """
    if last_day < first_day:
        return []
    last_day = min(last_day, first_day + timedelta(days=MAX_SPAN_DAYS))
    zone = ZoneInfo(zone_name)
    merged: dict[datetime, Slot] = {}
    for rule in sorted(rules, key=lambda r: (r.id is None, r.id or 0)):
        start_day = max(first_day, rule.valid_from or first_day)
        end_day = min(last_day, rule.valid_until or last_day)
        day = start_day + timedelta(days=(rule.weekday - start_day.weekday()) % 7)
        while day <= end_day:
            starts_at = _utc(day, rule.starts_at_local, zone)
            # The end is worked out on the wall clock too, so a meeting that
            # spans a clock change still ends when the clock says it should.
            local_end = datetime.combine(day, rule.starts_at_local) + timedelta(minutes=rule.duration_minutes)
            ends_at = local_end.replace(tzinfo=zone).astimezone(timezone.utc)
            known = merged.get(starts_at)
            if known is None:
                merged[starts_at] = Slot(starts_at, ends_at, rule.id)
            elif ends_at > known.ends_at:
                merged[starts_at] = Slot(starts_at, ends_at, known.rule_id)
            day += timedelta(days=7)
    return [merged[start] for start in sorted(merged)]


def _days(exception: ExceptionLike) -> set[date]:
    span = min((exception.ends_on - exception.starts_on).days, MAX_SPAN_DAYS)
    return {exception.starts_on + timedelta(days=offset) for offset in range(span + 1)}


def days_off(exceptions: Iterable[ExceptionLike], intake_id: Optional[int], class_id: int) -> set[date]:
    """The dates a class does not meet.

    Institute holidays, holidays of the class's intake and the class's own
    holidays are days off; the class's own ``open`` days then win over all of
    them, so a class can meet on a day the institute is closed.
    """
    off: set[date] = set()
    open_days: set[date] = set()
    for exception in exceptions:
        applies = (
            exception.scope == "org"
            or (exception.scope == "intake" and exception.intake_id == intake_id and intake_id is not None)
            or (exception.scope == "class" and exception.class_id == class_id)
        )
        if not applies:
            continue
        if exception.kind == "open" and exception.scope == "class":
            open_days |= _days(exception)
        elif exception.kind == "holiday":
            off |= _days(exception)
    return off - open_days
