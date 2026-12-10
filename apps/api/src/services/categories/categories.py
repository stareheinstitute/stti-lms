"""Categories: administrators define them, course authors assign them.

A course or path is addressed by its uuid, so callers need not know that the
two are stored in separate link tables.
"""

from fastapi import HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.categories import Category, CourseCategory, PathCategory
from src.db.courses.courses import Course
from src.db.paths import Path
from src.security.org_auth import require_org_admin
from src.security.rbac.resource_access import AccessAction, check_resource_access

NAME_MAX = 80


def _clean(name: str) -> tuple[str, str]:
    """The name to show and the slug that must be unique."""
    shown = " ".join(name.split())
    if not shown or len(shown) > NAME_MAX:
        raise HTTPException(status_code=422, detail=f"A category name needs 1 to {NAME_MAX} characters")
    return shown, "-".join(shown.casefold().split())[:NAME_MAX]


async def _save(db: AsyncSession, category: Category) -> Category:
    db.add(category)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="A category with this name already exists")
    await db.refresh(category)
    return category


async def list_categories(db: AsyncSession, org_id: int, include_archived: bool = False) -> list[Category]:
    query = select(Category).where(Category.org_id == org_id)
    if not include_archived:
        query = query.where(Category.archived == False)  # noqa: E712
    query = query.order_by(col(Category.position), col(Category.name))
    return list((await db.execute(query)).scalars().all())


async def create_category(db: AsyncSession, user_id: int, org_id: int, name: str) -> Category:
    await require_org_admin(user_id, org_id, db)
    shown, slug = _clean(name)
    position = len(await list_categories(db, org_id, include_archived=True))
    return await _save(db, Category(org_id=org_id, name=shown, slug=slug, position=position))


async def _owned_by_admin(db: AsyncSession, user_id: int, category_id: int) -> Category:
    category = await db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    await require_org_admin(user_id, category.org_id, db)
    return category


async def update_category(
    db: AsyncSession, user_id: int, category_id: int, name: str | None, archived: bool | None
) -> Category:
    category = await _owned_by_admin(db, user_id, category_id)
    if name is not None:
        category.name, category.slug = _clean(name)
    if archived is not None:
        category.archived = archived
    return await _save(db, category)


async def reorder_categories(db: AsyncSession, user_id: int, org_id: int, ordered_ids: list[int]) -> list[Category]:
    await require_org_admin(user_id, org_id, db)
    by_id = {c.id: c for c in await list_categories(db, org_id, include_archived=True)}
    for position, category_id in enumerate(i for i in ordered_ids if i in by_id):
        by_id[category_id].position = position
        db.add(by_id[category_id])
    await db.commit()
    return await list_categories(db, org_id, include_archived=True)


async def remove_category(db: AsyncSession, user_id: int, category_id: int) -> bool:
    """Delete an unused category; archive one in use. Returns True if archived."""
    category = await _owned_by_admin(db, user_id, category_id)
    in_use = False
    for link in (CourseCategory, PathCategory):
        query = select(link.category_id).where(link.category_id == category_id).limit(1)
        in_use = in_use or (await db.execute(query)).first() is not None
    if in_use:
        category.archived = True
        db.add(category)
    else:
        await db.delete(category)
    await db.commit()
    return in_use


async def _resource(db: AsyncSession, resource_uuid: str):
    """The course or path, its link table and the link column naming it."""
    if resource_uuid.startswith("path_"):
        model, link, column, uuid_column = Path, PathCategory, "path_id", Path.path_uuid
    else:
        model, link, column, uuid_column = Course, CourseCategory, "course_id", Course.course_uuid
    resource = (await db.execute(select(model).where(uuid_column == resource_uuid))).scalars().first()
    if resource is None:
        raise HTTPException(status_code=404, detail="Course or path not found")
    return resource, link, column


async def categories_of(request: Request, db: AsyncSession, user, resource_uuid: str) -> list[Category]:
    """Includes archived ones: the resource still has them."""
    resource, link, column = await _resource(db, resource_uuid)
    await check_resource_access(request, db, user, resource_uuid, AccessAction.READ)
    query = (
        select(Category)
        .join(link, link.category_id == Category.id)
        .where(getattr(link, column) == resource.id)
        .order_by(col(Category.position), col(Category.name))
    )
    return list((await db.execute(query)).scalars().all())


async def set_categories(
    request: Request, db: AsyncSession, user, resource_uuid: str, category_ids: list[int]
) -> list[Category]:
    """Replace the categories of a course or path with these."""
    resource, link, column = await _resource(db, resource_uuid)
    await check_resource_access(request, db, user, resource_uuid, AccessAction.UPDATE)
    wanted = set(category_ids)
    query = select(Category.id).where(Category.org_id == resource.org_id, col(Category.id).in_(wanted))
    if len((await db.execute(query)).all()) != len(wanted):
        raise HTTPException(status_code=422, detail="Unknown category")
    await db.execute(delete(link).where(getattr(link, column) == resource.id))
    for category_id in wanted:
        db.add(link(category_id=category_id, **{column: resource.id}))
    await db.commit()
    return await categories_of(request, db, user, resource_uuid)


def courses_in_any(category_ids: list[int]):
    """Filter for a course query: in at least one of these (unarchived)
    categories. It only narrows, so the query's access rules still apply."""
    return col(Course.id).in_(
        select(CourseCategory.course_id)
        .join(Category, Category.id == CourseCategory.category_id)
        .where(col(CourseCategory.category_id).in_(category_ids), Category.archived == False)  # noqa: E712
    )
