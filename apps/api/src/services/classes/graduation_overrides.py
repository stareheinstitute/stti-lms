"""Graduation exceptions: a certificate for a student who has not met every rule.

This is the only way to certify someone the rules do not certify, so it is
deliberately hard to do by accident and leaves a permanent record:

1. A teacher of the class *requests* it, with a written reason (30+ characters).
   It is refused when the student already meets every rule (use "issue now"),
   already holds a certificate (revoked or not: restore it instead), is not an
   active student of the class, or is the person asking.
2. An administrator *approves* it. The administrator must type the student's
   username to confirm, and the rules are checked again at that moment. They
   may not be the student. A lone administrator may approve their own request
   only with a written note; that is flagged ``self_approved`` for review.
3. Requests that nobody decides expire after 14 days, so an old verdict about a
   student is never approved against today's facts by mistake.

Every request stays in ``graduation_override`` whatever happens to it.
"""

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.graduation_overrides import APPROVED, CANCELLED, EXPIRED, PENDING, REJECTED, GraduationOverride
from src.db.classes import ClassEnrollment, TeachingClass
from src.db.courses.certifications import CertificateUser
from src.db.users import User
from src.security.org_auth import is_org_admin
from src.services.classes import access, completion

logger = logging.getLogger(__name__)

MIN_REASON_CHARACTERS = 30
MIN_DECISION_NOTE_CHARACTERS = 10
MAX_REASON_CHARACTERS = 1000
REQUEST_LIFETIME = timedelta(days=14)


def _refuse(detail: str, status: int = 409):
    raise HTTPException(status_code=status, detail=detail)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _unmet(checklist) -> list[dict]:
    return [{"key": i.key, "label": i.label, "detail": i.detail} for i in checklist.unmet]


async def _student_enrollment(db: AsyncSession, klass: TeachingClass, student_id: int) -> ClassEnrollment:
    found = await completion.graduating_enrollments(db, klass, [student_id])
    if not found:
        _refuse("This person is not an active student of the class", 422)
    return found[0]


async def _existing_certificate(db: AsyncSession, course_id: int, user_id: int) -> Optional[CertificateUser]:
    certification = await completion.certification_of(db, course_id)
    if certification is None:
        _refuse("This course has no certificate set up")
    return (await db.execute(
        select(CertificateUser).where(CertificateUser.certification_id == certification.id, CertificateUser.user_id == user_id)
    )).scalars().first()


def _audit(action: str, record: GraduationOverride, actor_id: int, **details) -> None:
    from src.services.audit.org_log import record_event

    record_event(
        None, action=action, org_id=record.org_id, actor=actor_id, target_type="graduation_exception",
        target_id=record.override_uuid, details={"student_id": record.user_id, "course_id": record.course_id, **details},
        reason=record.reason if action.endswith(".requested") else record.decision_note,
    )


async def request_exception(
    db: AsyncSession, actor_id: int, class_uuid: str, student_id: int, reason: str, now: Optional[datetime] = None
) -> GraduationOverride:
    """Ask for a student to be certified without meeting every rule (class staff)."""
    now = now or _utc_now()
    klass = await access.require_class_staff(db, actor_id, class_uuid)
    if klass.course_id is None:
        _refuse("Graduation exceptions apply to classes of a course", 422)
    reason = (reason or "").strip()
    if len(reason) < MIN_REASON_CHARACTERS:
        _refuse(f"Explain why in at least {MIN_REASON_CHARACTERS} characters", 422)
    if len(reason) > MAX_REASON_CHARACTERS:
        _refuse(f"The reason can be at most {MAX_REASON_CHARACTERS} characters", 422)
    if actor_id == student_id:
        _refuse("You cannot ask for an exception for yourself", 403)
    enrollment = await _student_enrollment(db, klass, student_id)
    held = await _existing_certificate(db, klass.course_id, student_id)
    if held is not None:
        _refuse("This student already holds a certificate" + (" (revoked: restore it instead)" if held.revoked_at else ""))
    checklist = (await completion.checklists_for(db, klass, [enrollment], now))[student_id]
    if checklist.eligible:
        _refuse("This student already meets every rule. Use Issue now instead of an exception.")
    record = GraduationOverride(
        override_uuid=f"gexc_{secrets.token_urlsafe(12)}", org_id=klass.org_id, user_id=student_id, course_id=klass.course_id,
        class_enrollment_id=enrollment.id, reason=reason, unmet_when_requested=_unmet(checklist),
        requested_by=actor_id, requested_at=now,
    )
    db.add(record)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        _refuse("An exception for this student is already waiting for a decision")
    await db.refresh(record)
    logger.info("Graduation exception %s requested for user %s by user %s", record.override_uuid, student_id, actor_id)
    _audit("graduation.exception.requested", record, actor_id)
    return record


async def _load(db: AsyncSession, override_uuid: str) -> GraduationOverride:
    record = (await db.execute(select(GraduationOverride).where(GraduationOverride.override_uuid == override_uuid))).scalars().first()
    if record is None:
        raise HTTPException(status_code=404, detail="Exception not found")
    return record


def _expire_if_old(record: GraduationOverride, now: datetime) -> bool:
    if record.status == PENDING and now - _aware(record.requested_at) > REQUEST_LIFETIME:
        record.status, record.decided_at = EXPIRED, now
        return True
    return False


async def decide(
    db: AsyncSession, request, actor_id: int, override_uuid: str, *, approve: bool,
    confirm_username: Optional[str] = None, note: Optional[str] = None, now: Optional[datetime] = None,
) -> GraduationOverride:
    """An administrator approves (issuing the certificate) or rejects a request."""
    now = now or _utc_now()
    record = await _load(db, override_uuid)
    if not await is_org_admin(actor_id, record.org_id, db):
        _refuse("Only administrators can decide a graduation exception", 403)
    if _expire_if_old(record, now):
        db.add(record)
        await db.commit()
        _refuse("This request expired. Ask again so it is judged on today's facts.")
    if record.status != PENDING:
        _refuse(f"This request was already {record.status}")
    if actor_id == record.user_id:
        _refuse("You cannot decide an exception for yourself", 403)
    note = (note or "").strip()
    if not approve:
        if len(note) < MIN_DECISION_NOTE_CHARACTERS:
            _refuse(f"Say why you are rejecting it (at least {MIN_DECISION_NOTE_CHARACTERS} characters)", 422)
        record.status, record.decided_by, record.decided_at, record.decision_note = REJECTED, actor_id, now, note[:500]
        db.add(record)
        await db.commit()
        _audit("graduation.exception.rejected", record, actor_id)
        return record
    return await _approve(db, request, actor_id, record, confirm_username, note, now)


async def _approve(
    db: AsyncSession, request, actor_id: int, record: GraduationOverride, confirm_username: Optional[str], note: str, now: datetime
) -> GraduationOverride:
    student = await db.get(User, record.user_id)
    if student is None or (confirm_username or "").strip().lower() != (student.username or "").lower():
        _refuse("Type the student's username exactly to confirm", 422)
    self_approved = actor_id == record.requested_by
    if self_approved and len(note) < MIN_REASON_CHARACTERS:
        _refuse(f"You asked for this yourself. Add a note of at least {MIN_REASON_CHARACTERS} characters saying why nobody else can decide.", 422)
    enrollment = await db.get(ClassEnrollment, record.class_enrollment_id) if record.class_enrollment_id else None
    if enrollment is None or enrollment.status not in completion.GRADUATING_STATUSES:
        _refuse("The student is no longer an active student of the class")
    klass = await db.get(TeachingClass, enrollment.class_id)
    if await _existing_certificate(db, record.course_id, record.user_id) is not None:
        _refuse("This student already holds a certificate")
    checklist = (await completion.checklists_for(db, klass, [enrollment], now))[record.user_id]
    record.status, record.decided_by, record.decided_at = APPROVED, actor_id, now
    record.decision_note, record.self_approved, record.unmet_when_decided = note[:500] or None, self_approved, _unmet(checklist)
    db.add(record)
    snapshot = completion.snapshot_of(completion.rules_of(enrollment), checklist, now, exception_uuid=record.override_uuid)
    # The certificate insert commits the decision with it: both happen or neither does.
    code = await completion.create_class_certificate(db, request, enrollment, snapshot, by_exception=True)
    if code is None:
        await db.rollback()
        _refuse("This student already holds a certificate")
    record.certificate_uuid = code
    db.add(record)
    await db.commit()
    await db.refresh(record)
    logger.warning(
        "Graduation exception %s approved by user %s for user %s (self_approved=%s)",
        record.override_uuid, actor_id, record.user_id, self_approved,
    )
    _audit("graduation.exception.approved", record, actor_id, self_approved=self_approved, certificate_uuid=record.certificate_uuid)
    return record


async def cancel(db: AsyncSession, actor_id: int, override_uuid: str) -> GraduationOverride:
    """The requester, or an administrator, withdraws a request nobody has decided."""
    record = await _load(db, override_uuid)
    if actor_id != record.requested_by and not await is_org_admin(actor_id, record.org_id, db):
        _refuse("Only the person who asked, or an administrator, can cancel this", 403)
    if record.status != PENDING:
        _refuse(f"This request was already {record.status}")
    record.status, record.decided_by, record.decided_at = CANCELLED, actor_id, _utc_now()
    db.add(record)
    await db.commit()
    _audit("graduation.exception.cancelled", record, actor_id)
    return record


def _row(record: GraduationOverride, names: dict[int, str]) -> dict:
    return {
        "override_uuid": record.override_uuid, "status": record.status, "student_id": record.user_id,
        "student": names.get(record.user_id, ""), "reason": record.reason, "unmet": record.unmet_when_requested,
        "requested_by": names.get(record.requested_by, "") if record.requested_by else "",
        "requested_at": record.requested_at, "decided_by": names.get(record.decided_by, "") if record.decided_by else "",
        "decided_at": record.decided_at, "decision_note": record.decision_note, "self_approved": record.self_approved,
        "certificate_uuid": record.certificate_uuid,
    }


async def _names(db: AsyncSession, records: list[GraduationOverride]) -> dict[int, str]:
    ids = {i for r in records for i in (r.user_id, r.requested_by, r.decided_by) if i}
    if not ids:
        return {}
    users = (await db.execute(select(User).where(col(User.id).in_(ids)))).scalars().all()
    return {u.id: f"{u.first_name} {u.last_name}".strip() or u.username for u in users}


async def list_for_class(db: AsyncSession, actor_id: int, class_uuid: str) -> list[dict]:
    """Every request about this class's students, newest first (class staff)."""
    klass = await access.require_class_staff(db, actor_id, class_uuid)
    records = list((await db.execute(
        select(GraduationOverride)
        .join(ClassEnrollment, ClassEnrollment.id == GraduationOverride.class_enrollment_id)
        .where(ClassEnrollment.class_id == klass.id).order_by(col(GraduationOverride.requested_at).desc())
    )).scalars().all())
    names = await _names(db, records)
    return [_row(r, names) for r in records]


async def list_waiting_for_org(db: AsyncSession, actor_id: int, org_id: int) -> list[dict]:
    """Requests waiting for a decision anywhere in the institute (administrators)."""
    await access.require_admin_of(db, actor_id, org_id)
    records = list((await db.execute(
        select(GraduationOverride).where(GraduationOverride.org_id == org_id, GraduationOverride.status == PENDING)
        .order_by(GraduationOverride.requested_at)
    )).scalars().all())
    names = await _names(db, records)
    return [_row(r, names) for r in records]
