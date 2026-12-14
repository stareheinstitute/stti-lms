"""Rubric templates: named, reusable grading criteria.

``apply_template`` writes the template's criteria as plain text into an
assignment's AI grading instructions. Nothing links the two afterwards, so a
template can be edited or deleted without moving any grade already decided.
Teachers (class staff) and administrators may manage templates.
"""

from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import ClassStaff
from src.db.rubric_templates import RubricTemplate
from src.security.org_auth import is_org_admin, require_org_membership

MAX_CRITERIA = 20
MAX_POINTS = 1000


def _checked(criteria: list[dict]) -> list[dict]:
    if not 1 <= len(criteria) <= MAX_CRITERIA:
        raise HTTPException(status_code=422, detail=f"A rubric needs 1 to {MAX_CRITERIA} criteria")
    cleaned = []
    for item in criteria:
        name = str(item.get("name", "")).strip()
        points = item.get("points")
        if not name or not isinstance(points, int) or isinstance(points, bool) or not 0 <= points <= MAX_POINTS:
            raise HTTPException(status_code=422, detail=f"Each criterion needs a name and whole points from 0 to {MAX_POINTS}")
        cleaned.append({"name": name[:120], "points": points, "description": str(item.get("description", "")).strip()[:1000]})
    return cleaned


async def _require_teacher(db: AsyncSession, user_id: int, org_id: int) -> None:
    await require_org_membership(user_id, org_id, db)
    if await is_org_admin(user_id, org_id, db):
        return
    teaches = (await db.execute(
        select(ClassStaff.class_id).where(ClassStaff.user_id == user_id, ClassStaff.org_id == org_id)
    )).first()
    if teaches is None:
        raise HTTPException(status_code=403, detail="Only teachers can manage rubric templates")


async def _load(db: AsyncSession, user_id: int, template_id: int) -> RubricTemplate:
    template = await db.get(RubricTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Rubric template not found")
    await _require_teacher(db, user_id, template.org_id)
    return template


async def list_templates(db: AsyncSession, user_id: int, org_id: int) -> list[RubricTemplate]:
    await _require_teacher(db, user_id, org_id)
    rows = await db.execute(select(RubricTemplate).where(RubricTemplate.org_id == org_id).order_by(RubricTemplate.name))
    return list(rows.scalars().all())


async def create_template(db: AsyncSession, user_id: int, org_id: int, name: str, criteria: list[dict]) -> RubricTemplate:
    await _require_teacher(db, user_id, org_id)
    if not name.strip():
        raise HTTPException(status_code=422, detail="Give the template a name")
    template = RubricTemplate(org_id=org_id, name=name.strip()[:120], criteria=_checked(criteria), created_by=user_id)
    db.add(template)
    await db.commit()
    await db.refresh(template)
    return template


async def update_template(
    db: AsyncSession, user_id: int, template_id: int, *, name: Optional[str] = None, criteria: Optional[list[dict]] = None
) -> RubricTemplate:
    template = await _load(db, user_id, template_id)
    if name is not None:
        template.name = name.strip()[:120] or template.name
    if criteria is not None:
        template.criteria = _checked(criteria)
    template.updated_at = datetime.now(timezone.utc)
    db.add(template)
    await db.commit()
    await db.refresh(template)
    return template


async def delete_template(db: AsyncSession, user_id: int, template_id: int) -> None:
    await db.delete(await _load(db, user_id, template_id))
    await db.commit()


def render_instructions(template: RubricTemplate) -> str:
    total = sum(c["points"] for c in template.criteria)
    lines = [f"Grade against these criteria (total {total} points):"]
    for criterion in template.criteria:
        detail = f": {criterion['description']}" if criterion.get("description") else ""
        lines.append(f"- {criterion['name']} ({criterion['points']} points){detail}")
    return "\n".join(lines)


async def apply_template(db: AsyncSession, user_id: int, template_id: int, assignment) -> str:
    """Copy the template's text onto ``assignment`` (already authorised by the caller)."""
    template = await _load(db, user_id, template_id)
    if template.org_id != assignment.org_id:
        raise HTTPException(status_code=404, detail="Rubric template not found")
    assignment.ai_grading_instructions = render_instructions(template)
    db.add(assignment)
    await db.commit()
    return assignment.ai_grading_instructions
