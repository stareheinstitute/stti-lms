"""Creating and running classes and the intakes that group them."""

from datetime import date, datetime
from typing import Optional
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import CLASS_GROUP_KIND, ClassEnrollment, ClassRep, ClassStaff, Intake, TeachingClass
from src.db.courses.courses import Course
from src.db.paths import Path
from src.db.usergroup_extras import UserGroupManager
from src.db.usergroups import UserGroup
from src.db.users import User
from src.security.org_auth import get_user_org, is_org_admin, require_org_membership
from src.services.classes import access
from src.services.classes.enrollment import find_enrollment
from src.services.rules.store import effective_for_class

# The only moves a class can make. Archived is final.
STATUS_MOVES = {
    "draft": ("open", "archived"),
    "open": ("draft", "running", "archived"),
    "running": ("completed", "archived"),
    "completed": ("running", "archived"),
    "archived": (),
}


def _name(value: str) -> str:
    cleaned = " ".join(value.split())
    if not cleaned or len(cleaned) > 120:
        raise HTTPException(status_code=422, detail="A name needs 1 to 120 characters")
    return cleaned


def _check_dates(starts_on: Optional[date], ends_on: Optional[date]) -> None:
    if starts_on and ends_on and ends_on < starts_on:
        raise HTTPException(status_code=422, detail="The class ends before it starts")


# ── intakes ─────────────────────────────────────────────────────────────


async def list_intakes(db: AsyncSession, user_id: int, org_id: int) -> list[Intake]:
    await require_org_membership(user_id, org_id, db)
    query = select(Intake).where(Intake.org_id == org_id).order_by(col(Intake.starts_on).desc(), col(Intake.name))
    return list((await db.execute(query)).scalars().all())


async def create_intake(db: AsyncSession, user_id: int, org_id: int, name: str, starts_on: Optional[date]) -> Intake:
    await access.require_admin_of(db, user_id, org_id, "Only administrators manage intakes")
    intake = Intake(org_id=org_id, name=_name(name), starts_on=starts_on)
    db.add(intake)
    await db.commit()
    await db.refresh(intake)
    return intake


async def update_intake(db: AsyncSession, user_id: int, intake_id: int, changes: dict) -> Intake:
    intake = await db.get(Intake, intake_id)
    if intake is None:
        raise HTTPException(status_code=404, detail="Intake not found")
    await access.require_admin_of(db, user_id, intake.org_id, "Only administrators manage intakes")
    if changes.get("name") is not None:
        intake.name = _name(changes["name"])
    if "starts_on" in changes:
        intake.starts_on = changes["starts_on"]
    if changes.get("archived") is not None:
        intake.archived = changes["archived"]
    db.add(intake)
    await db.commit()
    await db.refresh(intake)
    return intake


async def _check_intake(db: AsyncSession, org_id: int, intake_id: Optional[int]) -> None:
    if intake_id is None:
        return
    intake = await db.get(Intake, intake_id)
    if intake is None or intake.org_id != org_id:
        raise HTTPException(status_code=422, detail="Unknown intake")


# ── classes ─────────────────────────────────────────────────────────────


async def create_class(
    db: AsyncSession,
    user_id: int,
    org_id: int,
    name: str,
    *,
    course_uuid: Optional[str] = None,
    path_uuid: Optional[str] = None,
    intake_id: Optional[int] = None,
    starts_on: Optional[date] = None,
    ends_on: Optional[date] = None,
) -> TeachingClass:
    """A draft class of one course or one path, taught by its creator."""
    if bool(course_uuid) == bool(path_uuid):
        raise HTTPException(status_code=422, detail="A class runs one course or one path")
    await require_org_membership(user_id, org_id, db)
    kind, uuid = ("course", course_uuid) if course_uuid else ("path", path_uuid)
    target = await access.load_target(db, kind, uuid)
    if target.org_id != org_id:
        raise HTTPException(status_code=404, detail=f"{kind.title()} not found")
    if not await access.can_teach(db, user_id, org_id, uuid):
        raise HTTPException(status_code=403, detail=f"You can only create classes for a {kind} you teach")
    _check_dates(starts_on, ends_on)
    await _check_intake(db, org_id, intake_id)

    name = _name(name)
    stamp = str(datetime.now())
    group = UserGroup(
        org_id=org_id, name=name, description=f"Members of the class {name}", kind=CLASS_GROUP_KIND,
        usergroup_uuid=f"usergroup_{uuid4()}", creation_date=stamp, update_date=stamp,
    )
    db.add(group)
    await db.flush()
    klass = TeachingClass(
        org_id=org_id, class_uuid=f"class_{uuid4()}", name=name, usergroup_id=group.id,
        intake_id=intake_id, starts_on=starts_on, ends_on=ends_on, **{f"{kind}_id": target.id},
    )
    db.add(klass)
    await db.flush()
    await _make_staff(db, klass, user_id)
    await db.commit()
    await db.refresh(klass)
    return klass


async def update_class(db: AsyncSession, user_id: int, class_uuid: str, changes: dict) -> TeachingClass:
    """Rename, move between intakes or change dates. The course or path of a
    class never changes."""
    klass = await access.require_class_staff(db, user_id, class_uuid)
    if changes.get("name") is not None:
        klass.name = _name(changes["name"])
        group = await db.get(UserGroup, klass.usergroup_id)
        group.name = klass.name
        db.add(group)
    if "intake_id" in changes:
        await _check_intake(db, klass.org_id, changes["intake_id"])
        klass.intake_id = changes["intake_id"]
    starts_on = changes.get("starts_on", klass.starts_on)
    ends_on = changes.get("ends_on", klass.ends_on)
    _check_dates(starts_on, ends_on)
    klass.starts_on, klass.ends_on = starts_on, ends_on
    db.add(klass)
    await db.commit()
    await db.refresh(klass)
    return klass


async def set_status(db: AsyncSession, user_id: int, class_uuid: str, status: str) -> TeachingClass:
    klass = await access.require_class_staff(db, user_id, class_uuid)
    if status not in STATUS_MOVES[klass.status]:
        raise HTTPException(status_code=409, detail=f"A {klass.status} class cannot become {status}")
    klass.status = status
    db.add(klass)
    await db.commit()
    await db.refresh(klass)
    if status == "completed":
        # The class ending is what certifies students who met their rules but were waiting for it.
        from src.services.classes.completion import queue_class_check

        await queue_class_check(db, klass)
    return klass


async def delete_class(db: AsyncSession, user_id: int, class_uuid: str) -> None:
    """Remove a class nobody ever joined; others are archived instead."""
    klass = await access.require_class_staff(db, user_id, class_uuid)
    query = select(ClassEnrollment.id).where(ClassEnrollment.class_id == klass.id).limit(1)
    if (await db.execute(query)).first() is not None:
        raise HTTPException(status_code=409, detail="This class has had students. Archive it instead.")
    group = await db.get(UserGroup, klass.usergroup_id)
    await db.execute(delete(ClassStaff).where(ClassStaff.class_id == klass.id))
    await db.delete(klass)
    await db.flush()
    await db.delete(group)
    await db.commit()


async def refuse_if_has_classes(db: AsyncSession, *, course_id: int | None = None, path_id: int | None = None) -> None:
    """Call before deleting a course or path."""
    column, value = (TeachingClass.course_id, course_id) if course_id else (TeachingClass.path_id, path_id)
    names = (await db.execute(select(TeachingClass.name).where(column == value))).scalars().all()
    if names:
        raise HTTPException(
            status_code=409,
            detail=f"Classes still use this: {', '.join(names)}. Delete or keep them before deleting it.",
        )


# ── staff ───────────────────────────────────────────────────────────────


async def _make_staff(db: AsyncSession, klass: TeachingClass, user_id: int) -> None:
    """Staff also manage the class's group, so join codes work for them."""
    db.add(ClassStaff(class_id=klass.id, user_id=user_id, org_id=klass.org_id))
    query = select(UserGroupManager.id).where(
        UserGroupManager.usergroup_id == klass.usergroup_id, UserGroupManager.user_id == user_id
    )
    if (await db.execute(query)).first() is None:
        db.add(UserGroupManager(usergroup_id=klass.usergroup_id, user_id=user_id, org_id=klass.org_id))


async def add_staff(db: AsyncSession, user_id: int, class_uuid: str, staff_id: int) -> None:
    klass = await access.require_class_staff(db, user_id, class_uuid)
    if await get_user_org(staff_id, klass.org_id, db) is None:
        raise HTTPException(status_code=422, detail="Staff must be members of the institute")
    if await db.get(ClassStaff, (klass.id, staff_id)) is None:
        await _make_staff(db, klass, staff_id)
        await db.commit()


async def add_staff_by_email(db: AsyncSession, user_id: int, class_uuid: str, email: str) -> None:
    query = select(User.id).where(func.lower(col(User.email)) == email.strip().lower())
    staff_id = (await db.execute(query)).scalars().first()
    # An unknown address and a non-member get the same answer from add_staff.
    await add_staff(db, user_id, class_uuid, staff_id or 0)


async def remove_staff(db: AsyncSession, user_id: int, class_uuid: str, staff_id: int) -> None:
    klass = await access.require_class_staff(db, user_id, class_uuid)
    await db.execute(delete(ClassStaff).where(ClassStaff.class_id == klass.id, ClassStaff.user_id == staff_id))
    await db.execute(delete(UserGroupManager).where(
        UserGroupManager.usergroup_id == klass.usergroup_id, UserGroupManager.user_id == staff_id
    ))
    await db.commit()


# ── reading ─────────────────────────────────────────────────────────────


def _person(user: User, *, email: bool) -> dict:
    full = f"{user.first_name or ''} {user.last_name or ''}".strip()
    person = {"id": user.id, "name": full or user.username, "username": user.username}
    if email:
        person["email"] = user.email
    return person


async def _summaries(db: AsyncSession, classes: list[TeachingClass], user_id: int, admin: bool) -> list[dict]:
    ids = [c.id for c in classes]
    courses = {c.id: c for c in (await db.execute(
        select(Course).where(col(Course.id).in_([k.course_id for k in classes if k.course_id]))
    )).scalars()}
    paths = {p.id: p for p in (await db.execute(
        select(Path).where(col(Path.id).in_([k.path_id for k in classes if k.path_id]))
    )).scalars()}
    counts = dict((await db.execute(
        select(ClassEnrollment.class_id, func.count(ClassEnrollment.id))
        .where(col(ClassEnrollment.class_id).in_(ids), ClassEnrollment.status == "active")
        .group_by(ClassEnrollment.class_id)
    )).all())
    mine = dict((await db.execute(
        select(ClassEnrollment.class_id, ClassEnrollment.status)
        .where(col(ClassEnrollment.class_id).in_(ids), ClassEnrollment.user_id == user_id)
    )).all())
    teaching = set((await db.execute(
        select(ClassStaff.class_id).where(col(ClassStaff.class_id).in_(ids), ClassStaff.user_id == user_id)
    )).scalars())
    out = []
    for klass in classes:
        target = courses[klass.course_id] if klass.course_id else paths[klass.path_id]
        out.append({
            "class_uuid": klass.class_uuid,
            "name": klass.name,
            "status": klass.status,
            "intake_id": klass.intake_id,
            "starts_on": klass.starts_on,
            "ends_on": klass.ends_on,
            "target": {
                "kind": "course" if klass.course_id else "path",
                "uuid": target.course_uuid if klass.course_id else target.path_uuid,
                "name": target.name,
            },
            "student_count": counts.get(klass.id, 0),
            "my_status": mine.get(klass.id),
            "can_manage": admin or klass.id in teaching,
        })
    return out


async def list_classes(db: AsyncSession, user_id: int, org_id: int) -> list[dict]:
    """Administrators see every class; others those they teach, are in, or
    could join."""
    await require_org_membership(user_id, org_id, db)
    admin = await is_org_admin(user_id, org_id, db)
    query = select(TeachingClass).where(TeachingClass.org_id == org_id).order_by(col(TeachingClass.created_at).desc())
    classes = list((await db.execute(query)).scalars().all())
    summaries = await _summaries(db, classes, user_id, admin)
    return [s for s in summaries if s["can_manage"] or s["my_status"] or s["status"] == "open"]


async def _roster(db: AsyncSession, klass: TeachingClass) -> list[dict]:
    reps = set((await db.execute(select(ClassRep.user_id).where(ClassRep.class_id == klass.id))).scalars())
    query = (
        select(ClassEnrollment, User)
        .join(User, User.id == ClassEnrollment.user_id)
        .where(ClassEnrollment.class_id == klass.id)
        .order_by(col(User.first_name), col(User.username))
    )
    return [
        {**_person(user, email=True), "status": e.status, "joined_at": e.joined_at, "is_rep": user.id in reps}
        for e, user in (await db.execute(query)).all()
    ]


async def class_detail(db: AsyncSession, user_id: int, class_uuid: str) -> dict:
    """The class with its staff; the roster only for staff."""
    klass = await access.load_class(db, class_uuid)
    await require_org_membership(user_id, klass.org_id, db)
    manages = await access.is_class_staff(db, user_id, klass)
    if not manages and klass.status != "open" and await find_enrollment(db, klass.id, user_id) is None:
        raise HTTPException(status_code=404, detail="Class not found")
    admin = await is_org_admin(user_id, klass.org_id, db)
    detail = (await _summaries(db, [klass], user_id, admin))[0]
    staff = select(User).join(ClassStaff, ClassStaff.user_id == User.id).where(ClassStaff.class_id == klass.id)
    detail["staff"] = [_person(u, email=manages) for u in (await db.execute(staff)).scalars()]
    detail["self_enroll"] = (await effective_for_class(db, klass))["enrollment"]["self_enroll"]
    detail["usergroup_id"] = klass.usergroup_id if manages else None
    detail["students"] = await _roster(db, klass) if manages else None
    return detail
