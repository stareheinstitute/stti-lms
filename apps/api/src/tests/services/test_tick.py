"""The rules of the minute tick (plan step 01.01)."""

import asyncio
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.background import FinishBackgroundWork, finish_with_request
from src.core.events import events
from src.core.events.database import get_db_session
from src.db.scheduled_jobs import Job, JobSchedule
from src.routers import internal_jobs
from src.services.jobs import queue, tick
from src.services.jobs.schedules import Schedule

NOW = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)


async def test_overlapping_ticks_run_a_job_once(engine, db, monkeypatch):
    runs = []
    sessions = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def work(session, now):
        runs.append(now)
        async with sessions() as other:
            await tick.run_due_jobs(other, now + timedelta(seconds=61))

    monkeypatch.setattr(tick, "active_schedules", lambda: [Schedule("slow", 60, work)])

    await tick.run_due_jobs(db, NOW)

    assert runs == [NOW]


async def test_missed_ticks_do_not_flood(db, monkeypatch):
    runs = []

    async def work(session, now):
        runs.append(now)

    monkeypatch.setattr(tick, "active_schedules", lambda: [Schedule("hourly", 3600, work)])

    await tick.run_due_jobs(db, NOW)
    await tick.run_due_jobs(db, NOW + timedelta(minutes=30))
    await tick.run_due_jobs(db, NOW + timedelta(hours=9))

    assert runs == [NOW, NOW + timedelta(hours=9)]


async def test_failed_job_retries_then_parks(db, monkeypatch):
    attempts = []

    async def broken(session, payload):
        attempts.append(payload)
        raise RuntimeError("mail server away")

    monkeypatch.setattr(tick, "active_schedules", lambda: [])
    monkeypatch.setitem(queue.HANDLERS, "send", broken)
    job = await queue.enqueue(db, "send", {"id": 7}, run_after=NOW)

    for minutes in (0, 1, 10, 20, 30, 40):
        await tick.run_due_jobs(db, NOW + timedelta(minutes=minutes))

    row = await db.get(Job, job.id, populate_existing=True)
    assert len(attempts) == 3
    assert (row.status, row.attempts) == ("failed", 3)
    assert row.last_error == "RuntimeError: mail server away"


async def test_failing_schedule_records_why_and_lets_others_run(db, monkeypatch):
    async def broken(session, now):
        raise ValueError("bad row")

    async def fine(session, now):
        return None

    monkeypatch.setattr(
        tick, "active_schedules", lambda: [Schedule("broken", 60, broken), Schedule("fine", 60, fine)]
    )

    report = await tick.run_due_jobs(db, NOW)

    row = await db.get(JobSchedule, "broken", populate_existing=True)
    assert (report.ran, report.failed) == (["fine"], ["broken"])
    assert row.last_error == "ValueError: bad row"
    assert row.locked_until is None


async def test_tick_stops_before_time_limit(db, monkeypatch):
    seconds = [0.0]
    runs = []

    async def long_work(session, now):
        runs.append("long")
        seconds[0] += 241

    async def after(session, now):
        runs.append("after")

    monkeypatch.setattr(
        tick, "active_schedules", lambda: [Schedule("long", 60, long_work), Schedule("after", 60, after)]
    )

    await tick.run_due_jobs(db, NOW, clock=lambda: seconds[0])

    assert runs == ["long"]


async def test_tick_rejects_wrong_secret(db, monkeypatch):
    runs = []

    async def work(session, now):
        runs.append(now)

    async def session():
        yield db

    monkeypatch.setattr(tick, "active_schedules", lambda: [Schedule("job", 60, work)])
    app = FastAPI()
    app.include_router(internal_jobs.router, prefix="/api/v1/internal")
    app.dependency_overrides[get_db_session] = session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        monkeypatch.delenv("STTIHUB_CRON_SECRET", raising=False)
        unset = await client.post("/api/v1/internal/tick", headers={"X-Cron-Secret": ""})
        monkeypatch.setenv("STTIHUB_CRON_SECRET", "test-cron-secret")
        missing = await client.post("/api/v1/internal/tick")
        wrong = await client.post("/api/v1/internal/tick", headers={"X-Cron-Secret": "nope"})
        assert runs == []
        right = await client.post("/api/v1/internal/tick", headers={"X-Cron-Secret": "test-cron-secret"})

    assert [unset.status_code, missing.status_code, wrong.status_code] == [404, 404, 404]
    assert right.json() == {"ran": ["job"], "failed": []}


async def test_serverless_startup_creates_no_background_task(monkeypatch):
    async def connect(app):
        return None

    monkeypatch.setenv("STTIHUB_SERVERLESS", "true")
    monkeypatch.setattr(events, "connect_to_db", connect)
    monkeypatch.setattr(events, "init_logging", lambda: None)
    before = asyncio.all_tasks()

    await events.startup_app(FastAPI())()

    assert asyncio.all_tasks() == before


async def test_serverless_response_waits_for_work_started_beside_it():
    order = []

    async def quick_work():
        await asyncio.sleep(0.05)
        order.append("work done")

    async def app(scope, receive, send):
        finish_with_request(asyncio.create_task(quick_work()))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    async def send(message):
        order.append(message["type"])

    await FinishBackgroundWork(app)({"type": "http"}, None, send)

    assert order == ["http.response.start", "work done", "http.response.body"]
