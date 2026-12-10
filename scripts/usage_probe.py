"""A scripted classroom against the live site (plan step 01.05).

Creates temporary students, has them sign in, open a course, complete lessons
and message each other, prints what happened, then deletes the students.

Run it yourself from apps/api (it uses the deployed database and signs in):

    uv run --env-file ../../.env.deploy.local python ../../scripts/usage_probe.py https://stti-lms.vercel.app

Needs one published, public course with at least one lesson. If it is stopped
half way, `--cleanup-only` removes the temporary students.
"""

import argparse
import asyncio
import os
import random
import secrets
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))

import httpx  # noqa: E402
from sqlmodel import col, delete, select  # noqa: E402
from sqlmodel.ext.asyncio.session import AsyncSession  # noqa: E402

from cli import _async_engine  # noqa: E402
from src.db.organizations import Organization  # noqa: E402
from src.db.user_organizations import UserOrganization  # noqa: E402
from src.db.users import User  # noqa: E402
from src.security.security import security_hash_password  # noqa: E402

STUDENT_ROLE_ID = 4
EMAIL_PREFIX, EMAIL_DOMAIN = "lms-probe-", "@example.com"
# Sign-in allows 30 attempts per 5 minutes from one address.
SECONDS_BETWEEN_SIGN_INS = 11
# What an open tab does on the deployed site: ask for news every 30 seconds.
POLL_SECONDS = 30

statuses: Counter = Counter()
durations: list[float] = []
failures: Counter = Counter()


async def create_students(db: AsyncSession, org_id: int, count: int, password: str) -> list[str]:
    hashed, now = security_hash_password(password), str(datetime.now())
    emails = []
    for number in range(count):
        email = f"{EMAIL_PREFIX}{number}{EMAIL_DOMAIN}"
        user = User(
            username=f"lms_probe_{number}", first_name="Probe", last_name=str(number),
            email=email, password=hashed, user_uuid=f"user_{uuid4()}",
            email_verified=True, creation_date=now, update_date=now,
        )
        db.add(user)
        await db.flush()
        db.add(UserOrganization(
            user_id=user.id, org_id=org_id, role_id=STUDENT_ROLE_ID,
            creation_date=now, update_date=now,
        ))
        emails.append(email)
    await db.commit()
    return emails


async def delete_students(db: AsyncSession) -> int:
    """Deletes only the accounts this script makes."""
    ids = (await db.execute(
        select(User.id).where(
            col(User.email).startswith(EMAIL_PREFIX), col(User.email).endswith(EMAIL_DOMAIN)
        )
    )).scalars().all()
    if ids:
        await db.execute(delete(UserOrganization).where(col(UserOrganization.user_id).in_(ids)))
        await db.execute(delete(User).where(col(User.id).in_(ids)))
        await db.commit()
    return len(ids)


async def call(client: httpx.AsyncClient, label: str, method: str, path: str, **kwargs):
    started = time.monotonic()
    try:
        response = await client.request(method, path, **kwargs)
    except httpx.HTTPError as error:
        failures[f"{label}: {type(error).__name__}"] += 1
        return None
    durations.append(time.monotonic() - started)
    statuses[response.status_code] += 1
    if response.status_code >= 400:
        failures[f"{label}: HTTP {response.status_code}"] += 1
        return None
    return response.json() if response.content else {}


class Student:
    def __init__(self, base: str, email: str, password: str, org_slug: str):
        self.client = httpx.AsyncClient(base_url=f"{base}/api/v1", timeout=60, headers={"Origin": base})
        self.credentials = {"username": email, "password": password, "org_slug": org_slug}
        self.user_uuid = None
        self.conversation = None

    async def sign_in(self) -> bool:
        body = await call(self.client, "sign in", "POST", "/auth/login", data=self.credentials)
        if not body:
            return False
        self.client.headers["Authorization"] = f"Bearer {body['tokens']['access_token']}"
        self.user_uuid = body["user"]["user_uuid"]
        return True

    async def open_course_and_finish_a_lesson(self, course_uuid: str) -> None:
        course = await call(self.client, "open course", "GET", f"/courses/{course_uuid}/meta?slim=true")
        lessons = [a for c in (course or {}).get("chapters", []) for a in c.get("activities", [])]
        if not lessons:
            return
        lesson = random.choice(lessons)["activity_uuid"]
        await call(self.client, "open lesson", "GET", f"/activities/{lesson}")
        await call(self.client, "finish lesson", "POST", f"/trail/add_activity/{lesson}")

    async def study(self, org_id: int, course_uuid: str, classmate: "Student", until: float) -> None:
        tick = 0
        while time.monotonic() < until:
            await call(self.client, "check messages", "GET", f"/messaging/conversations?org_id={org_id}")
            await call(self.client, "check notifications", "GET", f"/notifications/counts?org_id={org_id}")
            # A new lesson about every 3 minutes, a message about every 5.
            if tick % 6 == 0:
                await self.open_course_and_finish_a_lesson(course_uuid)
            if tick % 10 == 1 and classmate.user_uuid:
                await self.send_message(org_id, classmate)
            tick += 1
            await asyncio.sleep(POLL_SECONDS + random.uniform(-3, 3))

    async def send_message(self, org_id: int, classmate: "Student") -> None:
        if not self.conversation:
            created = await call(
                self.client, "start chat", "POST", "/messaging/conversations",
                json={"org_id": org_id, "kind": "dm", "user_uuids": [classmate.user_uuid]},
            )
            self.conversation = (created or {}).get("conversation_uuid") or (created or {}).get("uuid")
        if self.conversation:
            await call(
                self.client, "send message", "POST",
                f"/messaging/conversations/{self.conversation}/messages", json={"content": "Test message"},
            )


async def classroom(base: str, org_id: int, org_slug: str, emails: list[str], password: str, minutes: int):
    students = [Student(base, email, password, org_slug) for email in emails]
    async with httpx.AsyncClient(base_url=f"{base}/api/v1", timeout=60) as anyone:
        courses = await call(anyone, "list courses", "GET", f"/courses/org_slug/{org_slug}/page/1/limit/10")
    if not courses:
        sys.exit("No published public course found. Publish one, make it public, and run again.")
    course_uuid = courses[0]["course_uuid"]
    until = time.monotonic() + minutes * 60

    async def attend(index: int) -> None:
        await asyncio.sleep(index * SECONDS_BETWEEN_SIGN_INS)
        student = students[index]
        if await student.sign_in():
            classmate = students[index ^ 1] if (index ^ 1) < len(students) else student
            await student.study(org_id, course_uuid, classmate, until)

    async def progress() -> None:
        while time.monotonic() < until:
            await asyncio.sleep(300)
            print(f"  {sum(statuses.values())} requests, {sum(failures.values())} failed", flush=True)

    reporter = asyncio.create_task(progress())
    try:
        await asyncio.gather(*(attend(i) for i in range(len(students))))
    finally:
        reporter.cancel()
        for student in students:
            await student.client.aclose()


def report(minutes: int) -> None:
    ordered = sorted(durations) or [0.0]
    print(f"\n=== {minutes} minute classroom ===")
    print(f"requests: {sum(statuses.values())}   by status: {dict(statuses)}")
    print(f"response time: typical {ordered[len(ordered) // 2]:.2f}s, slowest 5% over {ordered[int(len(ordered) * 0.95)]:.2f}s")
    for what, count in failures.most_common(10):
        print(f"  failed {count}x  {what}")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="https://stti-lms.vercel.app")
    parser.add_argument("--students", type=int, default=40)
    parser.add_argument("--minutes", type=int, default=60)
    parser.add_argument("--org", default="stti")
    parser.add_argument("--cleanup-only", action="store_true")
    args = parser.parse_args()

    engine = _async_engine(os.environ["STTIHUB_SQL_CONNECTION_STRING"])
    try:
        async with AsyncSession(engine, expire_on_commit=False) as db:
            print(f"removed {await delete_students(db)} students left from an earlier run")
            if args.cleanup_only:
                return
            org = (await db.execute(select(Organization).where(Organization.slug == args.org))).scalars().one()
            password = secrets.token_urlsafe(24)
            emails = await create_students(db, org.id, args.students, password)
        print(f"created {len(emails)} temporary students; running for {args.minutes} minutes", flush=True)
        try:
            await classroom(args.url.rstrip("/"), org.id, args.org, emails, password, args.minutes)
        finally:
            report(args.minutes)
            async with AsyncSession(engine, expire_on_commit=False) as db:
                print(f"removed {await delete_students(db)} temporary students")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
