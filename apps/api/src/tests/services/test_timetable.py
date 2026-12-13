"""Turning weekly rules into dated meetings (03.01). Pure: no database."""

from dataclasses import dataclass
from datetime import date, time
from typing import Optional

from src.services.classes.timetable import days_off, expand_timetable


@dataclass
class Rule:
    id: int
    weekday: int
    starts_at_local: time
    duration_minutes: int
    valid_from: Optional[date] = None
    valid_until: Optional[date] = None


@dataclass
class Off:
    scope: str
    kind: str
    starts_on: date
    ends_on: date
    intake_id: Optional[int] = None
    class_id: Optional[int] = None


def test_overnight_session_expands_correctly():
    friday_late = Rule(id=1, weekday=4, starts_at_local=time(23, 0), duration_minutes=120)

    [slot] = expand_timetable([friday_late], "Africa/Nairobi", date(2027, 3, 12), date(2027, 3, 12))

    # Nairobi is UTC+3: 23:00 Friday is 20:00Z, and two hours later it is Saturday 01:00 local.
    assert slot.starts_at.isoformat() == "2027-03-12T20:00:00+00:00"
    assert slot.ends_at.isoformat() == "2027-03-12T22:00:00+00:00"
    assert slot.ends_at.astimezone(__import__("zoneinfo").ZoneInfo("Africa/Nairobi")).date() == date(2027, 3, 13)


def test_local_time_is_stable_across_dst():
    sunday_nine = Rule(id=1, weekday=6, starts_at_local=time(9, 0), duration_minutes=60)

    slots = expand_timetable([sunday_nine], "America/New_York", date(2027, 3, 7), date(2027, 3, 21))

    # New York springs forward on 14 March 2027: 09:00 is 14:00Z before, 13:00Z after.
    assert [s.starts_at.isoformat() for s in slots] == [
        "2027-03-07T14:00:00+00:00",
        "2027-03-14T13:00:00+00:00",
        "2027-03-21T13:00:00+00:00",
    ]


def test_duplicate_slots_merge():
    first = Rule(id=1, weekday=0, starts_at_local=time(9, 0), duration_minutes=60)
    longer_twin = Rule(id=2, weekday=0, starts_at_local=time(9, 0), duration_minutes=90)

    slots = expand_timetable([longer_twin, first], "Africa/Nairobi", date(2027, 3, 8), date(2027, 3, 8))

    assert len(slots) == 1
    assert slots[0].rule_id == 1
    assert (slots[0].ends_at - slots[0].starts_at).total_seconds() == 90 * 60


def test_a_rule_only_runs_inside_its_validity_window():
    rule = Rule(id=1, weekday=0, starts_at_local=time(9, 0), duration_minutes=60,
                valid_from=date(2027, 3, 15), valid_until=date(2027, 3, 22))

    slots = expand_timetable([rule], "Africa/Nairobi", date(2027, 3, 1), date(2027, 3, 31))

    assert [s.starts_at.date().isoformat() for s in slots] == ["2027-03-15", "2027-03-22"]


def test_a_class_can_meet_on_a_day_the_institute_is_closed():
    closed = Off(scope="org", kind="holiday", starts_on=date(2027, 3, 8), ends_on=date(2027, 3, 10))
    we_meet = Off(scope="class", kind="open", starts_on=date(2027, 3, 9), ends_on=date(2027, 3, 9), class_id=7)

    off = days_off([closed, we_meet], intake_id=None, class_id=7)

    assert off == {date(2027, 3, 8), date(2027, 3, 10)}


def test_other_intakes_and_classes_holidays_do_not_apply():
    other_intake = Off(scope="intake", kind="holiday", starts_on=date(2027, 4, 1), ends_on=date(2027, 4, 1), intake_id=2)
    other_class = Off(scope="class", kind="holiday", starts_on=date(2027, 4, 2), ends_on=date(2027, 4, 2), class_id=8)
    own_intake = Off(scope="intake", kind="holiday", starts_on=date(2027, 4, 3), ends_on=date(2027, 4, 3), intake_id=1)

    off = days_off([other_intake, other_class, own_intake], intake_id=1, class_id=7)

    assert off == {date(2027, 4, 3)}
