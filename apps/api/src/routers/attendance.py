"""Marking attendance, and reading it back (staff see classes; students see themselves)."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.security.org_auth import require_org_membership
from src.services.attendance import marking, reports, roster, standings
from src.services.calendar.types import iso_utc
from src.services.classes import access

router = APIRouter()


class Mark(BaseModel):
    user_id: int
    status: Literal["present", "late", "absent", "excused"]


class SessionMarks(BaseModel):
    marks: list[Mark]


def _summary(summary) -> dict:
    return {
        "attended": summary.attended, "absent": summary.absent, "excused_excluded": summary.excused_excluded,
        "unmarked": summary.unmarked, "percent": summary.percent,
    }


def _standing(entry: dict) -> dict:
    found = {"user_id": entry["user_id"], "name": entry["name"], "summary": _summary(entry["summary"])}
    if "sessions" in entry:
        found["sessions"] = [{**s, "starts_at": iso_utc(s["starts_at"])} for s in entry["sessions"]]
    return found


# Fixed paths come first so "mine" is never read as a class uuid.


@router.get("/mine", summary="My attendance in each of my classes")
async def api_my_attendance(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    await require_org_membership(user.id, org_id, db)
    return [
        {
            "class_uuid": c["class_uuid"], "class_name": c["class_name"], **_standing(c),
            "markable": [{**m, "starts_at": iso_utc(m["starts_at"])} for m in c["markable"]],
        }
        for c in await standings.my_classes(db, user.id, org_id)
    ]


@router.get("/{class_uuid}/sessions/{session_uuid}", summary="The roster of a session, for people who may mark it")
async def api_roster(class_uuid: str, session_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await roster.roster_of(db, user.id, class_uuid, session_uuid)


@router.put("/{class_uuid}/sessions/{session_uuid}", summary="Save a session's attendance, all or nothing")
async def api_mark(
    class_uuid: str, session_uuid: str, body: SessionMarks, user=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db_session),
):
    saved = await marking.mark_session(db, user.id, class_uuid, session_uuid, [m.model_dump() for m in body.marks])
    return {"saved": saved}


@router.get("/{class_uuid}/summary", summary="Every student's attendance in a class, paged")
async def api_class_summary(
    class_uuid: str, page: int = Query(1, ge=1), user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    klass = await access.require_class_staff(db, user.id, class_uuid)
    size = standings.PAGE_SIZE
    rows = await standings.standings_page(db, klass, offset=(page - 1) * size, limit=size)
    sessions = await standings.counted_sessions(db, klass)
    return {
        "total": await standings.count_students(db, klass),
        "page_size": size,
        "sessions": [{"session_uuid": s.session_uuid, "starts_at": iso_utc(s.starts_at), "title": s.title, "id": s.id} for s in sessions],
        "students": [{**_standing(r), "marks": {str(k): v for k, v in r["marks"].items()}} for r in rows],
    }


@router.get("/{class_uuid}/report.csv", summary="The class report as a spreadsheet file")
async def api_class_report(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    klass = await access.require_class_staff(db, user.id, class_uuid)
    return StreamingResponse(
        reports.class_report_csv(db, klass), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="attendance-{klass.class_uuid}.csv"'},
    )


@router.get("/{class_uuid}/students/{student_id}", summary="One student's attendance, session by session")
async def api_student(class_uuid: str, student_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return _standing(await standings.standing_of(db, user.id, class_uuid, student_id))
