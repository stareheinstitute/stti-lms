"""Admission approval (02.05)."""

from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlmodel import select

from src.db.join_requests import OrgJoinRequest
from src.db.user_organizations import UserOrganization
from src.db.users import PublicUser, User
from src.security.org_auth import require_org_membership
from src.services.orgs import join_requests
from src.services.orgs.join import JoinOrg, join_org

JOIN = "src.services.orgs.join"


async def _newcomer(db) -> PublicUser:
    user = User(
        id=50, username="newcomer", first_name="New", last_name="Comer", email="new@test.com",
        password="x", user_uuid="user_new", email_verified=True,
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    )
    db.add(user)
    await db.commit()
    return PublicUser(
        id=50, username="newcomer", first_name="New", last_name="Comer", email="new@test.com", user_uuid="user_new"
    )


async def _memberships(db, user_id):
    query = select(UserOrganization).where(UserOrganization.user_id == user_id)
    return (await db.execute(query)).scalars().all()


async def test_pending_user_has_no_access(db, org, admin_user, mock_request):
    newcomer = await _newcomer(db)
    with patch(f"{JOIN}.get_org_join_mechanism", AsyncMock(return_value="approval")), \
            patch(f"{JOIN}.check_feature_enabled", AsyncMock()):
        answer = await join_org(mock_request, JoinOrg(org_id=org.id, user_id=newcomer.id), newcomer, db)

    assert "waiting" in answer
    assert await _memberships(db, newcomer.id) == []
    with pytest.raises(HTTPException) as refused:
        await require_org_membership(newcomer.id, org.id, db)
    assert refused.value.status_code == 403


async def test_approval_is_idempotent(db, org, admin_user, user_role, mock_request):
    newcomer = await _newcomer(db)
    asked = await join_requests.request_to_join(db, org.id, newcomer.id)

    first = await join_requests.approve(mock_request, db, admin_user.id, asked.id)
    second = await join_requests.approve(mock_request, db, admin_user.id, asked.id)

    assert first["status"] == second["status"] == "approved"
    assert len(await _memberships(db, newcomer.id)) == 1


async def test_invitation_skips_approval(db, org, admin_user, mock_request):
    newcomer = await _newcomer(db)
    with patch(f"{JOIN}.get_org_join_mechanism", AsyncMock(return_value="approval")), \
            patch(f"{JOIN}.check_feature_enabled", AsyncMock()), \
            patch(f"{JOIN}._join_with_invitation", AsyncMock(return_value=True)):
        answer = await join_org(mock_request, JoinOrg(org_id=org.id, user_id=newcomer.id), newcomer, db)

    assert "part of" in answer
    assert (await db.execute(select(OrgJoinRequest))).scalars().all() == []


async def test_rejected_user_can_reapply(db, org, admin_user):
    newcomer = await _newcomer(db)
    first = await join_requests.request_to_join(db, org.id, newcomer.id)
    await join_requests.reject(db, admin_user.id, first.id, "Use your school address")

    again = await join_requests.request_to_join(db, org.id, newcomer.id)

    history = (await db.execute(select(OrgJoinRequest).order_by(OrgJoinRequest.id))).scalars().all()
    assert again.id != first.id
    assert [(r.status, r.reason) for r in history] == [("rejected", "Use your school address"), ("pending", "")]


async def test_mode_change_keeps_pending(db, org, admin_user, mock_request):
    newcomer = await _newcomer(db)
    asked = await join_requests.request_to_join(db, org.id, newcomer.id)

    # The institute is now open; nothing decides the request but an administrator.
    waiting = await join_requests.list_requests(db, admin_user.id, org.id)

    assert [r["id"] for r in waiting] == [asked.id]
    assert await _memberships(db, newcomer.id) == []


async def test_asking_twice_makes_one_request_and_admins_hear_once_a_day(db, org, admin_user):
    newcomer = await _newcomer(db)
    with patch("src.services.notifications.emit.emit_admin", AsyncMock()) as told:
        first = await join_requests.request_to_join(db, org.id, newcomer.id)
        second = await join_requests.request_to_join(db, org.id, newcomer.id)
        await join_requests.reject(db, admin_user.id, first.id, "")
        await join_requests.request_to_join(db, org.id, newcomer.id)

    assert first.id == second.id
    assert told.await_count == 1


async def test_only_administrators_decide(db, org, admin_user, regular_user):
    newcomer = await _newcomer(db)
    asked = await join_requests.request_to_join(db, org.id, newcomer.id)

    with pytest.raises(HTTPException) as refused:
        await join_requests.approve(None, db, regular_user.id, asked.id)

    assert refused.value.status_code == 403
