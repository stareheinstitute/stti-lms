"""Every Phase 4 endpoint refuses visitors, and members of another institute."""

from datetime import date, datetime

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlmodel import select

from src.core.events.database import get_db_session
from src.db.class_sessions import ClassSession
from src.db.user_organizations import UserOrganization
from src.db.users import PublicUser, User
from src.routers import attendance as attendance_router
from src.security.auth import get_authenticated_user
from src.services.classes import classes, sessions
from src.services.rules.store import save_group

# (method, path, body). {cls}, {org}, {session} are filled in.
ENDPOINTS = [
    ("GET", "/attendance/mine?org_id={org}", None),
    ("GET", "/attendance/{cls}/sessions/{session}", None),
    ("PUT", "/attendance/{cls}/sessions/{session}", {"marks": [{"user_id": 1, "status": "present"}]}),
    ("GET", "/attendance/{cls}/summary", None),
    ("GET", "/attendance/{cls}/report.csv", None),
    ("GET", "/attendance/{cls}/students/1", None),
]


def _app(db) -> FastAPI:
    app = FastAPI()
    app.include_router(attendance_router.router, prefix="/attendance")
    app.dependency_overrides[get_db_session] = lambda: db
    return app


@pytest.fixture
async def things(db, org, admin_user, course):
    klass = await classes.create_class(
        db, admin_user.id, org.id, "A", course_uuid=course.course_uuid, starts_on=date(2099, 1, 5), ends_on=date(2099, 1, 5)
    )
    await save_group(db, admin_user.id, "class", klass.class_uuid, "delivery", {"live_classes": True})
    await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=0, starts_at="09:00", duration_minutes=60)
    session = (await db.execute(select(ClassSession).where(ClassSession.class_id == klass.id))).scalars().first()
    holiday = await sessions.add_exception(
        db, admin_user.id, org.id, scope="org", scope_key=None, kind="holiday", name="Closed",
        starts_on=date(2099, 2, 1), ends_on=date(2099, 2, 1),
    )
    return {"cls": klass.class_uuid, "org": org.id, "session": session.session_uuid, "exception": holiday.id}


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
