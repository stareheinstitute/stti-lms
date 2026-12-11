"""Class representatives: students the staff trust with a few extra jobs."""

from fastapi import HTTPException
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import ClassRep
from src.services.classes.access import require_class_staff
from src.services.classes.enrollment import find_enrollment


async def add_rep(db: AsyncSession, user_id: int, class_uuid: str, student_id: int) -> None:
    klass = await require_class_staff(db, user_id, class_uuid)
    record = await find_enrollment(db, klass.id, student_id)
    if record is None or record.status != "active":
        raise HTTPException(status_code=422, detail="A representative must be an active student of the class")
    if await db.get(ClassRep, (klass.id, student_id)) is None:
        db.add(ClassRep(class_id=klass.id, user_id=student_id, org_id=klass.org_id))
        await db.commit()


async def remove_rep(db: AsyncSession, user_id: int, class_uuid: str, student_id: int) -> None:
    klass = await require_class_staff(db, user_id, class_uuid)
    rep = await db.get(ClassRep, (klass.id, student_id))
    if rep is not None:
        await db.delete(rep)
        await db.commit()
