"""Getting people into and out of a class. ``enroll`` is the only way in."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import ENROLLMENT_STATUSES, ClassEnrollment, ClassRep, TeachingClass
from src.db.courses.courses import Course
from src.db.paths import PathCourse, PathEnrollment
from src.db.trail_runs import TrailRun
from src.db.usergroup_resources import UserGroupResource
from src.db.usergroup_user import MEMBERSHIP_SOURCES
from src.db.usergroups import UserGroup
from src.security.org_auth import get_user_org
from src.services.classes import access
from src.services.rules.store import effective_for_class, snapshot_for_class
from src.services.trail.trail import get_or_create_trail
from src.services.usergroups.membership import add_source, remove_sources

# Ways a person puts themselves in; the enrollment window applies to these only.
SELF_SERVICE = ("self", "code")
_GROUP_SOURCE = {"code": "code", "import": "import"}


def _refuse(detail: str, status: int = 409):
    raise HTTPException(status_code=status, detail=detail)


def _check_open_to(klass: TeachingClass, rules: dict, source: str, now: datetime) -> None:
    if klass.status in ("completed", "archived"):
        _refuse("This class has ended")
    if source not in SELF_SERVICE:
        return
    if klass.status not in ("open", "running"):
        _refuse("This class is not open for joining yet")
    if source == "self" and not rules["self_enroll"]:
        _refuse("Ask the class staff to add you", 403)
    if rules["opens_at"] and now < _utc(rules["opens_at"]):
        _refuse("Enrollment has not opened yet")
    if rules["closes_at"] and now > _utc(rules["closes_at"]):
        _refuse("Enrollment has closed")


def _utc(stamp: str) -> datetime:
    when = datetime.fromisoformat(stamp)
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


async def find_enrollment(db: AsyncSession, class_id: int, user_id: int) -> Optional[ClassEnrollment]:
    query = select(ClassEnrollment).where(ClassEnrollment.class_id == class_id, ClassEnrollment.user_id == user_id)
    return (await db.execute(query)).scalars().first()


async def _check_seat_free(db: AsyncSession, class_id: int, capacity: Optional[int]) -> None:
    if capacity is None:
        return
    taken = select(func.count(ClassEnrollment.id)).where(
        ClassEnrollment.class_id == class_id, ClassEnrollment.status == "active"
    )
    if (await db.execute(taken)).scalar_one() >= capacity:
        _refuse("This class is full")


async def _enroll_in_content(db: AsyncSession, klass: TeachingClass, user_id: int) -> None:
    """The course or path enrollment, so progress is tracked. It is shared by
    every class of the same course."""
    if klass.path_id is not None:
        query = select(PathEnrollment.id).where(PathEnrollment.path_id == klass.path_id, PathEnrollment.user_id == user_id)
        if (await db.execute(query)).first() is None:
            db.add(PathEnrollment(path_id=klass.path_id, user_id=user_id, enrolled_at=str(datetime.now())))
        return
    query = select(TrailRun.id).where(TrailRun.course_id == klass.course_id, TrailRun.user_id == user_id)
    if (await db.execute(query)).first() is None:
        trail = await get_or_create_trail(db, klass.org_id, user_id, commit=False)
        now = str(datetime.now())
        db.add(TrailRun(
            trail_id=trail.id, course_id=klass.course_id, org_id=klass.org_id, user_id=user_id,
            creation_date=now, update_date=now,
        ))


async def _open_restricted_content(db: AsyncSession, klass: TeachingClass) -> None:
    """Let the class's group into content that is limited to certain groups.

    Content with no group link is already open to members, and adding the first
    link would shut everyone else out, so that is left alone.
    """
    _, _, uuid = await access.target_of(db, klass)
    uuids = [uuid]
    if klass.path_id is not None:
        query = select(Course.course_uuid).join(PathCourse, PathCourse.course_id == Course.id)
        uuids += (await db.execute(query.where(PathCourse.path_id == klass.path_id))).scalars().all()
    for resource_uuid in uuids:
        query = select(UserGroupResource.usergroup_id).where(UserGroupResource.resource_uuid == resource_uuid)
        linked = (await db.execute(query)).scalars().all()
        if linked and klass.usergroup_id not in linked:
            now = str(datetime.now())
            db.add(UserGroupResource(
                usergroup_id=klass.usergroup_id, resource_uuid=resource_uuid, org_id=klass.org_id,
                creation_date=now, update_date=now,
            ))


async def enroll(
    db: AsyncSession,
    klass: TeachingClass,
    user_id: int,
    source: str,
    *,
    actor_id: Optional[int] = None,
    now: Optional[datetime] = None,
) -> ClassEnrollment:
    """Put a member of the institute into ``klass`` and commit.

    ``source`` is staff, self, code, import or approval. Someone already in the
    class gets their existing record back. Permission to act for ``user_id`` is
    the caller's to check; capacity, dates and class status are checked here.
    """
    now = now or datetime.now(timezone.utc)
    # Locks the class so two joins cannot both take the last seat.
    query = select(TeachingClass).where(TeachingClass.id == klass.id).with_for_update()
    klass = (await db.execute(query)).scalars().one()
    existing = await find_enrollment(db, klass.id, user_id)
    if existing is not None and existing.status != "withdrawn":
        return existing
    if await get_user_org(user_id, klass.org_id, db) is None:
        _refuse("Only members of the institute can join a class", 422)

    rules = (await effective_for_class(db, klass))["enrollment"]
    _check_open_to(klass, rules, source, now)
    await _check_seat_free(db, klass.id, rules["capacity"])

    record = existing or ClassEnrollment(org_id=klass.org_id, class_id=klass.id, user_id=user_id)
    record.status, record.source, record.joined_at = "active", source, now
    record.rules_snapshot = await snapshot_for_class(db, klass)
    db.add(record)
    group = await db.get(UserGroup, klass.usergroup_id)
    await add_source(db, group, user_id, _GROUP_SOURCE.get(source, "manual"), actor_id=actor_id)
    await _enroll_in_content(db, klass, user_id)
    await _open_restricted_content(db, klass)
    await db.commit()
    await db.refresh(record)
    return record


async def enroll_with_code(db: AsyncSession, usergroup_id: int, user_id: int) -> ClassEnrollment:
    """A join code of a class's group was redeemed."""
    query = select(TeachingClass).where(TeachingClass.usergroup_id == usergroup_id)
    return await enroll(db, (await db.execute(query)).scalars().one(), user_id, "code")


async def set_enrollment_status(db: AsyncSession, klass: TeachingClass, user_id: int, status: str) -> ClassEnrollment:
    """Withdraw, complete, make alumni or reactivate someone already enrolled."""
    if status not in ENROLLMENT_STATUSES:
        _refuse("Unknown enrollment status", 422)
    record = await find_enrollment(db, klass.id, user_id)
    if record is None:
        _refuse("This person is not in the class", 404)
    if record.status == "withdrawn" and status != "withdrawn":
        record = await enroll(db, klass, user_id, "staff")
        if status == "active":
            return record
    record.status = status
    db.add(record)
    if status == "withdrawn":
        group = await db.get(UserGroup, klass.usergroup_id)
        await remove_sources(db, group, user_id, MEMBERSHIP_SOURCES)
    if status != "active":
        await db.execute(delete(ClassRep).where(ClassRep.class_id == klass.id, ClassRep.user_id == user_id))
    await db.commit()
    await db.refresh(record)
    return record


async def withdraw(db: AsyncSession, klass: TeachingClass, user_id: int) -> ClassEnrollment:
    return await set_enrollment_status(db, klass, user_id, "withdrawn")


async def complete(db: AsyncSession, klass: TeachingClass, user_id: int) -> ClassEnrollment:
    return await set_enrollment_status(db, klass, user_id, "completed")
