"""The course result a learner has earned from mini projects.

Quizzes are practice and never enter it. Each graded mini project carries a
weight; the result is their weighted average. A project that has not been
graded yet is left out rather than counted as zero, and with nothing graded
there is no result at all (``None``), which screens show as "not available".
"""

from dataclasses import dataclass
from typing import Iterable, Optional


@dataclass(frozen=True)
class ProjectScore:
    weight: int
    percent: Optional[float]  # None until the project is graded


def course_result(projects: Iterable[ProjectScore]) -> Optional[float]:
    graded = [p for p in projects if p.percent is not None and p.weight > 0]
    total_weight = sum(p.weight for p in graded)
    if total_weight == 0:
        return None
    return round(sum(p.weight * p.percent for p in graded) / total_weight, 1)
