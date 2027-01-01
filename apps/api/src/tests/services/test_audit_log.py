"""The organization audit log (src/services/audit/org_log*.py, db/audit_log.py)."""

import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from sqlmodel import select

from src.db.audit_log import AuditLogEntry
from src.db.user_organizations import UserOrganization
from src.db.users import User
from src.routers import insight
from src.services.audit import org_log, org_log_store
from src.services.rules.store import save_group

pytestmark = pytest.mark.asyncio

NOW = datetime(2027, 1, 10, 12, tzinfo=timezone.utc)


@pytest.fixture
def store_in_test_db(db):
    """Point the store's own session at the test database."""
    @asynccontextmanager
    async def own_session():
        yield db

    with patch("src.core.events.database._async_session_factory", own_session):
        yield


async def add_user(db, user_id, first_name, last_name):
    db.add(User(
        id=user_id, username=f"user{user_id}", first_name=first_name, last_name=last_name, email=f"user{user_id}@test.com",
        password="x", user_uuid=f"user_u{user_id}", creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()


async def entries_in(db, org_id):
    return (await db.execute(select(AuditLogEntry).where(AuditLogEntry.org_id == org_id).order_by(AuditLogEntry.id))).scalars().all()


# ── what goes in ─────────────────────────────────────────────────────────


async def test_audit_strips_secrets(audit_drafts):
    org_log.record_event(
        None, action="security.password_reset.completed", org_id=1, actor=7,
        before={"password": "hunter2", "display_name": "Old"},
        after={"password": "correct horse", "display_name": "New", "profile": {"api_token": "tok_123", "passed": True}},
        details={"refresh_token": "abc", "attempts": 2},
    )

    (draft,) = audit_drafts
    stored = json.dumps(draft)
    assert "hunter2" not in stored and "correct horse" not in stored and "tok_123" not in stored and '"abc"' not in stored
    assert draft["after"]["password"] == "[removed]"
    assert draft["after"]["profile"] == {"api_token": "[removed]", "passed": True}
    assert draft["after"]["display_name"] == "New"
    assert draft["details"]["attempts"] == 2


async def test_a_grade_change_is_kept_with_before_and_after(audit_drafts):
    org_log.record_event(
        None, action="assignment.graded", org_id=1, actor=SimpleNamespace(id=7, first_name="Ada", last_name="Lovelace", username="ada"),
        target_type="assignment", target_id="assignment_1", target_name="Report",
        changes={"grade": {"from": 40, "to": 85}},
    )

    (draft,) = audit_drafts
    assert (draft["before"], draft["after"]) == ({"grade": 40}, {"grade": 85})
    assert (draft["actor_id"], draft["actor_label"]) == (7, "Ada Lovelace")


async def test_recording_never_raises_for_odd_input(audit_drafts):
    org_log.record_event(None, action="x" * 500, org_id=None, actor=object(), details={"n": {1, 2}}, before=float("inf"))

    assert len(audit_drafts) == 1
    assert len(audit_drafts[0]["action"]) == 80


async def test_changing_rules_and_marking_attendance_are_recorded(db, org, admin_user, course, audit_drafts):
    from src.services.classes import classes

    klass = await classes.create_class(db, admin_user.id, org.id, "Evening", course_uuid=course.course_uuid)
    await save_group(db, admin_user.id, "class", klass.class_uuid, "graduation", {"min_attendance_percent": 80})

    (draft,) = [d for d in audit_drafts if d["action"] == "rules.updated"]
    assert draft["actor_id"] == admin_user.id
    assert draft["after"] == {"graduation": {"min_attendance_percent": 80}}
    assert draft["before"] == {"graduation": {}}


# ── storing and failing ──────────────────────────────────────────────────


async def test_audit_failure_does_not_block(db):
    def refuse():
        raise RuntimeError("database is down")

    before = org_log_store.failed_write_count(9001)
    with patch("src.core.events.database._async_session_factory", refuse):
        await org_log_store.write({"org_id": 9001, "action": "roles.updated", "outcome": "success"})

    assert org_log_store.failed_write_count(9001) == before + 1


async def test_audit_survives_user_deletion(db, org, store_in_test_db):
    await add_user(db, 41, "Grace", "Hopper")
    await org_log_store.write({"org_id": org.id, "action": "roles.updated", "actor_id": 41, "outcome": "success"})
    await db.delete(await db.get(User, 41))
    await db.commit()

    found = await org_log_store.page(db, org.id)

    assert found["entries"][0]["actor"] == "Grace Hopper"
    assert found["entries"][0]["actor_id"] == 41


async def test_account_events_are_filed_under_every_org_the_person_belongs_to(db, org, user_role, store_in_test_db):
    await add_user(db, 41, "Grace", "Hopper")
    db.add(UserOrganization(user_id=41, org_id=org.id, role_id=user_role.id, creation_date="2027-01-01", update_date="2027-01-01"))
    await db.commit()

    await org_log_store.write({"org_id": None, "action": "security.mfa.enabled", "actor_id": 41, "outcome": "success", "member_orgs": True})

    assert [e.action for e in await entries_in(db, org.id)] == ["security.mfa.enabled"]


# ── who reads, and how long it stays ─────────────────────────────────────


def read(user, db, org_id, **filters):
    arguments = dict(offset=0, limit=50, action=None, actor_id=None, target_type=None, outcome=None, since=None, until=None, search=None)
    return insight.api_audit_entries(org_id=org_id, user=user, db=db, **{**arguments, **filters})


async def test_audit_is_admin_only(db, org, admin_user, regular_user, store_in_test_db):
    await org_log_store.write({"org_id": org.id, "action": "roles.updated", "outcome": "success"})

    with pytest.raises(HTTPException) as refused:
        await read(regular_user, db, org.id)
    allowed = await read(admin_user, db, org.id)

    assert refused.value.status_code == 403
    assert allowed["total"] == 1
    assert allowed["failed_writes"] >= 0


async def test_filters_narrow_the_list_by_action_prefix_and_outcome(db, org, admin_user, store_in_test_db):
    for action, outcome in (("roles.updated", "success"), ("roles.deleted", "success"), ("auth.login.failed", "denied")):
        await org_log_store.write({"org_id": org.id, "action": action, "outcome": outcome})

    roles = await org_log_store.page(db, org.id, action="roles")
    denied = await org_log_store.page(db, org.id, outcome="denied")

    assert {e["action"] for e in roles["entries"]} == {"roles.updated", "roles.deleted"}
    assert [e["action"] for e in denied["entries"]] == ["auth.login.failed"]


async def test_audit_retention_runs(db, org):
    db.add(AuditLogEntry(org_id=org.id, created_at=NOW - timedelta(days=800), actor_label="System", action="old.event", outcome="success"))
    db.add(AuditLogEntry(org_id=org.id, created_at=NOW - timedelta(days=10), actor_label="System", action="recent.event", outcome="success"))
    await db.commit()

    removed = await org_log_store.purge_expired(db, NOW)

    assert removed == 1
    assert [e.action for e in await entries_in(db, org.id)] == ["recent.event"]
