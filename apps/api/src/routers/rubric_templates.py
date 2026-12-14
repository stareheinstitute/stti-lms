"""Rubric templates: reusable grading criteria a teacher copies onto an assignment."""

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.services.ai.grading import rubrics

router = APIRouter()


class Criterion(BaseModel):
    name: str
    points: int
    description: str = ""


class TemplateBody(BaseModel):
    name: str = Field(max_length=120)
    criteria: list[Criterion]


class TemplatePatch(BaseModel):
    name: Optional[str] = Field(default=None, max_length=120)
    criteria: Optional[list[Criterion]] = None


def _shown(template) -> dict:
    return {
        "id": template.id, "name": template.name, "criteria": template.criteria,
        "instructions": rubrics.render_instructions(template),
    }


@router.get("", summary="Rubric templates of an organisation")
async def api_list(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return [_shown(t) for t in await rubrics.list_templates(db, user.id, org_id)]


@router.post("", summary="Create a rubric template")
async def api_create(org_id: int, body: TemplateBody, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return _shown(await rubrics.create_template(db, user.id, org_id, body.name, [c.model_dump() for c in body.criteria]))


@router.put("/{template_id}", summary="Change a rubric template")
async def api_update(template_id: int, body: TemplatePatch, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    criteria = [c.model_dump() for c in body.criteria] if body.criteria is not None else None
    return _shown(await rubrics.update_template(db, user.id, template_id, name=body.name, criteria=criteria))


@router.delete("/{template_id}", summary="Delete a rubric template")
async def api_delete(template_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    await rubrics.delete_template(db, user.id, template_id)
    return {"deleted": True}
