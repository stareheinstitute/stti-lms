"""The platform console is closed: it served the multi-organisation product."""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException

from src.db.users import AnonymousUser, PublicUser
from src.security.backoffice import refuse_backoffice_console, require_backoffice


def test_every_request_is_refused_with_the_detail_the_web_client_matches():
    with pytest.raises(HTTPException) as exc_info:
        refuse_backoffice_console()
    assert exc_info.value.status_code == 403
    assert exc_info.value.detail["error"] == "ee_required"
    assert exc_info.value.detail["feature"] == "backoffice"


async def test_backoffice_staff_are_refused_before_the_database_is_read(db):
    staff = PublicUser(
        id=90, username="sadmin", first_name="Super", last_name="Admin",
        email="sadmin90@test.com", user_uuid="user_sadmin90",
    )
    checker = AsyncMock(return_value=True)
    with patch("src.security.backoffice.is_user_backoffice_staff", new=checker):
        with pytest.raises(HTTPException) as exc_info:
            await require_backoffice(current_user=staff, db_session=db)
    assert exc_info.value.status_code == 403
    checker.assert_not_awaited()


async def test_anonymous_callers_get_401_so_the_refusal_is_no_oracle(db):
    with pytest.raises(HTTPException) as exc_info:
        await require_backoffice(current_user=AnonymousUser(), db_session=db)
    assert exc_info.value.status_code == 401
