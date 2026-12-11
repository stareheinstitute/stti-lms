from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.db.categories import Category
from src.security.auth import get_current_user
from src.security.org_auth import require_org_admin
from src.services.categories import categories as service

router = APIRouter()


class CategoryCreate(BaseModel):
    org_id: int
    name: str


class CategoryChange(BaseModel):
    name: Optional[str] = None
    archived: Optional[bool] = None


class CategoryOrder(BaseModel):
    org_id: int
    category_ids: list[int] = Field(max_length=500)


class CategoryChoice(BaseModel):
    category_ids: list[int] = Field(max_length=50)


@router.get("/", summary="List an organization's categories", response_model=list[Category])
async def api_list(
    org_id: int,
    include_archived: bool = False,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    # Names only, so visitors may read them to filter the public catalogue.
    if include_archived:
        await require_org_admin(user.id, org_id, db)
    return await service.list_categories(db, org_id, include_archived)


@router.post("/", summary="Create a category", response_model=Category)
async def api_create(
    body: CategoryCreate, user=Depends(get_current_user), db: AsyncSession = Depends(get_db_session)
):
    return await service.create_category(db, user.id, body.org_id, body.name)


@router.put("/order", summary="Reorder categories", response_model=list[Category])
async def api_reorder(
    body: CategoryOrder, user=Depends(get_current_user), db: AsyncSession = Depends(get_db_session)
):
    return await service.reorder_categories(db, user.id, body.org_id, body.category_ids)


@router.patch("/{category_id}", summary="Rename, archive or restore a category", response_model=Category)
async def api_update(
    category_id: int,
    body: CategoryChange,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await service.update_category(db, user.id, category_id, body.name, body.archived)


@router.delete("/{category_id}", summary="Delete a category, or archive it if in use")
async def api_remove(
    category_id: int, user=Depends(get_current_user), db: AsyncSession = Depends(get_db_session)
):
    return {"archived": await service.remove_category(db, user.id, category_id)}


@router.get("/resource/{resource_uuid}", summary="Categories of a course or path", response_model=list[Category])
async def api_of_resource(
    request: Request,
    resource_uuid: str,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await service.categories_of(request, db, user, resource_uuid)


@router.put("/resource/{resource_uuid}", summary="Set the categories of a course or path", response_model=list[Category])
async def api_set_for_resource(
    request: Request,
    resource_uuid: str,
    body: CategoryChoice,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await service.set_categories(request, db, user, resource_uuid, body.category_ids)
