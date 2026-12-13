"""Google Meet, Zoom and the queued work that makes meetings (03.03, 03.04)."""

from datetime import date
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlmodel import select

from src.db.class_sessions import ClassSession, ClassSessionPrivate
from src.db.integration_credentials import IntegrationCredential
from src.db.scheduled_jobs import Job
from src.services.classes import classes, sessions
from src.services.meetings import service
from src.services.meetings.google_meet import GoogleMeetProvider
from src.services.meetings.provider import (
    Meeting,
    MeetingMissing,
    MeetingRequest,
    ProviderNotConnected,
    ProviderRefused,
    ProviderUnavailable,
)
from src.services.meetings.zoom import ZoomProvider, ZoomSettings
from src.services.rules.store import save_group
from src.services.webhooks.crypto import encrypt_secret

REQUEST = MeetingRequest(
    session_uuid="session_abc", title="Evening",
    starts_at=__import__("datetime").datetime(2099, 1, 5, 9, 0, tzinfo=__import__("datetime").timezone.utc),
    ends_at=__import__("datetime").datetime(2099, 1, 5, 10, 0, tzinfo=__import__("datetime").timezone.utc),
)


# ── technical helpers: how to fake HTTP and the provider, never what a test expects ──


def client_for(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


class Sleeps:
    def __init__(self):
        self.waited: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waited.append(seconds)


class FakeProvider:
    """A provider that records what it was asked and answers from a script."""

    name = "zoom"

    def __init__(self, *, create_state="ready"):
        self.calls: list[tuple] = []
        self._create_state = create_state

    async def create(self, request):
        self.calls.append(("create", request.session_uuid))
        if self._create_state == "pending":
            return Meeting("evt-1", None, None, "pending")
        return Meeting("evt-1", "https://zoom.us/j/1", "https://zoom.us/s/1", "ready")

    async def update(self, external_id, request):
        self.calls.append(("update", external_id, request.starts_at))
        return Meeting(external_id, "https://zoom.us/j/1", "https://zoom.us/s/1", "ready")

    async def fetch(self, external_id):
        self.calls.append(("fetch", external_id))
        return Meeting(external_id, "https://meet.google.com/abc-defg-hij", None, "ready")

    async def cancel(self, external_id):
        self.calls.append(("cancel", external_id))


async def a_live_session(db, org, admin_user, course, *, name="Evening", day=date(2099, 1, 5)):
    klass = await classes.create_class(
        db, admin_user.id, org.id, name, course_uuid=course.course_uuid, starts_on=day, ends_on=day,
    )
    await save_group(db, admin_user.id, "class", klass.class_uuid, "delivery", {"live_classes": True})
    await sessions.add_rule(db, admin_user.id, klass.class_uuid, weekday=day.weekday(), starts_at="09:00", duration_minutes=60)
    row = await db.execute(select(ClassSession).where(ClassSession.class_id == klass.id))
    return klass, row.scalars().first()


def use_provider(monkeypatch, provider):
    async def factory(db, org_id):
        return provider

    monkeypatch.setitem(service.PROVIDER_FACTORIES, "zoom", factory)


# ── Google Meet ──────────────────────────────────────────────────────────


def google_with(handler, *, on_revoked=None, sleep=None):
    return GoogleMeetProvider(
        client_for(handler), client_id="id", client_secret="secret", refresh_token="refresh",
        on_revoked=on_revoked or AsyncMock(), sleep=sleep or Sleeps(),
    )


def google_api(events_answers):
    """A Google that gives a token and then each answer in ``events_answers``."""
    answers = list(events_answers)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "token", "expires_in": 3600})
        return answers.pop(0) if len(answers) > 1 else answers[0]

    return handler, seen


async def test_pending_conference_is_retried(db, org, admin_user, course, monkeypatch):
    klass, session = await a_live_session(db, org, admin_user, course)
    provider = FakeProvider(create_state="pending")
    use_provider(monkeypatch, provider)
    await service.request_meeting(db, admin_user.id, klass.class_uuid, session.session_uuid, "zoom")

    await service.run_meeting_sync(db, {"session_id": session.id, "polls": 0})

    private = await db.get(ClassSessionPrivate, session.id)
    assert private.sync_state == "pending"
    again = (await db.execute(select(Job).where(Job.kind == "meeting_sync", Job.payload["polls"].as_integer() == 1))).scalars().all()
    assert len(again) == 1

    await service.run_meeting_sync(db, {"session_id": session.id, "polls": 1})

    await db.refresh(session)
    await db.refresh(private)
    assert private.sync_state == "ready"
    assert session.join_url == "https://meet.google.com/abc-defg-hij"
    assert provider.calls == [("create", session.session_uuid), ("fetch", "evt-1")]


async def test_google_reports_a_conference_that_is_still_pending():
    handler, _ = google_api([httpx.Response(200, json={
        "id": "evt", "conferenceData": {"createRequest": {"status": {"statusCode": "pending"}}},
    })])

    meeting = await google_with(handler).create(REQUEST)

    assert (meeting.state, meeting.join_url) == ("pending", None)


async def test_revoked_token_is_reported(db, org, admin_user, course, monkeypatch):
    klass, session = await a_live_session(db, org, admin_user, course)
    session.provider, session.join_url = "google_meet", "https://meet.google.com/old-link-here"
    db.add(IntegrationCredential(org_id=org.id, provider="google_calendar", encrypted_token=encrypt_secret("refresh")))
    await db.commit()
    monkeypatch.setenv("STTIHUB_GOOGLE_CALENDAR_CLIENT_ID", "id")
    monkeypatch.setenv("STTIHUB_GOOGLE_CALENDAR_CLIENT_SECRET", "secret")
    revoked = lambda request: httpx.Response(400, json={"error": "invalid_grant"})  # noqa: E731
    monkeypatch.setattr(service, "new_http_client", lambda: client_for(revoked))

    with patch("src.services.notifications.emit.emit_admin", AsyncMock()) as told:
        await service.run_meeting_sync(db, {"session_id": session.id, "polls": 0})

    credential = (await db.execute(select(IntegrationCredential))).scalars().first()
    private = await db.get(ClassSessionPrivate, session.id)
    await db.refresh(session)
    assert credential.status == "disconnected"
    assert told.await_count == 1
    assert private.sync_state == "failed"
    assert session.join_url == "https://meet.google.com/old-link-here"


async def test_provider_errors_back_off():
    handler, seen = google_api([httpx.Response(503), httpx.Response(503), httpx.Response(200, json={"id": "evt", "hangoutLink": "https://meet.google.com/abc-defg-hij"})])
    sleeps = Sleeps()

    meeting = await google_with(handler, sleep=sleeps).create(REQUEST)

    assert meeting.join_url == "https://meet.google.com/abc-defg-hij"
    assert sleeps.waited == [1.0, 2.0]
    assert [r.url.host for r in seen].count("www.googleapis.com") == 3


async def test_provider_gives_up_after_three_tries():
    handler, seen = google_api([httpx.Response(503)])

    with pytest.raises(ProviderUnavailable):
        await google_with(handler).create(REQUEST)

    assert [r.url.host for r in seen].count("www.googleapis.com") == 3


async def test_reschedule_keeps_link(db, org, admin_user, course, monkeypatch):
    klass, session = await a_live_session(db, org, admin_user, course)
    provider = FakeProvider()
    use_provider(monkeypatch, provider)
    await service.request_meeting(db, admin_user.id, klass.class_uuid, session.session_uuid, "zoom")
    await service.run_meeting_sync(db, {"session_id": session.id, "polls": 0})
    link_before = (await db.get(ClassSession, session.id)).join_url
    moved_to = __import__("datetime").datetime(2099, 1, 5, 14, 0, tzinfo=__import__("datetime").timezone.utc)

    await sessions.change_session(
        db, admin_user.id, klass.class_uuid, session.session_uuid, starts_at=moved_to,
        ends_at=moved_to.replace(hour=15),
    )
    await service.run_meeting_sync(db, {"session_id": session.id, "polls": 0})

    await db.refresh(session)
    assert session.join_url == link_before == "https://zoom.us/j/1"
    assert [call[0] for call in provider.calls] == ["create", "update"]
    assert provider.calls[1][1:] == ("evt-1", moved_to)


async def test_meeting_creation_is_idempotent(db, org, admin_user, course, monkeypatch):
    klass, session = await a_live_session(db, org, admin_user, course)
    provider = FakeProvider()
    use_provider(monkeypatch, provider)
    await service.request_meeting(db, admin_user.id, klass.class_uuid, session.session_uuid, "zoom")

    await service.run_meeting_sync(db, {"session_id": session.id, "polls": 0})
    await service.run_meeting_sync(db, {"session_id": session.id, "polls": 0})

    assert [call[0] for call in provider.calls].count("create") == 1


# ── Zoom ─────────────────────────────────────────────────────────────────

SETTINGS = ZoomSettings(account_id="acct", client_id="cid", client_secret="sec", host_email="host@example.org")


def zoom_api(answers):
    answers = list(answers)
    tokens: list[httpx.Request] = []
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "zoom.us":
            tokens.append(request)
            return httpx.Response(200, json={"access_token": f"token-{len(tokens)}", "expires_in": 3600})
        calls.append(request)
        return answers.pop(0) if len(answers) > 1 else answers[0]

    return handler, tokens, calls


CREATED = httpx.Response(201, json={"id": 123, "join_url": "https://zoom.us/j/123", "start_url": "https://zoom.us/s/123"})


async def test_zoom_token_refreshes_once():
    handler, tokens, calls = zoom_api([httpx.Response(401, json={"code": 124}), CREATED])

    meeting = await ZoomProvider(client_for(handler), SETTINGS, sleep=Sleeps()).create(REQUEST)

    assert meeting.join_url == "https://zoom.us/j/123"
    assert len(tokens) == 2
    assert [c.headers["Authorization"] for c in calls] == ["Bearer token-1", "Bearer token-2"]
    assert calls[0].url.path == "/v2/users/host@example.org/meetings"


async def test_zoom_gives_up_when_a_fresh_token_is_refused_too():
    handler, tokens, _ = zoom_api([httpx.Response(401)])

    with pytest.raises(ProviderRefused):
        await ZoomProvider(client_for(handler), SETTINGS, sleep=Sleeps()).create(REQUEST)

    assert len(tokens) == 2


async def test_zoom_rate_limit_backs_off():
    handler, _, calls = zoom_api([httpx.Response(429), CREATED])
    sleeps = Sleeps()

    await ZoomProvider(client_for(handler), SETTINGS, sleep=sleeps).create(REQUEST)

    assert sleeps.waited == [1.0]
    assert len(calls) == 2


async def test_missing_meeting_is_reported(db, org, admin_user, course, monkeypatch):
    klass, session = await a_live_session(db, org, admin_user, course)
    handler, _, _ = zoom_api([httpx.Response(404, json={"code": 3001})])
    monkeypatch.setenv("STTIHUB_ZOOM_ACCOUNT_ID", "acct")
    monkeypatch.setenv("STTIHUB_ZOOM_CLIENT_ID", "cid")
    monkeypatch.setenv("STTIHUB_ZOOM_CLIENT_SECRET", "sec")
    monkeypatch.setenv("STTIHUB_ZOOM_HOST_EMAIL", "host@example.org")
    monkeypatch.setattr(service, "new_http_client", lambda: client_for(handler))
    session.provider = "zoom"
    db.add(ClassSessionPrivate(session_id=session.id, external_id="123"))
    await db.commit()

    await service.run_meeting_sync(db, {"session_id": session.id, "polls": 0})

    private = await db.get(ClassSessionPrivate, session.id)
    await db.refresh(private)
    assert private.sync_state == "failed"
    assert "deleted in Zoom" in private.error
    assert private.external_id is None


async def test_host_overlap_is_warned(db, org, admin_user, course, monkeypatch):
    first_class, first = await a_live_session(db, org, admin_user, course, name="Morning")
    second_class, second = await a_live_session(db, org, admin_user, course, name="Also morning")
    use_provider(monkeypatch, FakeProvider())
    first.provider = "zoom"
    await db.commit()
    # Half an hour later, so the two meetings overlap for half an hour.
    await sessions.change_session(
        db, admin_user.id, second_class.class_uuid, second.session_uuid,
        starts_at=second.starts_at.replace(minute=30), ends_at=second.ends_at.replace(minute=30),
    )

    answer = await service.request_meeting(db, admin_user.id, second_class.class_uuid, second.session_uuid, "zoom")

    assert [w["class"] for w in answer["overlaps"]] == ["Morning"]


async def test_an_option_that_is_not_set_up_is_not_offered(db, org, monkeypatch):
    for name in ("ACCOUNT_ID", "CLIENT_ID", "CLIENT_SECRET", "HOST_EMAIL"):
        monkeypatch.delenv(f"STTIHUB_ZOOM_{name}", raising=False)
    monkeypatch.delenv("STTIHUB_GOOGLE_CALENDAR_CLIENT_ID", raising=False)

    assert await service.available_providers(db, org.id) == ["manual"]
