"""Every Phase 3 endpoint refuses visitors, and members of another institute."""

from datetime import date, datetime

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlmodel import select

from src.core.events.database import get_db_session
from src.db.class_sessions import ClassSession
from src.db.user_organizations import UserOrganization
from src.db.users import PublicUser, User
from src.routers import class_sessions as class_sessions_router
from src.routers.integrations import google_meet as google_meet_router
from src.security.auth import get_authenticated_user
from src.services.classes import classes, sessions
from src.services.rules.store import save_group

# (method, path, body). {cls}, {org}, {session}, {exception} are filled in.
ENDPOINTS = [
    ("GET", "/class_sessions/exceptions?org_id={org}", None),
    ("POST", "/class_sessions/exceptions", {"org_id": 1, "scope": "org", "name": "x", "starts_on": "2099-02-01", "ends_on": "2099-02-01"}),
    ("DELETE", "/class_sessions/exceptions/{exception}", None),
    ("GET", "/class_sessions/providers?org_id={org}", None),
    ("GET", "/class_sessions/{cls}", None),
    ("GET", "/class_sessions/{cls}/schedule", None),
    ("POST", "/class_sessions/{cls}/rules", {"weekday": 1, "starts_at": "09:00", "duration_minutes": 60}),
    ("DELETE", "/class_sessions/{cls}/rules/1", None),
    ("POST", "/class_sessions/{cls}/sessions", {"starts_at": "2099-03-01T09:00:00Z", "ends_at": "2099-03-01T10:00:00Z"}),
    ("PATCH", "/class_sessions/{cls}/sessions/{session}", {"title": "x"}),
    ("GET", "/class_sessions/{cls}/sessions/{session}/link", None),
    ("PUT", "/class_sessions/{cls}/sessions/{session}/link", {"join_url": "https://meet.google.com/abc-defg-hij"}),
    ("POST", "/class_sessions/{cls}/sessions/{session}/meeting", {"provider": "zoom"}),
    ("GET", "/integrations/google_meet/status?org_id={org}", None),
    ("GET", "/integrations/google_meet/connect?org_id={org}", None),
    ("DELETE", "/integrations/google_meet/?org_id={org}", None),
]


def _app(db) -> FastAPI:
    app = FastAPI()
    app.include_router(class_sessions_router.router, prefix="/class_sessions")
    app.include_router(google_meet_router.router, prefix="/integrations/google_meet")
    app.include_router(google_meet_router.callback_router, prefix="/integrations/google_meet")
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


async def test_google_callback_refuses_a_state_it_did_not_make(db):
    async with AsyncClient(transport=ASGITransport(app=_app(db)), base_url="http://test") as client:
        response = await client.get("/integrations/google_meet/callback?code=abc&state=1.1.9999999999.forged")

    assert response.status_code == 400
