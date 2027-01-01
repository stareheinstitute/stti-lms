"""Graduation of class students: gathering their evidence, judging it, issuing certificates.

``services/rules/graduation.evaluate`` decides; this module feeds it and acts on
the verdict. It is the only code that issues a certificate because of class
rules, and it is safe to call again and again:

* Evidence is read for many students at once, in a fixed number of queries.
* A certificate is issued at most once per student and course (a database
  constraint backs that up), never over a revoked one, and never deleted.
* ``allow_early`` only decides *when*: without it a student who has met every
  rule is certified once the class has ended (its end date has passed or staff
  marked it completed); with it, the moment the rules are met. Staff can always
  certify an eligible student early with ``issue_now``.

Only classes of a course issue here. A class of a path leaves certification to
the path's own completion rules.
"""

import logging
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import ClassEnrollment, TeachingClass
from src.db.courses.certifications import CertificateUser, Certifications
from src.db.trail_steps import TrailStep
from src.services.attendance.standings import summaries_for
from src.services.courses.requirements import ActivityRequirement, course_requirements
from src.services.courses.required_work import course_results_for
from src.services.rules.graduation import Checklist, Evidence, Tally, evaluate
from src.services.rules.settings import Graduation
from src.services.rules.store import effective_for_class

logger = logging.getLogger(__name__)

#: Enrollment statuses that can graduate. Withdrawn or paused students cannot.
GRADUATING_STATUSES = ("active", "completed")
#: A class whose end passed longer ago than this is no longer swept by the
#: scheduler; staff certify the stragglers with ``issue_now``.
SWEEP_WINDOW_DAYS = 60


def rules_of(enrollment: ClassEnrollment) -> dict:
    """The graduation rules the student joined under; newer rule keys take their defaults."""
    joined_under = (enrollment.rules_snapshot or {}).get("graduation") or {}
    return {**Graduation().model_dump(), **joined_under}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


async def graduating_enrollments(
    db: AsyncSession, klass: TeachingClass, user_ids: Optional[list[int]] = None
) -> list[ClassEnrollment]:
    query = select(ClassEnrollment).where(
        ClassEnrollment.class_id == klass.id, col(ClassEnrollment.status).in_(GRADUATING_STATUSES)
    )
    if user_ids is not None:
        query = query.where(col(ClassEnrollment.user_id).in_(user_ids))
    return list((await db.execute(query.order_by(ClassEnrollment.id))).scalars().all())


async def enrollment_for_course(db: AsyncSession, user_id: int, course_id: int) -> Optional[ClassEnrollment]:
    """The student's newest graduating enrollment in a non-archived class of the course, if any."""
    return (await db.execute(
        select(ClassEnrollment)
        .join(TeachingClass, TeachingClass.id == ClassEnrollment.class_id)
        .where(
            ClassEnrollment.user_id == user_id, TeachingClass.course_id == course_id,
            col(ClassEnrollment.status).in_(GRADUATING_STATUSES), TeachingClass.status != "archived",
        )
        .order_by(col(ClassEnrollment.joined_at).desc()).limit(1)
    )).scalars().first()


async def _assignments_passed(db: AsyncSession, items: list[ActivityRequirement], user_ids: list[int]) -> set[tuple[int, int]]:
    """(user id, assignment id) pairs that satisfy the course's pass rule.

    The rule is the one self-paced certificates use: a graded assignment needs a
    passing grade, a formative (ungraded) one needs handing in, and one with no
    gradable points is vacuously passed.
    """
    from sqlalchemy import func

    from src.db.courses.assignments import (
        Assignment, AssignmentTask, AssignmentUserSubmission, AssignmentUserSubmissionStatus,
    )
    from src.services.courses.activities.assignments import _HANDED_IN_STATUSES, compute_assignment_grade

    ids = [i.assignment_id for i in items if i.assignment_id is not None]
    if not ids or not user_ids:
        return set()
    assignments = {a.id: a for a in (await db.execute(select(Assignment).where(col(Assignment.id).in_(ids)))).scalars().all()}
    maximum = {aid: int(total or 0) for aid, total in (await db.execute(
        select(AssignmentTask.assignment_id, func.coalesce(func.sum(AssignmentTask.max_grade_value), 0))
        .where(col(AssignmentTask.assignment_id).in_(ids)).group_by(AssignmentTask.assignment_id)
    )).all()}
    submissions = (await db.execute(
        select(AssignmentUserSubmission).where(
            col(AssignmentUserSubmission.assignment_id).in_(ids), col(AssignmentUserSubmission.user_id).in_(user_ids)
        )
    )).scalars().all()
    passed: set[tuple[int, int]] = set()
    for aid in ids:
        if maximum.get(aid, 0) <= 0 and not getattr(assignments[aid], "ungraded", False):
            passed.update((uid, aid) for uid in user_ids)
    for sub in submissions:
        assignment = assignments[sub.assignment_id]
        if getattr(assignment, "ungraded", False):
            if sub.submission_status in _HANDED_IN_STATUSES:
                passed.add((sub.user_id, sub.assignment_id))
        elif maximum.get(sub.assignment_id, 0) > 0 and sub.submission_status == AssignmentUserSubmissionStatus.GRADED:
            verdict = compute_assignment_grade(
                int(sub.grade or 0), maximum[sub.assignment_id], assignment.grading_type,
                pass_threshold_percentage=assignment.pass_threshold_percentage,
            )
            if verdict["passed"]:
                passed.add((sub.user_id, sub.assignment_id))
    return passed


async def _finished_activities(db: AsyncSession, course_id: int, user_ids: list[int]) -> dict[int, set[int]]:
    done: dict[int, set[int]] = {uid: set() for uid in user_ids}
    if not user_ids:
        return done
    rows = await db.execute(
        select(TrailStep.user_id, TrailStep.activity_id).where(
            TrailStep.course_id == course_id, col(TrailStep.user_id).in_(user_ids), TrailStep.complete == True  # noqa: E712
        )
    )
    for user_id, activity_id in rows.all():
        done[user_id].add(activity_id)
    return done


def _tally(items: list[ActivityRequirement], finished: set[int], passed: set[tuple[int, int]], user_id: int) -> Tally:
    def is_done(item: ActivityRequirement) -> bool:
        if item.assignment_id is not None:
            return (user_id, item.assignment_id) in passed
        return item.activity_id in finished

    return Tally(done=sum(1 for i in items if is_done(i)), total=len(items))


async def evidence_for(
    db: AsyncSession, klass: TeachingClass, enrollments: list[ClassEnrollment], now: Optional[datetime] = None
) -> dict[int, Evidence]:
    """user id -> what each student has done. The query count does not grow with the class."""
    now = now or _utc_now()
    user_ids = [e.user_id for e in enrollments]
    items = await course_requirements(db, klass.course_id)
    finished = await _finished_activities(db, klass.course_id, user_ids)
    passed = await _assignments_passed(db, items, user_ids)
    results = await course_results_for(db, klass.course_id, user_ids)
    live_classes = bool((await effective_for_class(db, klass))["delivery"]["live_classes"])
    attendance = await summaries_for(db, klass, enrollments, now) if live_classes else {}
    groups = {
        "checkpoints": [i for i in items if i.is_checkpoint],
        "quizzes": [i for i in items if i.kind == "quiz"],
        "assignments": [i for i in items if i.kind == "project" and not i.is_final],
        "finals": [i for i in items if i.is_final],
    }
    evidence = {}
    for user_id in user_ids:
        mine = finished[user_id]
        evidence[user_id] = Evidence(
            lessons=Tally(done=sum(1 for i in items if i.activity_id in mine), total=len(items)),
            overall_percent=results[user_id], attendance=attendance.get(user_id), live_classes=live_classes,
            **{name: _tally(group, mine, passed, user_id) for name, group in groups.items()},
        )
    return evidence


async def checklists_for(
    db: AsyncSession, klass: TeachingClass, enrollments: list[ClassEnrollment], now: Optional[datetime] = None
) -> dict[int, Checklist]:
    """user id -> graduation checklist, each judged under the rules the student joined with."""
    if klass.course_id is None:
        raise HTTPException(status_code=409, detail="Graduation rules apply to classes of a course")
    evidence = await evidence_for(db, klass, enrollments, now)
    return {e.user_id: evaluate(rules_of(e), evidence[e.user_id]) for e in enrollments}


def class_has_ended(klass: TeachingClass, today: Optional[date] = None) -> bool:
    today = today or _utc_now().date()
    return klass.status == "completed" or (klass.ends_on is not None and klass.ends_on < today)


def issue_allowed_now(klass: TeachingClass, rules: dict, now: Optional[datetime] = None) -> bool:
    """Whether a student who meets the rules may be certified yet."""
    if klass.status in ("draft", "archived"):
        return False
    return bool(rules.get("allow_early")) or class_has_ended(klass, (now or _utc_now()).date())


def snapshot_of(rules: dict, checklist: Checklist, now: datetime, *, exception_uuid: Optional[str] = None) -> dict:
    """What is stored on the certificate: the rules and the verdict they produced."""
    return {
        "rules": rules,
        "items": [{"key": i.key, "label": i.label, "met": i.met, "detail": i.detail, "ignored": i.ignored} for i in checklist.items],
        "warnings": list(checklist.warnings),
        "evaluated_at": now.isoformat(),
        "exception_uuid": exception_uuid,
    }


async def certification_of(db: AsyncSession, course_id: int) -> Optional[Certifications]:
    """The course's certification, or None when it has none or has been switched off."""
    certification = (await db.execute(select(Certifications).where(Certifications.course_id == course_id))).scalars().first()
    if certification is not None and (certification.config or {}).get("disabled"):
        return None
    return certification


async def create_class_certificate(
    db: AsyncSession, request, enrollment: ClassEnrollment, snapshot: dict, *, by_exception: bool = False
) -> Optional[str]:
    """Create the certificate; its public code, or None when the student already holds one (revoked or not)."""
    from src.services.courses.certifications import create_certificate_user

    klass = await db.get(TeachingClass, enrollment.class_id)
    certification = await certification_of(db, klass.course_id)
    if certification is None or certification.id is None:
        return None
    try:
        created = await create_certificate_user(
            request, enrollment.user_id, certification.id, db,
            class_enrollment_id=enrollment.id, rules_snapshot=snapshot, issued_by_exception=by_exception,
        )
    except HTTPException as refusal:
        if refusal.status_code == 400 and "already has a certificate" in str(refusal.detail):
            return None
        raise
    return created.user_certification_uuid


async def issue_certificate(
    db: AsyncSession, request, enrollment: ClassEnrollment, snapshot: dict, *, by_exception: bool = False
) -> bool:
    return await create_class_certificate(db, request, enrollment, snapshot, by_exception=by_exception) is not None


async def issue_if_graduated(
    db: AsyncSession, request, klass: TeachingClass, enrollment: ClassEnrollment, now: Optional[datetime] = None
) -> bool:
    """Certify one student if their rules are met and the class may certify now.

    Returns True only when this call created the certificate.
    """
    now = now or _utc_now()
    if klass.course_id is None or enrollment.status not in GRADUATING_STATUSES:
        return False
    if await certification_of(db, klass.course_id) is None:
        return False
    checklist = (await checklists_for(db, klass, [enrollment], now))[enrollment.user_id]
    rules = rules_of(enrollment)
    if not checklist.eligible or not issue_allowed_now(klass, rules, now):
        return False
    return await issue_certificate(db, request, enrollment, snapshot_of(rules, checklist, now))


async def issue_now(db: AsyncSession, request, klass: TeachingClass, user_id: int, now: Optional[datetime] = None) -> bool:
    """Staff certify a student who has met every rule before the class ends.

    This is not an exception: the rules must be met. A student who has not met
    them needs a graduation exception.
    """
    now = now or _utc_now()
    enrollments = await graduating_enrollments(db, klass, [user_id])
    if not enrollments:
        raise HTTPException(status_code=404, detail="This person is not a student of the class")
    enrollment = enrollments[0]
    checklist = (await checklists_for(db, klass, [enrollment], now))[user_id]
    if not checklist.eligible:
        raise HTTPException(status_code=409, detail="This student has not met every graduation rule")
    if await certification_of(db, klass.course_id) is None:
        raise HTTPException(status_code=409, detail="This course has no certificate set up")
    return await issue_certificate(db, request, enrollment, snapshot_of(rules_of(enrollment), checklist, now))


async def _holders(db: AsyncSession, course_id: int, user_ids: list[int]) -> set[int]:
    certification = await certification_of(db, course_id)
    if certification is None or not user_ids:
        return set()
    rows = await db.execute(
        select(CertificateUser.user_id).where(
            CertificateUser.certification_id == certification.id, col(CertificateUser.user_id).in_(user_ids)
        )
    )
    return set(rows.scalars().all())


async def graduate_class(db: AsyncSession, request, klass: TeachingClass, user_ids: Optional[list[int]] = None, now: Optional[datetime] = None) -> int:
    """Certify every student of the class (or just ``user_ids``) who is eligible and has none yet.

    One student failing never stops the others. Returns how many were certified.
    """
    now = now or _utc_now()
    if klass.course_id is None or await certification_of(db, klass.course_id) is None:
        return 0
    enrollments = await graduating_enrollments(db, klass, user_ids)
    held = await _holders(db, klass.course_id, [e.user_id for e in enrollments])
    waiting = [e for e in enrollments if e.user_id not in held]
    if not waiting:
        return 0
    checklists = await checklists_for(db, klass, waiting, now)
    issued = 0
    for enrollment in waiting:
        rules, checklist = rules_of(enrollment), checklists[enrollment.user_id]
        if not checklist.eligible or not issue_allowed_now(klass, rules, now):
            continue
        try:
            issued += await issue_certificate(db, request, enrollment, snapshot_of(rules, checklist, now))
        except Exception:
            await db.rollback()
            logger.exception("Could not certify user %s in class %s", enrollment.user_id, klass.id)
    return issued


async def run_graduation_check(db: AsyncSession, payload: dict) -> None:
    """Job handler: re-check a class (after attendance changed or the class ended)."""
    klass = await db.get(TeachingClass, payload["class_id"])
    if klass is not None:
        await graduate_class(db, None, klass, payload.get("user_ids"))


async def sweep(db: AsyncSession, now: datetime) -> int:
    """Scheduled safety net: certify eligible students of classes that have ended.

    Catches anything an event missed, and classes that ended by date without
    anyone pressing a button. Looks back ``SWEEP_WINDOW_DAYS``.
    """
    from datetime import timedelta

    today = now.date()
    oldest = today - timedelta(days=SWEEP_WINDOW_DAYS)
    classes = (await db.execute(
        select(TeachingClass).where(
            col(TeachingClass.course_id).is_not(None), col(TeachingClass.status).in_(("running", "completed")),
            ((TeachingClass.status == "completed") | (col(TeachingClass.ends_on) < today)),
            (col(TeachingClass.ends_on) >= oldest)
            | (col(TeachingClass.ends_on).is_(None) & (col(TeachingClass.created_at) >= now - timedelta(days=365))),
        )
    )).scalars().all()
    issued = 0
    for klass in classes:
        issued += await graduate_class(db, None, klass, now=now)
    return issued


async def queue_class_check(db: AsyncSession, klass: TeachingClass, user_ids: Optional[list[int]] = None) -> None:
    """Ask the job queue to re-check a class soon. Never raises into the caller."""
    from src.services.jobs.queue import enqueue

    try:
        await enqueue(db, "graduation_check", {"class_id": klass.id, "user_ids": user_ids})
    except Exception:
        logger.exception("Could not queue a graduation check for class %s", klass.id)
