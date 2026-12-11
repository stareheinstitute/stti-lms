"""Every Phase 2 endpoint refuses visitors, and members of another institute."""

from datetime import datetime

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from src.core.events.database import get_db_session
from src.db.user_organizations import UserOrganization
from src.db.users import PublicUser, User
from src.routers import classes as classes_router
from src.routers import join_requests as join_requests_router
from src.routers import rules as rules_router
from src.security.auth import get_authenticated_user
from src.services.classes import classes
from src.services.orgs import join_requests

# (method, path, body). {cls}, {org}, {course}, {intake} and {request} are filled in.
ENDPOINTS = [
    ("GET", "/classes/intakes?org_id={org}", None),
    ("POST", "/classes/intakes", {"org_id": 1, "name": "x"}),
    ("PATCH", "/classes/intakes/{intake}", {"name": "x"}),
    ("GET", "/classes/?org_id={org}", None),
    ("POST", "/classes/", {"org_id": 1, "name": "x", "course_uuid": "course_test"}),
    ("GET", "/classes/{cls}", None),
    ("PATCH", "/classes/{cls}", {"name": "x"}),
    ("PUT", "/classes/{cls}/status", {"status": "open"}),
    ("DELETE", "/classes/{cls}", None),
    ("POST", "/classes/{cls}/join", None),
    ("POST", "/classes/{cls}/students", {"emails": ["admin@test.com"]}),
    ("POST", "/classes/{cls}/students/import", {"csv": "email\nadmin@test.com\n"}),
    ("PUT", "/classes/{cls}/students/1", {"status": "withdrawn"}),
    ("POST", "/classes/{cls}/staff", {"email": "admin@test.com"}),
    ("DELETE", "/classes/{cls}/staff/1", None),
    ("PUT", "/classes/{cls}/reps/1", None),
    ("DELETE", "/classes/{cls}/reps/1", None),
    ("GET", "/rules/class/{cls}", None),
    ("PUT", "/rules/class/{cls}/assessment", {"pass_mark": 1}),
    ("POST", "/rules/class/{cls}/apply", None),
    ("GET", "/rules/org/{org}", None),
    ("GET", "/rules/course/{course}", None),
    ("GET", "/join_requests/?org_id={org}", None),
    ("POST", "/join_requests/{request}/approve", {}),
    ("POST", "/join_requests/{request}/reject", {}),
]


def _app(db) -> FastAPI:
    app = FastAPI()
    app.include_router(classes_router.router, prefix="/classes")
    app.include_router(rules_router.router, prefix="/rules")
    app.include_router(join_requests_router.router, prefix="/join_requests")
    app.dependency_overrides[get_db_session] = lambda: db
    return app


@pytest.fixture
async def things(db, org, admin_user, course):
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    intake = await classes.create_intake(db, admin_user.id, org.id, "January", None)
    asked = await join_requests.request_to_join(db, org.id, admin_user.id)
    return {"cls": klass.class_uuid, "org": org.id, "course": course.course_uuid, "intake": intake.id, "request": asked.id}


@pytest.mark.parametrize("method, path, body", ENDPOINTS)
async def test_visitors_are_refused(db, things, method, path, body):
    async with AsyncClient(transport=ASGITransport(app=_app(db)), base_url="http://test") as client:
        response = await client.request(method, path.format(**things), json=body)

    assert response.status_code == 401


@pytest.mark.parametrize("method, path, body", ENDPOINTS)
async def test_members_of_another_institute_are_refused(db, things, other_org, user_role, method, path, body):
    db.add(User(
        id=60, username="outsider", first_name="Out", last_name="Sider", email="out@test.com", password="x",
        user_uuid="user_out", creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(UserOrganization(
        user_id=60, org_id=other_org.id, role_id=user_role.id,
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    app = _app(db)
    app.dependency_overrides[get_authenticated_user] = lambda: PublicUser(
        id=60, username="outsider", first_name="Out", last_name="Sider", email="out@test.com", user_uuid="user_out"
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.request(method, path.format(**things), json=body)

    assert response.status_code in (403, 404)
