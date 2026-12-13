"""Who may do what with a class, and what a class teaches."""

from typing import Optional

from fastapi import HTTPException
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import ClassEnrollment, ClassStaff, TeachingClass
from src.db.courses.courses import Course
from src.db.paths import Path
from src.security.org_auth import is_org_admin, is_org_member, require_org_membership
from src.security.rbac.rbac import user_is_active_author


async def load_class(db: AsyncSession, class_uuid: str) -> TeachingClass:
    klass = (await db.execute(select(TeachingClass).where(TeachingClass.class_uuid == class_uuid))).scalars().first()
    if klass is None:
        raise HTTPException(status_code=404, detail="Class not found")
    return klass


async def load_target(db: AsyncSession, kind: str, uuid: str) -> Course | Path:
    """The course or path with this uuid; ``kind`` is "course" or "path"."""
    model, column = (Course, Course.course_uuid) if kind == "course" else (Path, Path.path_uuid)
    target = (await db.execute(select(model).where(column == uuid))).scalars().first()
    if target is None:
        raise HTTPException(status_code=404, detail=f"{kind.title()} not found")
    return target


async def target_of(db: AsyncSession, klass: TeachingClass) -> tuple[str, Course | Path, str]:
    """(kind, row, uuid) of the course or path this class runs."""
    if klass.course_id is not None:
        course = await db.get(Course, klass.course_id)
        return "course", course, course.course_uuid
    path = await db.get(Path, klass.path_id)
    return "path", path, path.path_uuid


async def can_teach(db: AsyncSession, user_id: int, org_id: int, resource_uuid: str) -> bool:
    """Administrators teach anything; others what they author."""
    if await is_org_admin(user_id, org_id, db):
        return True
    return await is_org_member(user_id, org_id, db) and await user_is_active_author(user_id, resource_uuid, db)


async def is_class_staff(db: AsyncSession, user_id: int, klass: TeachingClass) -> bool:
    """Administrators, and the people named as staff while they are members."""
    if await is_org_admin(user_id, klass.org_id, db):
        return True
    if await db.get(ClassStaff, (klass.id, user_id)) is None:
        return False
    return await is_org_member(user_id, klass.org_id, db)


async def is_enrolled(db: AsyncSession, user_id: int, klass: TeachingClass) -> bool:
    """Whether the person is an active student of the class."""
    found = (await db.execute(
        select(ClassEnrollment.id).where(
            ClassEnrollment.class_id == klass.id, ClassEnrollment.user_id == user_id, ClassEnrollment.status == "active"
        )
    )).scalars().first()
    return found is not None


async def require_class_member(db: AsyncSession, user_id: int, class_uuid: str) -> tuple[TeachingClass, bool]:
    """(class, is staff) for staff and active students; 403 for anyone else."""
    klass = await load_class(db, class_uuid)
    if await is_class_staff(db, user_id, klass):
        return klass, True
    if await is_enrolled(db, user_id, klass):
        return klass, False
    raise HTTPException(status_code=403, detail="Only people in this class can see that")


async def require_class_staff(db: AsyncSession, user_id: int, class_uuid: str) -> TeachingClass:
    klass = await load_class(db, class_uuid)
    await require_org_membership(user_id, klass.org_id, db)
    if not await is_class_staff(db, user_id, klass):
        raise HTTPException(status_code=403, detail="Only this class's staff can do that")
    return klass


async def require_admin_of(db: AsyncSession, user_id: int, org_id: int, message: Optional[str] = None) -> None:
    if not await is_org_admin(user_id, org_id, db):
        raise HTTPException(status_code=403, detail=message or "Only administrators can do that")
