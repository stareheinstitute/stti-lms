"""
Which members were active in a calendar month.

Active = seen on at least ``ACTIVE_DAYS_THRESHOLD`` distinct UTC days (see
src/db/user_activity.py).
"""

from datetime import date, datetime, timezone

from sqlmodel import select, func
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.user_activity import UserActivityDay


# A user must be seen on at least this many distinct days in the month to count.
ACTIVE_DAYS_THRESHOLD = 2


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    """Return (start inclusive, end exclusive) UTC dates for a calendar month."""
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)
    return start, end


def current_utc_year_month() -> tuple[int, int]:
    now = datetime.now(timezone.utc)
    return now.year, now.month


async def get_visit_days_for_users(
    org_id: int,
    user_ids: list[int],
    year: int,
    month: int,
    db_session: AsyncSession,
) -> dict[int, int]:
    """Distinct activity-day count in the month for a specific set of users."""
    if not user_ids:
        return {}
    start, end = _month_bounds(year, month)
    stmt = (
        select(UserActivityDay.user_id, func.count(UserActivityDay.id))
        .where(
            UserActivityDay.org_id == org_id,
            UserActivityDay.user_id.in_(user_ids),
            UserActivityDay.activity_date >= start,
            UserActivityDay.activity_date < end,
        )
        .group_by(UserActivityDay.user_id)
    )
    rows = (await db_session.execute(stmt)).all()
    return {int(uid): int(days) for uid, days in rows}
