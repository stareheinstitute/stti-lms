"""Staff adding many students at once, by address or from a CSV file."""

from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.users import User
from src.security.org_auth import get_user_org
from src.services.classes.access import require_class_staff
from src.services.classes.enrollment import enroll, find_enrollment
from src.services.usergroups.bulk import parse_member_csv

MAX_ADDRESSES = 500


async def add_students(db: AsyncSession, user_id: int, class_uuid: str, emails: list[str], source: str = "staff") -> list[dict]:
    """Enrol everyone at these addresses; one result per address, so a bad row
    never stops the rest."""
    klass = await require_class_staff(db, user_id, class_uuid)
    wanted = list(dict.fromkeys(e.strip().lower() for e in emails if e.strip()))
    if len(wanted) > MAX_ADDRESSES:
        raise HTTPException(status_code=422, detail=f"Add at most {MAX_ADDRESSES} people at a time")
    found = (await db.execute(select(User.email, User.id).where(func.lower(col(User.email)).in_(wanted)))).all()
    ids = {email.lower(): found_id for email, found_id in found}
    org_id = klass.org_id
    results = []
    for email in wanted:
        student_id = ids.get(email)
        if student_id is None or await get_user_org(student_id, org_id, db) is None:
            results.append({"email": email, "result": "not_a_member"})
            continue
        existing = await find_enrollment(db, klass.id, student_id)
        if existing is not None and existing.status != "withdrawn":
            results.append({"email": email, "result": "already_in_class"})
            continue
        try:
            await enroll(db, klass, student_id, source, actor_id=user_id)
        except HTTPException as refused:
            results.append({"email": email, "result": "refused", "reason": refused.detail})
        else:
            results.append({"email": email, "result": "added"})
        await db.refresh(klass)
    return results


async def import_students(db: AsyncSession, user_id: int, class_uuid: str, csv_text: str) -> list[dict]:
    """The member-import CSV (a header row with an ``email`` column)."""
    emails = [row.get("email", "") for row in parse_member_csv(csv_text)]
    return await add_students(db, user_id, class_uuid, emails, source="import")
