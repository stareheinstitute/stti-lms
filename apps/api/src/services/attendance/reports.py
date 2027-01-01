"""Attendance as CSV, streamed so a big class and a long term never sit in memory."""

import csv
import io
from datetime import datetime
from typing import AsyncIterator, Optional

from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import TeachingClass
from src.services.attendance.standings import all_standings, counted_sessions

_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value) -> str:
    """Text a spreadsheet will show, never run: a leading formula character gets an apostrophe."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(_FORMULA_STARTS) else text


def csv_line(cells: list) -> str:
    out = io.StringIO()
    csv.writer(out).writerow([safe_cell(c) for c in cells])
    return out.getvalue()


def _percent(summary) -> str:
    return "" if summary.percent is None else f"{summary.percent:.1f}"


async def class_report_csv(db: AsyncSession, klass: TeachingClass, now: Optional[datetime] = None) -> AsyncIterator[str]:
    """One row per student: name, email, totals, then one column per counted session."""
    sessions = await counted_sessions(db, klass)
    yield csv_line(
        ["Name", "Email", "Attended", "Absent", "Excused (left out)", "Unmarked", "Rate %"]
        + [s.starts_at.strftime("%Y-%m-%d %H:%M") + " UTC" + (f" {s.title}" if s.title else "") for s in sessions]
    )
    async for page in all_standings(db, klass, now):
        for row in page:
            summary = row["summary"]
            yield csv_line(
                [row["name"], row["email"], summary.attended, summary.absent, summary.excused_excluded, summary.unmarked, _percent(summary)]
                + [row["marks"].get(s.id, "") for s in sessions]
            )
