"""Project groups of a class, and a learner's view of their group's work."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.services.classes import project_groups

router = APIRouter()


class NewGroup(BaseModel):
    name: str = Field(max_length=120)
    user_ids: list[int] = []


class Members(BaseModel):
    user_ids: list[int]


def _group(group) -> dict:
    return {"group_uuid": group.group_uuid, "name": group.name}


@router.get("/work/{assignment_uuid}", summary="My group, its hand-in and my result for an assignment")
async def api_work(assignment_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await project_groups.read_group_work(db, user.id, assignment_uuid)


@router.get("/class/{class_uuid}", summary="Groups of a class (staff see all, students their own)")
async def api_groups(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await project_groups.groups_of_class(db, user.id, class_uuid)


@router.post("/class/{class_uuid}", summary="Make a group")
async def api_create(class_uuid: str, body: NewGroup, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return _group(await project_groups.create_group(db, user.id, class_uuid, body.name, body.user_ids))


@router.post("/class/{class_uuid}/allocate", summary="Split the students who have no group into groups at random")
async def api_allocate(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return [_group(g) for g in await project_groups.allocate_randomly(db, user.id, class_uuid)]


@router.put("/{group_uuid}/members", summary="Set a group's members")
async def api_members(group_uuid: str, body: Members, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return _group(await project_groups.set_members(db, user.id, group_uuid, body.user_ids))
