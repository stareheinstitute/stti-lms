"""The one conversion from earned points to a percentage.

Assignments are marked in raw points out of the sum of their tasks' maximums,
whatever grading type they display (letters, GPA, pass or fail). Gradebooks,
progress pages, dashboards and the course result all convert through
``percent_of`` so the same performance is never shown as two different numbers.
A percentage is ``None`` ("no score") when nothing can be worked out; it is never
turned into 0.
"""

from typing import Optional


def percent_of(points: Optional[float], maximum: Optional[float]) -> Optional[float]:
    """``points`` as a percentage of ``maximum``, clamped to 0..100. Not rounded: callers round for display only."""
    if points is None or maximum is None or maximum <= 0:
        return None
    return min(100.0, max(0.0, 100.0 * points / maximum))
