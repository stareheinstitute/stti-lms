"""Which activities does unfinished required work lock?

Pure rules, no database. The activities of a course are given in course order.
A required activity the learner has not submitted (and has no override for)
locks every activity after it, but never itself: the learner must be able to
open the exercise they are asked to hand in.
"""

from dataclasses import dataclass
from typing import Optional, Sequence


@dataclass(frozen=True)
class GateItem:
    activity_id: int
    activity_uuid: str
    name: str
    required: bool = False


def first_blocking_item(ordered: Sequence[GateItem], submitted_ids: set[int], overridden_ids: set[int]) -> Optional[GateItem]:
    """The first required activity still to hand in, or ``None`` when nothing blocks."""
    for item in ordered:
        if item.required and item.activity_id not in submitted_ids and item.activity_id not in overridden_ids:
            return item
    return None


def blockers_by_activity(ordered: Sequence[GateItem], submitted_ids: set[int], overridden_ids: set[int]) -> dict[int, GateItem]:
    """For each locked activity, the required activity that locks it.

    Every activity after the first unfinished required one is locked by it; a
    later unfinished required activity is locked too, and is named by the
    first, because that is the one to hand in first.
    """
    blocker = first_blocking_item(ordered, submitted_ids, overridden_ids)
    if blocker is None:
        return {}
    locked: dict[int, GateItem] = {}
    passed_blocker = False
    for item in ordered:
        if passed_blocker:
            locked[item.activity_id] = blocker
        elif item.activity_id == blocker.activity_id:
            passed_blocker = True
    return locked
