"""Support tickets and their email (src/services/support/tickets.py, emails.py)."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from sqlmodel import select

from src.db.support import SupportTicket
from src.db.user_organizations import UserOrganization
from src.db.users import User
from src.services.email.pipeline import render_email
from src.services.support import emails, tickets

pytestmark = pytest.mark.asyncio

NOW = datetime(2027, 1, 10, 12, tzinfo=timezone.utc)


@pytest.fixture
def sent_emails():
    """The emails the digest and answers would send, as (recipient, items) pairs."""
    sent: list[tuple[str, list[dict]]] = []

    def fake_send(template, to, context=None, org=None, category=None, **_):
        sent.append((to, (context or {}).get("items", [])))
        return True

    with patch("src.services.email.pipeline.send_email", side_effect=fake_send):
        yield sent


async def add_member(db, org, role, user_id):
    db.add(User(
        id=user_id, username=f"user{user_id}", first_name=f"Person{user_id}", last_name="Test", email=f"user{user_id}@test.com",
        password="x", user_uuid=f"user_u{user_id}", creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(UserOrganization(user_id=user_id, org_id=org.id, role_id=role.id, creation_date=str(datetime.now()), update_date=str(datetime.now())))
    await db.commit()


# ── privacy and text ─────────────────────────────────────────────────────


async def test_ticket_is_private(db, org, admin_user, user_role):
    await add_member(db, org, user_role, 41)
    await add_member(db, org, user_role, 42)
    ticket = await tickets.open_ticket(db, 41, org.id, "Cannot see my grades", "Nothing shows on the progress page.", NOW)

    with pytest.raises(HTTPException) as reading:
        await tickets.conversation(db, 42, ticket.ticket_uuid)
    with pytest.raises(HTTPException) as replying:
        await tickets.reply(db, 42, ticket.ticket_uuid, "me too please", NOW)
    with pytest.raises(HTTPException) as closing:
        await tickets.close(db, 42, ticket.ticket_uuid, NOW)
    own = await tickets.conversation(db, 41, ticket.ticket_uuid)
    as_admin = await tickets.conversation(db, admin_user.id, ticket.ticket_uuid)

    assert (reading.value.status_code, replying.value.status_code, closing.value.status_code) == (403, 403, 403)
    assert own["subject"] == as_admin["subject"] == "Cannot see my grades"
    assert [t["ticket_uuid"] for t in await tickets.my_tickets(db, 42, org.id)] == []


async def test_only_administrators_read_the_queue(db, org, admin_user, user_role):
    await add_member(db, org, user_role, 41)
    await tickets.open_ticket(db, 41, org.id, "Cannot see my grades", "Nothing shows on the progress page.", NOW)

    with pytest.raises(HTTPException) as refused:
        await tickets.queue(db, 41, org.id)
    waiting = await tickets.queue(db, admin_user.id, org.id, "open")

    assert refused.value.status_code == 403
    assert waiting["total"] == 1 and waiting["tickets"][0]["student"] == "Person41 Test"


async def test_ticket_text_is_escaped(db, org, admin_user, user_role):
    await add_member(db, org, user_role, 41)
    ticket = await tickets.open_ticket(db, 41, org.id, "<script>alert(1)</script>", "<img src=x onerror=alert(2)> help", NOW)

    stored = await tickets.conversation(db, 41, ticket.ticket_uuid)
    email = render_email("notifications.digest", {"base_url": "https://example.test", "items": [{"title": stored["subject"], "body": stored["messages"][0]["body"], "path": "/x"}]})

    assert stored["subject"] == "<script>alert(1)</script>"  # kept as typed; every renderer must show it as text
    assert "<script>" not in email.html and "&lt;script&gt;" in email.html
    assert "<img src=x" not in email.html


# ── the ticket's turns ───────────────────────────────────────────────────


async def test_reply_reopens_ticket(db, org, admin_user, user_role, sent_emails):
    await add_member(db, org, user_role, 41)
    ticket = await tickets.open_ticket(db, 41, org.id, "Cannot see my grades", "Nothing shows on the progress page.", NOW)

    # The same row is returned each time, so each state is read before the next step.
    status_after_answer = (await tickets.reply(db, admin_user.id, ticket.ticket_uuid, "Try again now, it is fixed.", NOW)).status
    closed = await tickets.close(db, 41, ticket.ticket_uuid, NOW)
    status_after_close, closed_at = closed.status, closed.closed_at
    reopened_by_student = await tickets.reply(db, 41, ticket.ticket_uuid, "It works, thank you!", NOW)
    status_after_student_reply, closed_at_after_student_reply = reopened_by_student.status, reopened_by_student.closed_at
    await tickets.close(db, admin_user.id, ticket.ticket_uuid, NOW)
    reopened_by_admin = await tickets.reply(db, admin_user.id, ticket.ticket_uuid, "Glad it works. Reopening to note the cause.", NOW)

    assert status_after_answer == "answered"
    assert status_after_close == "closed" and closed_at is not None
    assert status_after_student_reply == "open" and closed_at_after_student_reply is None
    assert reopened_by_admin.status == "answered" and reopened_by_admin.closed_at is None
    assert [m["from_staff"] for m in (await tickets.conversation(db, 41, ticket.ticket_uuid))["messages"]] == [False, True, False, True]


async def test_an_answer_emails_the_student_once(db, org, admin_user, user_role, sent_emails):
    await add_member(db, org, user_role, 41)
    ticket = await tickets.open_ticket(db, 41, org.id, "Cannot see my grades", "Nothing shows on the progress page.", NOW)

    await tickets.reply(db, admin_user.id, ticket.ticket_uuid, "Try again now, it is fixed.", NOW)

    assert [to for to, _ in sent_emails] == ["user41@test.com"]


async def test_five_new_tickets_a_day_per_person(db, org, user_role):
    await add_member(db, org, user_role, 41)
    for number in range(5):
        await tickets.open_ticket(db, 41, org.id, f"Question {number}", "Please could someone help me.", NOW)

    with pytest.raises(HTTPException) as refused:
        await tickets.open_ticket(db, 41, org.id, "Question 6", "Please could someone help me.", NOW)
    next_day = await tickets.open_ticket(db, 41, org.id, "Question 6", "Please could someone help me.", NOW + timedelta(days=1, minutes=1))

    assert refused.value.status_code == 429
    assert next_day.subject == "Question 6"


async def test_a_blank_subject_or_message_is_refused(db, org, user_role):
    await add_member(db, org, user_role, 41)

    with pytest.raises(HTTPException) as no_subject:
        await tickets.open_ticket(db, 41, org.id, "  ", "Please could someone help me.", NOW)
    with pytest.raises(HTTPException) as no_message:
        await tickets.open_ticket(db, 41, org.id, "Question", "hi", NOW)

    assert (no_subject.value.status_code, no_message.value.status_code) == (422, 422)


# ── email stays inside the provider's allowance ──────────────────────────


async def test_support_email_is_batched(db, org, admin_user, user_role, sent_emails):
    for student_id in (41, 42, 43):
        await add_member(db, org, user_role, student_id)
        for number in range(2):
            await tickets.open_ticket(db, student_id, org.id, f"Question {student_id}-{number}", "Please could someone help me.", NOW)

    first_run = await emails.send_admin_digest(db, NOW + timedelta(minutes=5))
    second_run = await emails.send_admin_digest(db, NOW + timedelta(minutes=20))

    assert first_run == 1 and second_run == 0
    assert len(sent_emails) == 1
    recipient, items = sent_emails[0]
    assert recipient == "admin@test.com"
    assert len(items) == 6
    waiting = (await db.execute(select(SupportTicket).where(SupportTicket.admin_notified_at.is_(None)))).scalars().all()
    assert waiting == []


async def test_a_student_reply_puts_the_ticket_in_the_next_digest(db, org, admin_user, user_role, sent_emails):
    await add_member(db, org, user_role, 41)
    ticket = await tickets.open_ticket(db, 41, org.id, "Cannot see my grades", "Nothing shows on the progress page.", NOW)
    await emails.send_admin_digest(db, NOW + timedelta(minutes=5))
    await tickets.reply(db, admin_user.id, ticket.ticket_uuid, "Try again now, it is fixed.", NOW + timedelta(minutes=10))
    sent_emails.clear()

    await tickets.reply(db, 41, ticket.ticket_uuid, "Still not working, sorry.", NOW + timedelta(minutes=30))
    await emails.send_admin_digest(db, NOW + timedelta(minutes=45))

    assert [to for to, _ in sent_emails] == ["admin@test.com"]


async def test_when_the_daily_budget_is_used_nothing_more_is_emailed_and_nothing_is_lost(db, org, admin_user, user_role, sent_emails, monkeypatch):
    monkeypatch.setenv("STTIHUB_SUPPORT_EMAIL_DAILY_BUDGET", "0")
    await add_member(db, org, user_role, 41)
    ticket = await tickets.open_ticket(db, 41, org.id, "Cannot see my grades", "Nothing shows on the progress page.", NOW)

    sent_now = await emails.send_admin_digest(db, NOW + timedelta(minutes=5))
    monkeypatch.setenv("STTIHUB_SUPPORT_EMAIL_DAILY_BUDGET", "60")
    sent_later = await emails.send_admin_digest(db, NOW + timedelta(minutes=20))

    assert sent_now == 0 and sent_later == 1
    assert [to for to, _ in sent_emails] == ["admin@test.com"]
    assert (await tickets.conversation(db, 41, ticket.ticket_uuid))["status"] == "open"
