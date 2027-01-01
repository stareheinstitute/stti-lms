"""What people see of graduation: a student's checklist and the staff eligibility table.

Both read the same verdict (``completion.checklists_for``) that certificate
issuance uses. A student sees only their own checklist; the warnings about
rules that could not be applied are for staff.
"""

from datetime import datetime
from typing import Optional

from fastapi import HTTPException
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import ClassEnrollment, TeachingClass
from src.db.courses.certifications import CertificateUser
from src.db.graduation_overrides import PENDING, GraduationOverride
from src.db.users import User
from src.services.classes import access, completion
from src.services.rules.graduation import Checklist

PAGE_SIZE = 50

# What a student or teacher is told about where the student stands.
CERTIFIED, REVOKED, READY, WAITING_FOR_CLASS_END, IN_PROGRESS = "certified", "revoked", "ready", "waiting_for_class_end", "in_progress"


def _items(checklist: Checklist) -> list[dict]:
    return [{"key": i.key, "label": i.label, "met": i.met, "detail": i.detail, "ignored": i.ignored} for i in checklist.items]


def _stage(checklist: Checklist, klass: TeachingClass, rules: dict, certificate: Optional[CertificateUser], now: datetime) -> str:
    if certificate is not None:
        return REVOKED if certificate.revoked_at else CERTIFIED
    if not checklist.eligible:
        return IN_PROGRESS
    return READY if completion.issue_allowed_now(klass, rules, now) else WAITING_FOR_CLASS_END


def _certificate_view(certificate: Optional[CertificateUser]) -> Optional[dict]:
    if certificate is None:
        return None
    return {
        "certificate_uuid": certificate.user_certification_uuid, "revoked": bool(certificate.revoked_at),
        "revoked_at": certificate.revoked_at, "issued_by_exception": certificate.issued_by_exception,
    }


async def _certificates(db: AsyncSession, course_id: int, user_ids: list[int]) -> dict[int, CertificateUser]:
    certification = await completion.certification_of(db, course_id)
    if certification is None or not user_ids:
        return {}
    rows = await db.execute(
        select(CertificateUser).where(CertificateUser.certification_id == certification.id, col(CertificateUser.user_id).in_(user_ids))
    )
    return {c.user_id: c for c in rows.scalars().all()}


async def student_checklist(db: AsyncSession, actor_id: int, class_uuid: str, student_id: int, now: Optional[datetime] = None) -> dict:
    """One student's checklist. Students may read only their own; staff anyone's in the class."""
    now = now or completion._utc_now()
    klass = await access.load_class(db, class_uuid)
    is_staff = await access.is_class_staff(db, actor_id, klass)
    if actor_id != student_id and not is_staff:
        raise HTTPException(status_code=403, detail="You can only see your own checklist")
    if klass.course_id is None:
        raise HTTPException(status_code=409, detail="This class follows a path; its certificate follows the path's own rules")
    found = await completion.graduating_enrollments(db, klass, [student_id])
    if not found:
        raise HTTPException(status_code=403 if actor_id == student_id else 404, detail="Not a student of this class")
    enrollment = found[0]
    checklist = (await completion.checklists_for(db, klass, [enrollment], now))[student_id]
    rules = completion.rules_of(enrollment)
    certificate = (await _certificates(db, klass.course_id, [student_id])).get(student_id)
    stage = _stage(checklist, klass, rules, certificate, now)
    view = {
        "class_uuid": klass.class_uuid, "student_id": student_id, "eligible": checklist.eligible, "stage": stage,
        "items": _items(checklist), "certificate": _certificate_view(certificate),
        "certifies_after_class_ends": not rules.get("allow_early"),
    }
    if is_staff:
        view["warnings"] = list(checklist.warnings)
    return view


async def class_overview(db: AsyncSession, actor_id: int, class_uuid: str, offset: int = 0, limit: int = PAGE_SIZE, now: Optional[datetime] = None) -> dict:
    """Every student of the class with their standing, one page at a time (class staff)."""
    now = now or completion._utc_now()
    klass = await access.require_class_staff(db, actor_id, class_uuid)
    if klass.course_id is None:
        return {"applies": False, "students": [], "total": 0, "warnings": [], "certificate_set_up": False}
    limit = max(1, min(limit, PAGE_SIZE))
    base = (
        select(ClassEnrollment, User).join(User, User.id == ClassEnrollment.user_id)
        .where(ClassEnrollment.class_id == klass.id, col(ClassEnrollment.status).in_(completion.GRADUATING_STATUSES))
    )
    total = len((await db.execute(select(ClassEnrollment.id).where(
        ClassEnrollment.class_id == klass.id, col(ClassEnrollment.status).in_(completion.GRADUATING_STATUSES)
    ))).scalars().all())
    page = (await db.execute(base.order_by(User.last_name, User.first_name, User.id).offset(offset).limit(limit))).all()
    enrollments = [e for e, _ in page]
    checklists = await completion.checklists_for(db, klass, enrollments, now) if enrollments else {}
    certificates = await _certificates(db, klass.course_id, [e.user_id for e in enrollments])
    pending = set((await db.execute(
        select(GraduationOverride.user_id).where(
            GraduationOverride.course_id == klass.course_id, GraduationOverride.status == PENDING,
            col(GraduationOverride.user_id).in_([e.user_id for e in enrollments] or [0]),
        )
    )).scalars().all())
    warnings: list[str] = []
    rows = []
    for enrollment, user in page:
        checklist, certificate = checklists[enrollment.user_id], certificates.get(enrollment.user_id)
        warnings.extend(w for w in checklist.warnings if w not in warnings)
        rows.append({
            "user_id": user.id, "name": f"{user.first_name} {user.last_name}".strip() or user.username, "username": user.username,
            "eligible": checklist.eligible, "stage": _stage(checklist, klass, completion.rules_of(enrollment), certificate, now),
            "unmet": [{"key": i.key, "label": i.label, "detail": i.detail} for i in checklist.unmet],
            "certificate": _certificate_view(certificate), "exception_pending": user.id in pending,
            "needs_review": bool(certificate and certificate.review_flag and not certificate.revoked_at),
            "review_reason": certificate.review_flag if certificate else None,
        })
    return {
        "applies": True, "students": rows, "total": total, "warnings": warnings,
        "certificate_set_up": await completion.certification_of(db, klass.course_id) is not None,
        "class_has_ended": completion.class_has_ended(klass, now.date()),
    }
