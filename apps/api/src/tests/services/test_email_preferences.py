"""Who must not be mailed, and the links background mail builds."""

from src.db.email_preferences import EmailPreference
from src.services.email import links
from src.services.email.preferences import get_opted_out_user_ids, suppress_address


async def test_empty_input_returns_nobody(db):
    assert await get_opted_out_user_ids(db, []) == set()


async def test_opted_out_and_suppressed_users_are_returned(db, admin_user, regular_user):
    db.add(EmailPreference(user_id=admin_user.id, lifecycle_opt_out=True))
    await db.commit()

    assert await get_opted_out_user_ids(db, [admin_user.id, regular_user.id]) == {admin_user.id}

    await suppress_address(db, regular_user.email, "bounce")

    assert await get_opted_out_user_ids(db, [admin_user.id, regular_user.id]) == {admin_user.id, regular_user.id}


async def test_org_base_url_strips_a_trailing_slash(monkeypatch):
    async def fake(org_slug, request=None, db_session=None, org_id=None):
        return "https://acme.test/"

    monkeypatch.setattr(links, "get_org_signup_base_url", fake)

    assert await links.org_base_url("acme") == "https://acme.test"


def test_a_course_link_uses_the_bare_uuid():
    assert links.public_course_url("https://acme.test", "course_abc") == "https://acme.test/course/abc"
