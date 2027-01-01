"""Tests for ``services.rules.graduation.evaluate``: pure, no database."""

from fractions import Fraction

import pytest

from src.services.attendance.summary import AttendanceSummary
from src.services.rules.graduation import ElectiveTally, Evidence, Tally, evaluate


def _done(total: int = 3) -> Tally:
    return Tally(total, total)


def _evidence(**overrides) -> Evidence:
    base = dict(
        lessons=_done(10), checkpoints=_done(2), quizzes=_done(2), assignments=_done(3), finals=_done(1),
        overall_percent=80.0, attendance=None, live_classes=False, electives=None,
    )
    base.update(overrides)
    return Evidence(**base)


def _attendance(attended: int, absent: int) -> AttendanceSummary:
    counted = attended + absent
    rate = Fraction(attended, counted) if counted else None
    return AttendanceSummary(attended=attended, absent=absent, excused_excluded=0, unmarked=0, rate=rate)


ALL_DEFAULT_RULES = {
    "require_all_lessons": True, "require_checkpoints": True, "require_quizzes": True,
    "require_assignments": True, "require_final": True,
    "min_attendance_percent": None, "min_overall_percent": None,
}


def _item(checklist, key):
    return next(i for i in checklist.items if i.key == key)


def test_default_rules_are_met_when_everything_is_done():
    checklist = evaluate(ALL_DEFAULT_RULES, _evidence())

    assert checklist.eligible is True
    assert checklist.warnings == ()


@pytest.mark.parametrize("field,key", [
    ("lessons", "lessons"), ("checkpoints", "checkpoints"), ("quizzes", "quizzes"),
    ("assignments", "assignments"), ("finals", "final"),
])
def test_each_count_rule_alone_blocks_graduation_when_unfinished(field, key):
    evidence = _evidence(**{field: Tally(1, 4)})

    checklist = evaluate(ALL_DEFAULT_RULES, evidence)

    assert checklist.eligible is False
    assert [i.key for i in checklist.unmet] == [key]
    assert "3" in _item(checklist, key).detail


def test_a_switched_off_rule_does_not_appear():
    rules = {**ALL_DEFAULT_RULES, "require_quizzes": False}

    checklist = evaluate(rules, _evidence(quizzes=Tally(0, 5)))

    assert checklist.eligible is True
    assert "quizzes" not in [i.key for i in checklist.items]


def test_required_kind_with_nothing_marked_counts_as_met_and_warns_staff():
    checklist = evaluate(ALL_DEFAULT_RULES, _evidence(checkpoints=Tally(0, 0)))

    assert checklist.eligible is True
    assert _item(checklist, "checkpoints").ignored is True
    assert any("checkpoints" in w for w in checklist.warnings)


def test_course_with_no_published_lessons_can_not_be_completed():
    checklist = evaluate(ALL_DEFAULT_RULES, _evidence(lessons=Tally(0, 0)))

    assert checklist.eligible is False
    assert "no published lessons" in _item(checklist, "lessons").detail


def test_missing_attendance_is_not_met():
    rules = {**ALL_DEFAULT_RULES, "min_attendance_percent": 85}

    checklist = evaluate(rules, _evidence(live_classes=True, attendance=None))

    assert _item(checklist, "attendance").met is False
    assert "No attendance" in _item(checklist, "attendance").detail


def test_attendance_with_no_counted_session_is_not_met():
    rules = {**ALL_DEFAULT_RULES, "min_attendance_percent": 85}

    checklist = evaluate(rules, _evidence(live_classes=True, attendance=_attendance(0, 0)))

    assert _item(checklist, "attendance").met is False


def test_threshold_is_inclusive():
    rules = {**ALL_DEFAULT_RULES, "min_attendance_percent": 85}
    exactly_85 = _attendance(17, 3)
    just_under = _attendance(84, 16)

    at = evaluate(rules, _evidence(live_classes=True, attendance=exactly_85))
    under = evaluate(rules, _evidence(live_classes=True, attendance=just_under))

    assert _item(at, "attendance").met is True
    assert _item(under, "attendance").met is False


def test_attendance_rule_ignored_without_live_classes():
    rules = {**ALL_DEFAULT_RULES, "min_attendance_percent": 85}

    checklist = evaluate(rules, _evidence(live_classes=False, attendance=None))

    assert checklist.eligible is True
    assert _item(checklist, "attendance").ignored is True
    assert any("no live classes" in w for w in checklist.warnings)


def test_overall_score_threshold_is_inclusive_and_needs_a_graded_project():
    rules = {**ALL_DEFAULT_RULES, "min_overall_percent": 60}

    exactly = evaluate(rules, _evidence(overall_percent=60.0))
    below = evaluate(rules, _evidence(overall_percent=59.9))
    ungraded = evaluate(rules, _evidence(overall_percent=None))

    assert _item(exactly, "overall").met is True
    assert _item(below, "overall").met is False
    assert _item(ungraded, "overall").met is False
    assert "graded" in _item(ungraded, "overall").detail


def test_electives_count_is_enforced():
    path = ElectiveTally(required=Tally(3, 3), electives_done=1, electives_needed=2)

    short = evaluate(ALL_DEFAULT_RULES, _evidence(electives=path))
    enough = evaluate(ALL_DEFAULT_RULES, _evidence(electives=ElectiveTally(Tally(3, 3), 2, 2)))
    missing_required = evaluate(ALL_DEFAULT_RULES, _evidence(electives=ElectiveTally(Tally(2, 3), 2, 2)))

    assert _item(short, "electives").met is False
    assert "1 more elective" in _item(short, "electives").detail
    assert _item(enough, "electives").met is True
    assert _item(missing_required, "electives").met is False
    assert "1 required course" in _item(missing_required, "electives").detail


def test_all_rules_combined_report_every_unmet_item_together():
    rules = {**ALL_DEFAULT_RULES, "min_attendance_percent": 85, "min_overall_percent": 70}
    evidence = _evidence(
        lessons=Tally(9, 10), overall_percent=65.0, live_classes=True, attendance=_attendance(8, 2),
    )

    checklist = evaluate(rules, evidence)

    assert [i.key for i in checklist.unmet] == ["lessons", "overall", "attendance"]
