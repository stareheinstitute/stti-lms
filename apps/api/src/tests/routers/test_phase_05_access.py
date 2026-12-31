"""Every Phase 5 endpoint refuses visitors, and members of another institute."""

from datetime import datetime

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from src.core.events.database import get_db_session
from src.db.rubric_templates import RubricTemplate
from src.db.user_organizations import UserOrganization
from src.db.users import PublicUser, User
from src.routers import ai_model_settings, assignment_extensions, grading_queue, project_groups, required_work, rubric_templates
from src.services.classes import classes
from src.security.auth import get_authenticated_user

CRITERIA = [{"name": "Layout", "points": 10, "description": ""}]
# (method, path, body). {org}, {cls} and {template} are filled in.
ENDPOINTS = [
    ("GET", "/rubric_templates?org_id={org}", None),
    ("POST", "/rubric_templates?org_id={org}", {"name": "HTML", "criteria": CRITERIA}),
    ("PUT", "/rubric_templates/{template}", {"name": "HTML 2"}),
    ("DELETE", "/rubric_templates/{template}", None),
    ("GET", "/grading?org_id={org}", None),
    ("POST", "/grading/retry", {"assignment_uuid": "assignment_test", "user_id": 1}),
    ("GET", "/project_groups/class/{cls}", None),
    ("POST", "/project_groups/class/{cls}", {"name": "Pair", "user_ids": []}),
    ("POST", "/project_groups/class/{cls}/allocate", None),
    ("PUT", "/project_groups/group_unknown/members", {"user_ids": []}),
    ("GET", "/project_groups/work/assignment_test", None),
    ("GET", "/required_work/{course}", None),
    ("GET", "/required_work/{course}/marks", None),
    ("GET", "/required_work/{course}/required", None),
    ("GET", "/required_work/{course}/results", None),
    ("PUT", "/required_work/{course}/overrides", {"user_id": 1, "activity_uuid": "activity_test", "reason": "Ill"}),
    ("GET", "/ai_model_settings?org_id={org}", None),
    ("PUT", "/ai_model_settings?org_id={org}", {"primary_model": None, "fallback_models": []}),
    ("GET", "/assignment_extensions/assignment_test/mine", None),
    ("PUT", "/assignment_extensions/assignment_test/1", {"until": "2031-01-01T00:00:00Z", "reason": "Ill"}),
]


def _app(db) -> FastAPI:
    app = FastAPI()
    app.include_router(rubric_templates.router, prefix="/rubric_templates")
    app.include_router(grading_queue.router, prefix="/grading")
    app.include_router(project_groups.router, prefix="/project_groups")
    app.include_router(assignment_extensions.router, prefix="/assignment_extensions")
    app.include_router(required_work.router, prefix="/required_work")
    app.include_router(ai_model_settings.router, prefix="/ai_model_settings")
    app.dependency_overrides[get_db_session] = lambda: db
    return app


@pytest.fixture
async def things(db, org, admin_user, course):
    template = RubricTemplate(org_id=org.id, name="HTML", criteria=CRITERIA, created_by=admin_user.id)
    db.add(template)
    await db.commit()
    await db.refresh(template)
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    return {"org": org.id, "template": template.id, "cls": klass.class_uuid, "course": course.course_uuid}


@pytest.mark.parametrize("method, path, body", ENDPOINTS)
async def test_visitors_are_refused(db, things, method, path, body):
    async with AsyncClient(transport=ASGITransport(app=_app(db)), base_url="http://test") as client:
        response = await client.request(method, path.format(**things), json=body)

    assert response.status_code == 401


@pytest.mark.parametrize("method, path, body", ENDPOINTS)
async def test_members_of_another_institute_are_refused(db, things, other_org, user_role, method, path, body):
    db.add(User(
        id=61, username="outsider", first_name="Out", last_name="Sider", email="out@test.com", password="x",
        user_uuid="user_out", creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(UserOrganization(
        user_id=61, org_id=other_org.id, role_id=user_role.id,
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    app = _app(db)
    app.dependency_overrides[get_authenticated_user] = lambda: PublicUser(
        id=61, username="outsider", first_name="Out", last_name="Sider", email="out@test.com", user_uuid="user_out"
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.request(method, path.format(**things), json=body)

    assert response.status_code in (403, 404)
