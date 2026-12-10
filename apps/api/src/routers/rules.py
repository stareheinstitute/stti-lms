from typing import Literal

from fastapi import APIRouter, Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.services.rules import store

router = APIRouter()

Scope = Literal["org", "course", "path", "class"]


@router.get("/{scope}/{key}", summary="The rules at a scope, with what it inherits")
async def api_get(
    scope: Scope, key: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    return await store.get_rules(db, user.id, scope, key)


@router.put("/{scope}/{key}/{group}", summary="Set one group of rules; an empty body inherits it")
async def api_save(
    scope: Scope,
    key: str,
    group: str,
    values: dict,
    user=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await store.save_group(db, user.id, scope, key, group, values)


@router.post("/class/{class_uuid}/apply", summary="Hold current students to today's rules")
async def api_apply(
    class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    return {"students": await store.apply_to_current_students(db, user.id, class_uuid)}
