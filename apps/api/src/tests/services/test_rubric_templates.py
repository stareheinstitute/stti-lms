"""Reusable rubrics (05.03)."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from src.services.ai.grading import rubrics

CRITERIA = [
    {"name": "Structure", "points": 30, "description": "Semantic HTML"},
    {"name": "Styling", "points": 20, "description": ""},
]


async def test_template_copy_is_independent(db, org, admin_user):
    template = await rubrics.create_template(db, admin_user.id, org.id, "HTML project", CRITERIA)
    assignment = SimpleNamespace(org_id=org.id, ai_grading_instructions=None)
    assignment.ai_grading_instructions = rubrics.render_instructions(template)

    await rubrics.update_template(db, admin_user.id, template.id, criteria=[{"name": "Everything", "points": 5}])
    await rubrics.delete_template(db, admin_user.id, template.id)

    assert "Structure (30 points): Semantic HTML" in assignment.ai_grading_instructions
    assert "total 50 points" in assignment.ai_grading_instructions
    assert "Everything" not in assignment.ai_grading_instructions


async def test_applying_a_template_writes_a_copy_onto_the_assignment(db, org, admin_user, course):
    from sqlmodel import select

    from src.db.courses.assignments import Assignment

    template = await rubrics.create_template(db, admin_user.id, org.id, "HTML project", CRITERIA)
    assignment = Assignment(
        title="Mini project", description="d", grading_type="PERCENTAGE", org_id=org.id, course_id=course.id,
        chapter_id=1, activity_id=1, assignment_uuid="assignment_t1",
    )
    db.add(assignment)
    await db.commit()

    text = await rubrics.apply_template(db, admin_user.id, template.id, assignment)
    await rubrics.update_template(db, admin_user.id, template.id, name="Renamed", criteria=[{"name": "Other", "points": 1}])

    stored = (await db.execute(select(Assignment).where(Assignment.assignment_uuid == "assignment_t1"))).scalars().one()
    assert stored.ai_grading_instructions == text
    assert "Structure" in stored.ai_grading_instructions


async def test_students_cannot_manage_templates(db, org, regular_user):
    with pytest.raises(HTTPException) as refused:
        await rubrics.create_template(db, regular_user.id, org.id, "Sneaky", CRITERIA)

    assert refused.value.status_code == 403


@pytest.mark.parametrize("criteria", [[], [{"name": "", "points": 5}], [{"name": "x", "points": -1}], [{"name": "x", "points": 2.5}], [{"name": "x", "points": True}]])
async def test_a_template_needs_real_criteria(db, org, admin_user, criteria):
    with pytest.raises(HTTPException) as refused:
        await rubrics.create_template(db, admin_user.id, org.id, "Bad", criteria)

    assert refused.value.status_code == 422
