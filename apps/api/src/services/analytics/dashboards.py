"""What staff and administrators see to know where to look first.

Everything is computed from live tables with batched queries and cached for five
minutes (``dashboard_cache``). The numbers come from the same functions as every
other screen: attendance from ``standings``, scores and lessons from the
graduation evidence, so a dashboard never disagrees with the page behind it.

Who sees what: a class dashboard is for that class's staff and administrators;
the institute dashboard shows an administrator every class and a teacher only the
classes they run. Students get neither (403).

At risk means a student whose attendance or overall score is *below the class
rule they joined under*. A student with no attendance counted or no graded
project has no number to judge, so is not flagged by it, and a class without the
rule flags nobody for it.
"""

from datetime import datetime
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import or_
from sqlmodel import col, func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import ClassEnrollment, ClassStaff, TeachingClass
from src.db.courses.assignments import Assignment, AssignmentUserSubmission, AssignmentUserSubmissionStatus as Status
from src.db.courses.certifications import CertificateUser, Certifications
from src.db.courses.courses import Course
from src.db.graduation_overrides import PENDING, GraduationOverride
from src.db.users import User
from src.security.org_auth import is_org_admin, require_org_membership
from src.services.analytics.dashboard_cache import cached
from src.services.attendance.standings import session_trend
from src.services.classes import access, completion

MAX_AT_RISK_SHOWN = 20
_WAITING = (Status.SUBMITTED, Status.LATE)


async def _enrollment_counts(db: AsyncSession, klass: TeachingClass) -> dict[str, int]:
    rows = await db.execute(
        select(ClassEnrollment.status, func.count(ClassEnrollment.id)).where(ClassEnrollment.class_id == klass.id).group_by(ClassEnrollment.status)
    )
    return {status: count for status, count in rows.all()}


async def _grading_backlog(db: AsyncSession, klass: TeachingClass, user_ids: list[int]) -> int:
    """Hand-ins of the class's students still waiting for a grade (formative work is never graded)."""
    if klass.course_id is None or not user_ids:
        return 0
    return (await db.execute(
        select(func.count(AssignmentUserSubmission.id))
        .join(Assignment, Assignment.id == AssignmentUserSubmission.assignment_id)
        .where(
            Assignment.course_id == klass.course_id, or_(col(Assignment.ungraded).is_(None), Assignment.ungraded.is_(False)),
            col(AssignmentUserSubmission.submission_status).in_(_WAITING), col(AssignmentUserSubmission.user_id).in_(user_ids),
        )
    )).scalar_one()


def _risk_reasons(rules: dict, evidence) -> list[str]:
    reasons = []
    minimum_attendance = rules.get("min_attendance_percent")
    if (evidence.live_classes and minimum_attendance is not None and evidence.attendance is not None
            and evidence.attendance.rate is not None and not evidence.attendance.meets(minimum_attendance)):
        reasons.append(f"Attendance {evidence.attendance.percent:.0f}% is below {minimum_attendance}%")
    minimum_score = rules.get("min_overall_percent")
    if minimum_score is not None and evidence.overall_percent is not None and evidence.overall_percent < minimum_score:
        reasons.append(f"Overall score {evidence.overall_percent:.0f}% is below {minimum_score}%")
    return reasons


async def _progress_figures(db: AsyncSession, klass: TeachingClass, now: Optional[datetime]) -> dict:
    enrollments = await completion.graduating_enrollments(db, klass)
    user_ids = [e.user_id for e in enrollments]
    figures = {"grading_backlog": await _grading_backlog(db, klass, user_ids), "completion_percent": None, "at_risk": [], "at_risk_total": 0}
    if klass.course_id is None or not enrollments:
        return figures
    evidence = await completion.evidence_for(db, klass, enrollments, now)
    total_lessons = max((e.lessons.total for e in evidence.values()), default=0)
    if total_lessons:
        figures["completion_percent"] = round(100.0 * sum(e.lessons.done for e in evidence.values()) / (total_lessons * len(evidence)), 1)
    flagged = [(e.user_id, _risk_reasons(completion.rules_of(e), evidence[e.user_id])) for e in enrollments]
    flagged = [(uid, reasons) for uid, reasons in flagged if reasons]
    names = {u.id: (f"{u.first_name} {u.last_name}".strip() or u.username) for u in (await db.execute(
        select(User).where(col(User.id).in_([uid for uid, _ in flagged[:MAX_AT_RISK_SHOWN]] or [0]))
    )).scalars().all()}
    figures["at_risk"] = [{"user_id": uid, "name": names.get(uid, ""), "reasons": reasons} for uid, reasons in flagged[:MAX_AT_RISK_SHOWN]]
    figures["at_risk_total"] = len(flagged)
    return figures


async def _class_figures(db: AsyncSession, klass: TeachingClass, now: Optional[datetime]) -> dict:
    counts = await _enrollment_counts(db, klass)
    return {
        "class_uuid": klass.class_uuid, "name": klass.name, "status": klass.status,
        "enrollment": {"active": counts.get("active", 0), "completed": counts.get("completed", 0), "by_status": counts},
        "attendance_trend": await session_trend(db, klass, now),
        **await _progress_figures(db, klass, now),
    }


async def _role_of(db: AsyncSession, user_id: int, org_id: int) -> str:
    return "admin" if await is_org_admin(user_id, org_id, db) else "staff"


async def class_dashboard(db: AsyncSession, actor_id: int, class_uuid: str, now: Optional[datetime] = None) -> dict:
    """One class: enrollment, attendance trend, lesson completion, grading backlog and students at risk (class staff)."""
    klass = await access.require_class_staff(db, actor_id, class_uuid)
    role = await _role_of(db, actor_id, klass.org_id)
    return await class_figures_cached(db, klass, role, now)


async def _visible_classes(db: AsyncSession, actor_id: int, org_id: int, role: str) -> list[TeachingClass]:
    query = select(TeachingClass).where(TeachingClass.org_id == org_id, TeachingClass.status != "archived")
    if role != "admin":
        query = query.join(ClassStaff, ClassStaff.class_id == TeachingClass.id).where(ClassStaff.user_id == actor_id)
    return list((await db.execute(query.order_by(TeachingClass.name, TeachingClass.id))).scalars().all())


async def _institute_totals(db: AsyncSession, org_id: int) -> dict:
    students = (await db.execute(
        select(func.count(func.distinct(ClassEnrollment.user_id))).join(TeachingClass, TeachingClass.id == ClassEnrollment.class_id)
        .where(TeachingClass.org_id == org_id, ClassEnrollment.status == "active")
    )).scalar_one()
    certificates = (await db.execute(
        select(func.count(CertificateUser.id)).join(Certifications, Certifications.id == CertificateUser.certification_id)
        .join(Course, Course.id == Certifications.course_id).where(Course.org_id == org_id, CertificateUser.revoked_at.is_(None))
    )).scalar_one()
    waiting = (await db.execute(
        select(func.count(GraduationOverride.id)).where(GraduationOverride.org_id == org_id, GraduationOverride.status == PENDING)
    )).scalar_one()
    return {"active_students": students, "certificates_issued": certificates, "exceptions_waiting": waiting}


async def _org_figures(db: AsyncSession, actor_id: int, org_id: int, role: str, now: Optional[datetime]) -> dict:
    classes = await _visible_classes(db, actor_id, org_id, role)
    cards = []
    for klass in classes:
        figures = await class_figures_cached(db, klass, role, now)
        cards.append({
            "class_uuid": klass.class_uuid, "name": klass.name, "status": klass.status,
            "active_students": figures["enrollment"]["active"], "grading_backlog": figures["grading_backlog"],
            "at_risk_total": figures["at_risk_total"], "completion_percent": figures["completion_percent"],
        })
    result = {"empty": not cards, "classes": cards, "grading_backlog": sum(c["grading_backlog"] for c in cards), "at_risk_total": sum(c["at_risk_total"] for c in cards)}
    if role == "admin":
        result["totals"] = await _institute_totals(db, org_id)
    return result


async def class_figures_cached(db: AsyncSession, klass: TeachingClass, role: str, now: Optional[datetime]) -> dict:
    return await cached(klass.org_id, f"class:{klass.class_uuid}", role, lambda: _class_figures(db, klass, now))


async def org_dashboard(db: AsyncSession, actor_id: int, org_id: int, now: Optional[datetime] = None) -> dict:
    """The institute at a glance: every class for an administrator, only their own for a teacher. 403 for anyone else."""
    await require_org_membership(actor_id, org_id, db)
    role = await _role_of(db, actor_id, org_id)
    if role == "staff" and not await _visible_classes(db, actor_id, org_id, role):
        raise HTTPException(status_code=403, detail="Dashboards are for teachers and administrators")
    scope = "org" if role == "admin" else f"org:staff:{actor_id}"
    return await cached(org_id, scope, role, lambda: _org_figures(db, actor_id, org_id, role, now))
