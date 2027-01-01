"""Every graduation endpoint refuses visitors, members of another institute, and
(for staff and administrator actions) ordinary students of the class."""

from datetime import datetime

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from src.core.events.database import get_db_session
from src.db.courses.certifications import CertificateUser, Certifications
from src.db.user_organizations import UserOrganization
from src.db.users import PublicUser, User
from src.routers import graduation
from src.security.auth import get_authenticated_user
from src.services.classes import classes
from src.services.classes.enrollment import enroll

# (method, path, body). {cls}, {cert} and {exc} are filled in.
STAFF_OR_ADMIN_ENDPOINTS = [
    ("GET", "/graduation/classes/{cls}/overview", None),
    ("GET", "/graduation/classes/{cls}/students/1", None),
    ("POST", "/graduation/classes/{cls}/students/2/issue", None),
    ("POST", "/graduation/classes/{cls}/exceptions", {"user_id": 2, "reason": "x" * 40}),
    ("GET", "/graduation/classes/{cls}/exceptions", None),
    ("GET", "/graduation/orgs/1/exceptions", None),
    ("POST", "/graduation/exceptions/{exc}/approve", {"confirm_username": "student41", "note": ""}),
    ("POST", "/graduation/exceptions/{exc}/reject", {"note": "Not observed at the practical."}),
    ("POST", "/graduation/certificates/{cert}/revoke", {"reason": "Issued by mistake."}),
    ("POST", "/graduation/certificates/{cert}/restore", {"reason": "The appeal was upheld."}),
    ("POST", "/graduation/certificates/{cert}/keep", None),
]
EVERYONE_ENDPOINTS = [("GET", "/graduation/classes/{cls}/me", None)]


def _app(db, user=None) -> FastAPI:
    app = FastAPI()
    app.include_router(graduation.router, prefix="/graduation")
    app.dependency_overrides[get_db_session] = lambda: db
    if user is not None:
        app.dependency_overrides[get_authenticated_user] = lambda: user
    return app


async def _member(db, org, user_role, user_id, username, in_org=True):
    db.add(User(
        id=user_id, username=username, first_name=username, last_name="T", email=f"{username}@test.com", password="x",
        user_uuid=f"user_{username}", creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(UserOrganization(
        user_id=user_id, org_id=org.id, role_id=user_role.id,
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    return PublicUser(id=user_id, username=username, first_name=username, last_name="T", email=f"{username}@test.com", user_uuid=f"user_{username}")


@pytest.fixture
async def things(db, org, admin_user, course):
    certification = Certifications(course_id=course.id, config={}, certification_uuid="cert_access", creation_date="2027-01-01", update_date="2027-01-01")
    db.add(certification)
    await db.commit()
    await db.refresh(certification)
    db.add(CertificateUser(user_id=admin_user.id, certification_id=certification.id, user_certification_uuid="ACCESS-1", created_at="2027-01-01", updated_at="2027-01-01"))
    await db.commit()
    klass = await classes.create_class(db, admin_user.id, org.id, "A", course_uuid=course.course_uuid)
    return {"cls": klass.class_uuid, "cert": "ACCESS-1", "exc": "gexc_unknown"}, klass


@pytest.mark.parametrize("method, path, body", STAFF_OR_ADMIN_ENDPOINTS + EVERYONE_ENDPOINTS)
async def test_visitors_are_refused(db, things, method, path, body):
    values, _ = things
    async with AsyncClient(transport=ASGITransport(app=_app(db)), base_url="http://test") as client:
        response = await client.request(method, path.format(**values), json=body)

    assert response.status_code == 401


@pytest.mark.parametrize("method, path, body", STAFF_OR_ADMIN_ENDPOINTS + EVERYONE_ENDPOINTS)
async def test_members_of_another_institute_are_refused(db, things, other_org, user_role, method, path, body):
    values, _ = things
    outsider = await _member(db, other_org, user_role, 61, "outsider")

    async with AsyncClient(transport=ASGITransport(app=_app(db, outsider)), base_url="http://test") as client:
        response = await client.request(method, path.format(**values), json=body)

    assert response.status_code in (403, 404)


@pytest.mark.parametrize("method, path, body", STAFF_OR_ADMIN_ENDPOINTS)
async def test_an_ordinary_student_of_the_class_cannot_use_staff_or_administrator_actions(db, org, things, user_role, method, path, body):
    values, klass = things
    student = await _member(db, org, user_role, 41, "student41")
    await enroll(db, klass, 41, "staff")
    # The student's own checklist (user 41) is the only thing they may open here.
    path = path.replace("/students/1", "/students/2")

    async with AsyncClient(transport=ASGITransport(app=_app(db, student)), base_url="http://test") as client:
        response = await client.request(method, path.format(**values), json=body)

    assert response.status_code in (403, 404)


async def test_a_student_reads_only_their_own_checklist_over_http(db, org, things, user_role):
    values, klass = things
    student = await _member(db, org, user_role, 41, "student41")
    await enroll(db, klass, 41, "staff")

    async with AsyncClient(transport=ASGITransport(app=_app(db, student)), base_url="http://test") as client:
        mine = await client.get(f"/graduation/classes/{values['cls']}/me")
        someone_elses = await client.get(f"/graduation/classes/{values['cls']}/students/2")

    assert mine.status_code == 200
    assert mine.json()["stage"] == "in_progress"
    assert "warnings" not in mine.json()
    assert someone_elses.status_code == 403
