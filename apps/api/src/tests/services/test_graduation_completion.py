"""Graduation of class students: evidence, issuance, revocation and exceptions
(src/services/classes/completion.py, graduation_overrides.py, graduation_views.py)."""

from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlalchemy import event
from sqlmodel import select

from src.db.classes import ClassEnrollment
from src.db.courses.certifications import CertificateUser, Certifications
from src.db.graduation_overrides import GraduationOverride
from src.db.trail_steps import TrailStep
from src.db.user_organizations import UserOrganization
from src.db.users import User
from src.services.classes import classes, completion, graduation_overrides, graduation_views
from src.services.classes.enrollment import enroll
from src.services.courses.certifications import (
    check_course_completion_and_create_certificate,
    flag_certificate_for_review,
    get_certificate_by_user_certification_uuid,
    restore_user_certificate,
    revoke_user_certificate,
)
from src.services.rules.store import save_group

pytestmark = pytest.mark.asyncio

CERTIFICATES = "src.services.courses.certifications"


@pytest.fixture(autouse=True)
def no_outbound_events():
    """Certificates announce themselves to analytics, webhooks and notifications; none of that is under test here."""
    with patch(f"{CERTIFICATES}.track", new_callable=AsyncMock), \
         patch(f"{CERTIFICATES}.dispatch_webhooks", new_callable=AsyncMock), \
         patch(f"{CERTIFICATES}.record_audit_event", new_callable=AsyncMock), \
         patch("src.services.notifications.events.notify_certificate", new_callable=AsyncMock):
        yield


# ── boilerplate: people, certification, lesson progress ──────────────────


async def add_student(db, org, user_role, user_id):
    db.add(User(
        id=user_id, username=f"student{user_id}", first_name=f"Student{user_id}", last_name="Test",
        email=f"student{user_id}@test.com", password="x", user_uuid=f"user_s{user_id}",
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()
    db.add(UserOrganization(
        user_id=user_id, org_id=org.id, role_id=user_role.id,
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    await db.commit()


async def add_certification(db, course):
    certification = Certifications(
        course_id=course.id, config={}, certification_uuid="certification_grad",
        creation_date="2027-01-01", update_date="2027-01-01",
    )
    db.add(certification)
    await db.commit()
    await db.refresh(certification)
    return certification


async def finish_lesson(db, org, course, activity, user_id):
    db.add(TrailStep(
        complete=True, teacher_verified=False, grade="", data={}, trailrun_id=1, trail_id=1,
        activity_id=activity.id, course_id=course.id, org_id=org.id, user_id=user_id,
        creation_date="2027-01-01", update_date="2027-01-01",
    ))
    await db.commit()


async def open_class(db, admin_user, org, course, rules=None):
    """A running class whose graduation rules are set before anyone joins (rules are copied at joining)."""
    klass = await classes.create_class(db, admin_user.id, org.id, "Evening", course_uuid=course.course_uuid)
    if rules:
        await save_group(db, admin_user.id, "class", klass.class_uuid, "graduation", rules)
    await classes.set_status(db, admin_user.id, klass.class_uuid, "open")
    await classes.set_status(db, admin_user.id, klass.class_uuid, "running")
    return klass


async def certificates_of(db, user_id):
    return (await db.execute(select(CertificateUser).where(CertificateUser.user_id == user_id))).scalars().all()


EARLY = {"allow_early": True}

# ── the class rules decide, and only when the class may certify ──────────


async def test_student_meeting_every_rule_is_certified_with_the_rules_recorded(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course, EARLY)
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)

    issued = await completion.issue_if_graduated(db, mock_request, klass, enrollment)

    (certificate,) = await certificates_of(db, 41)
    assert issued is True
    assert certificate.class_enrollment_id == enrollment.id
    assert certificate.issued_by_exception is False
    assert certificate.rules_snapshot["rules"]["allow_early"] is True
    recorded = {item["key"]: item["met"] for item in certificate.rules_snapshot["items"]}
    assert recorded["lessons"] is True
    assert all(recorded.values())


async def test_without_allow_early_a_running_class_waits_until_it_ends(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)

    while_running = await completion.issue_if_graduated(db, mock_request, klass, enrollment)
    await classes.set_status(db, admin_user.id, klass.class_uuid, "completed")
    await db.refresh(klass)
    after_end = await completion.graduate_class(db, mock_request, klass)

    assert while_running is False
    assert after_end == 1
    assert len(await certificates_of(db, 41)) == 1


async def test_a_class_past_its_end_date_certifies_on_the_sweep(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course)
    klass.ends_on = date(2027, 1, 1) - timedelta(days=2)
    db.add(klass)
    await db.commit()
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)

    certified = await completion.sweep(db, datetime(2027, 1, 1, 12, tzinfo=timezone.utc))

    assert certified == 1


async def test_staff_can_certify_an_eligible_student_before_the_class_ends(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)

    issued = await completion.issue_now(db, mock_request, klass, 41)

    assert issued is True
    assert len(await certificates_of(db, 41)) == 1


async def test_issue_now_refuses_a_student_who_has_not_met_the_rules(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")

    with pytest.raises(HTTPException) as refused:
        await completion.issue_now(db, mock_request, klass, 41)

    assert refused.value.status_code == 409
    assert await certificates_of(db, 41) == []


async def test_a_withdrawn_student_is_never_certified(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course, EARLY)
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)
    enrollment.status = "withdrawn"
    db.add(enrollment)
    await db.commit()

    issued = await completion.issue_if_graduated(db, mock_request, klass, enrollment)

    assert issued is False
    assert await certificates_of(db, 41) == []


async def test_a_course_without_a_certificate_issues_nothing(db, org, admin_user, user_role, course, activity, mock_request):
    klass = await open_class(db, admin_user, org, course, EARLY)
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)

    issued = await completion.issue_if_graduated(db, mock_request, klass, enrollment)

    assert issued is False


# ── one certificate, whatever fires ──────────────────────────────────────


async def test_issue_is_idempotent(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course, EARLY)
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)

    first = await completion.issue_if_graduated(db, mock_request, klass, enrollment)
    second = await completion.issue_if_graduated(db, mock_request, klass, enrollment)
    third = await completion.graduate_class(db, mock_request, klass)

    assert (first, second, third) == (True, False, 0)
    assert len(await certificates_of(db, 41)) == 1


async def test_no_duplicate_across_class_and_self_paced(db, org, admin_user, user_role, course, activity, mock_request):
    certification = await add_certification(db, course)
    await add_student(db, org, user_role, 41)
    await finish_lesson(db, org, course, activity, 41)
    db.add(CertificateUser(
        user_id=41, certification_id=certification.id, user_certification_uuid="SELF-PACED-1",
        created_at="2026-12-01", updated_at="2026-12-01",
    ))
    await db.commit()
    klass = await open_class(db, admin_user, org, course, EARLY)
    enrollment = await enroll(db, klass, 41, "staff")

    issued = await completion.issue_if_graduated(db, mock_request, klass, enrollment)

    certificates = await certificates_of(db, 41)
    assert issued is False
    assert [c.user_certification_uuid for c in certificates] == ["SELF-PACED-1"]


async def test_class_rules_override_self_paced(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course, {"allow_early": True, "min_overall_percent": 70})
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)

    awarded = await check_course_completion_and_create_certificate(mock_request, 41, course.id, db)

    assert awarded is False
    assert await certificates_of(db, 41) == []


async def test_looser_class_rules_certify_without_every_lesson(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course, {"allow_early": True, "require_all_lessons": False})
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")

    awarded = await check_course_completion_and_create_certificate(mock_request, 41, course.id, db)

    assert awarded is True


async def test_later_content_does_not_revoke(db, org, admin_user, user_role, course, activity, chapter, mock_request):
    from src.db.courses.activities import Activity, ActivitySubTypeEnum, ActivityTypeEnum
    from src.db.courses.chapter_activities import ChapterActivity

    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course, EARLY)
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)
    await completion.issue_if_graduated(db, mock_request, klass, enrollment)
    new_lesson = Activity(
        id=2, name="Added later", activity_type=ActivityTypeEnum.TYPE_DYNAMIC, activity_sub_type=ActivitySubTypeEnum.SUBTYPE_DYNAMIC_PAGE,
        content={"type": "doc", "content": []}, published=True, org_id=org.id, course_id=course.id, activity_uuid="activity_later",
        creation_date="2027-01-02", update_date="2027-01-02",
    )
    db.add(new_lesson)
    await db.commit()
    db.add(ChapterActivity(order=2, chapter_id=chapter.id, activity_id=2, course_id=course.id, org_id=org.id, creation_date="2027-01-02", update_date="2027-01-02"))
    await db.commit()

    still_eligible = await completion.issue_if_graduated(db, mock_request, klass, enrollment)
    await completion.graduate_class(db, mock_request, klass)

    (certificate,) = await certificates_of(db, 41)
    assert still_eligible is False
    assert certificate.revoked_at is None


# ── revocation keeps the record ──────────────────────────────────────────


async def test_revoked_certificate_stays_visible_and_is_not_reissued(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course, EARLY)
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)
    await completion.issue_if_graduated(db, mock_request, klass, enrollment)
    (issued,) = await certificates_of(db, 41)

    await revoke_user_certificate(41, course.id, db, reason="Plagiarised final project", revoked_by=admin_user.id)
    again = await completion.issue_if_graduated(db, mock_request, klass, enrollment)

    verification = await get_certificate_by_user_certification_uuid(mock_request, issued.user_certification_uuid, admin_user, db)
    (kept,) = await certificates_of(db, 41)
    assert again is False
    assert verification["certificate_user"].revoked_at is not None
    assert verification["certificate_user"].revoke_reason == "Plagiarised final project"
    assert kept.revoked_by == admin_user.id


async def test_restoring_needs_a_reason_and_brings_the_certificate_back(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course, EARLY)
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)
    await completion.issue_if_graduated(db, mock_request, klass, enrollment)
    (issued,) = await certificates_of(db, 41)
    await revoke_user_certificate(41, course.id, db, reason="Issued by mistake", revoked_by=admin_user.id)

    with pytest.raises(HTTPException) as refused:
        await restore_user_certificate(issued.user_certification_uuid, db, admin_user.id, "ok")
    restored = await restore_user_certificate(issued.user_certification_uuid, db, admin_user.id, "The appeal was upheld")

    assert refused.value.status_code == 422
    assert restored.revoked_at is None


async def test_downgrade_warns_not_revokes(db, org, admin_user, user_role, course, activity, mock_request):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course, EARLY)
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)
    await completion.issue_if_graduated(db, mock_request, klass, enrollment)

    flagged = await flag_certificate_for_review(41, course.id, db, reason="regraded_below_threshold")

    (certificate,) = await certificates_of(db, 41)
    overview = await graduation_views.class_overview(db, admin_user.id, klass.class_uuid)
    assert flagged is True
    assert certificate.revoked_at is None
    assert certificate.review_flag == "regraded_below_threshold"
    assert overview["students"][0]["needs_review"] is True
    assert overview["students"][0]["stage"] == "certified"


# ── who sees what, and how much it costs ─────────────────────────────────


async def test_checklist_is_private(db, org, admin_user, user_role, course, activity):
    klass = await open_class(db, admin_user, org, course)
    for user_id in (41, 42):
        await add_student(db, org, user_role, user_id)
        await enroll(db, klass, user_id, "staff")

    with pytest.raises(HTTPException) as refused:
        await graduation_views.student_checklist(db, 42, klass.class_uuid, 41)
    own = await graduation_views.student_checklist(db, 41, klass.class_uuid, 41)
    by_staff = await graduation_views.student_checklist(db, admin_user.id, klass.class_uuid, 41)

    assert refused.value.status_code == 403
    assert "warnings" not in own
    assert "warnings" in by_staff
    assert own["stage"] == "in_progress"


async def test_students_cannot_open_the_staff_overview(db, org, admin_user, user_role, course):
    klass = await open_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")

    with pytest.raises(HTTPException) as refused:
        await graduation_views.class_overview(db, 41, klass.class_uuid)

    assert refused.value.status_code == 403


async def test_class_evaluation_is_batched(db, engine, org, admin_user, user_role, course, activity):
    klass = await open_class(db, admin_user, org, course)
    for user_id in range(41, 53):
        await add_student(db, org, user_role, user_id)
        await enroll(db, klass, user_id, "staff")
    statements = []
    event.listen(engine.sync_engine, "before_cursor_execute", lambda *args: statements.append(args[2]))

    enrollments = await completion.graduating_enrollments(db, klass)
    few = await completion.checklists_for(db, klass, enrollments[:2])
    statements_for_two = len(statements)
    statements.clear()
    many = await completion.checklists_for(db, klass, enrollments)

    assert (len(few), len(many)) == (2, 12)
    assert len(statements) <= statements_for_two


# ── graduation exceptions ────────────────────────────────────────────────

GOOD_REASON = "Finished the practical on site; the online record was lost in the outage."


async def exception_setup(db, org, admin_user, user_role, course, activity):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    return klass, enrollment


async def test_override_needs_reason(db, org, admin_user, user_role, course, activity):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)

    with pytest.raises(HTTPException) as refused:
        await graduation_overrides.request_exception(db, admin_user.id, klass.class_uuid, 41, "   too short   ")

    assert refused.value.status_code == 422
    assert (await db.execute(select(GraduationOverride))).scalars().all() == []


async def test_a_student_who_meets_every_rule_needs_no_exception(db, org, admin_user, user_role, course, activity):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)
    await finish_lesson(db, org, course, activity, 41)

    with pytest.raises(HTTPException) as refused:
        await graduation_overrides.request_exception(db, admin_user.id, klass.class_uuid, 41, GOOD_REASON)

    assert refused.value.status_code == 409
    assert "Issue now" in refused.value.detail


async def test_nobody_can_ask_for_an_exception_for_themselves(db, org, admin_user, user_role, course, activity):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)

    with pytest.raises(HTTPException) as refused:
        await graduation_overrides.request_exception(db, 41, klass.class_uuid, 41, GOOD_REASON)

    assert refused.value.status_code == 403


async def test_only_one_request_can_wait_for_a_student(db, org, admin_user, user_role, course, activity):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)
    await graduation_overrides.request_exception(db, admin_user.id, klass.class_uuid, 41, GOOD_REASON)

    with pytest.raises(HTTPException) as refused:
        await graduation_overrides.request_exception(db, admin_user.id, klass.class_uuid, 41, GOOD_REASON + " Again.")

    assert refused.value.status_code == 409
    assert "already waiting" in refused.value.detail


async def test_approval_needs_the_students_username_and_then_issues_a_flagged_certificate(db, org, admin_user, user_role, course, activity, mock_request):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)
    teacher = await add_class_teacher(db, org, user_role, klass, 60)
    record = await graduation_overrides.request_exception(db, teacher, klass.class_uuid, 41, GOOD_REASON)

    with pytest.raises(HTTPException) as unconfirmed:
        await graduation_overrides.decide(db, mock_request, admin_user.id, record.override_uuid, approve=True, confirm_username="someone else")
    approved = await graduation_overrides.decide(db, mock_request, admin_user.id, record.override_uuid, approve=True, confirm_username="Student41")

    (certificate,) = await certificates_of(db, 41)
    assert unconfirmed.value.status_code == 422
    assert approved.status == "approved"
    assert approved.self_approved is False
    assert approved.certificate_uuid == certificate.user_certification_uuid
    assert certificate.issued_by_exception is True
    assert certificate.rules_snapshot["exception_uuid"] == record.override_uuid
    assert [u["key"] for u in approved.unmet_when_decided] == ["lessons"]


async def test_a_teacher_cannot_decide_their_own_request(db, org, admin_user, user_role, course, activity, mock_request):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)
    teacher = await add_class_teacher(db, org, user_role, klass, 60)
    record = await graduation_overrides.request_exception(db, teacher, klass.class_uuid, 41, GOOD_REASON)

    with pytest.raises(HTTPException) as refused:
        await graduation_overrides.decide(db, mock_request, teacher, record.override_uuid, approve=True, confirm_username="student41")

    assert refused.value.status_code == 403
    assert await certificates_of(db, 41) == []


async def test_an_administrator_approving_their_own_request_needs_a_note_and_is_flagged(db, org, admin_user, user_role, course, activity, mock_request):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)
    record = await graduation_overrides.request_exception(db, admin_user.id, klass.class_uuid, 41, GOOD_REASON)

    with pytest.raises(HTTPException) as no_note:
        await graduation_overrides.decide(db, mock_request, admin_user.id, record.override_uuid, approve=True, confirm_username="student41")
    approved = await graduation_overrides.decide(
        db, mock_request, admin_user.id, record.override_uuid, approve=True, confirm_username="student41",
        note="I am the only administrator and the college needs the certificate this week.",
    )

    assert no_note.value.status_code == 422
    assert approved.self_approved is True
    assert len(await certificates_of(db, 41)) == 1


async def test_a_request_expires_after_fourteen_days(db, org, admin_user, user_role, course, activity, mock_request):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)
    teacher = await add_class_teacher(db, org, user_role, klass, 60)
    record = await graduation_overrides.request_exception(db, teacher, klass.class_uuid, 41, GOOD_REASON)
    fifteen_days_later = datetime.now(timezone.utc) + timedelta(days=15)

    with pytest.raises(HTTPException) as refused:
        await graduation_overrides.decide(
            db, mock_request, admin_user.id, record.override_uuid, approve=True, confirm_username="student41", now=fifteen_days_later
        )

    await db.refresh(record)
    assert "expired" in refused.value.detail
    assert record.status == "expired"
    assert await certificates_of(db, 41) == []


async def test_rejecting_needs_a_note_and_keeps_the_request(db, org, admin_user, user_role, course, activity, mock_request):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)
    record = await graduation_overrides.request_exception(db, admin_user.id, klass.class_uuid, 41, GOOD_REASON)

    with pytest.raises(HTTPException) as no_note:
        await graduation_overrides.decide(db, mock_request, admin_user.id, record.override_uuid, approve=False)
    rejected = await graduation_overrides.decide(db, mock_request, admin_user.id, record.override_uuid, approve=False, note="The practical was not observed.")

    assert no_note.value.status_code == 422
    assert rejected.status == "rejected"
    assert len((await db.execute(select(GraduationOverride))).scalars().all()) == 1


async def test_a_student_who_already_holds_a_revoked_certificate_must_be_restored_not_excepted(db, org, admin_user, user_role, course, activity, mock_request):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)
    certification = await completion.certification_of(db, course.id)
    db.add(CertificateUser(
        user_id=41, certification_id=certification.id, user_certification_uuid="OLD-1", created_at="2026-12-01", updated_at="2026-12-01",
        revoked_at="2026-12-10T00:00:00+00:00",
    ))
    await db.commit()

    with pytest.raises(HTTPException) as refused:
        await graduation_overrides.request_exception(db, admin_user.id, klass.class_uuid, 41, GOOD_REASON)

    assert refused.value.status_code == 409
    assert "restore" in refused.value.detail


async def test_only_administrators_decide(db, org, admin_user, user_role, course, activity, mock_request):
    klass, _ = await exception_setup(db, org, admin_user, user_role, course, activity)
    teacher = await add_class_teacher(db, org, user_role, klass, 60)
    other_teacher = await add_class_teacher(db, org, user_role, klass, 61)
    record = await graduation_overrides.request_exception(db, teacher, klass.class_uuid, 41, GOOD_REASON)

    with pytest.raises(HTTPException) as refused:
        await graduation_overrides.decide(db, mock_request, other_teacher, record.override_uuid, approve=True, confirm_username="student41")

    assert refused.value.status_code == 403


async def add_class_teacher(db, org, user_role, klass, user_id):
    from src.db.classes import ClassStaff

    await add_student(db, org, user_role, user_id)
    db.add(ClassStaff(class_id=klass.id, user_id=user_id, org_id=org.id))
    await db.commit()
    return user_id


# ── events that re-check a class ─────────────────────────────────────────


async def run_queued_graduation_checks(db):
    from src.db.scheduled_jobs import Job
    from src.services.jobs.queue import HANDLERS

    jobs = (await db.execute(select(Job).where(Job.kind == "graduation_check"))).scalars().all()
    for job in jobs:
        await HANDLERS["graduation_check"](db, job.payload)
    return len(jobs)


async def test_finishing_the_class_queues_a_check_that_certifies_waiting_students(db, org, admin_user, user_role, course, activity):
    await add_certification(db, course)
    klass = await open_class(db, admin_user, org, course)
    await add_student(db, org, user_role, 41)
    await enroll(db, klass, 41, "staff")
    await finish_lesson(db, org, course, activity, 41)
    assert await certificates_of(db, 41) == []

    await classes.set_status(db, admin_user.id, klass.class_uuid, "completed")
    checks_run = await run_queued_graduation_checks(db)

    assert checks_run == 1
    assert len(await certificates_of(db, 41)) == 1


async def test_marking_attendance_queues_a_check_that_certifies_the_student(db, org, admin_user, user_role, course, activity):
    from src.db.class_sessions import ClassSession
    from src.services.attendance import marking

    await add_certification(db, course)
    klass = await classes.create_class(db, admin_user.id, org.id, "Evening", course_uuid=course.course_uuid)
    await save_group(db, admin_user.id, "class", klass.class_uuid, "delivery", {"live_classes": True})
    await save_group(db, admin_user.id, "class", klass.class_uuid, "graduation", {"allow_early": True, "min_attendance_percent": 50})
    await classes.set_status(db, admin_user.id, klass.class_uuid, "open")
    await classes.set_status(db, admin_user.id, klass.class_uuid, "running")
    await add_student(db, org, user_role, 41)
    enrollment = await enroll(db, klass, 41, "staff")
    enrollment.joined_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    db.add(enrollment)
    await finish_lesson(db, org, course, activity, 41)
    started = datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc)
    db.add(ClassSession(
        org_id=org.id, class_id=klass.id, session_uuid="session_grad_1", starts_at=started, ends_at=started + timedelta(hours=1),
        status="scheduled", counts_for_attendance=True,
    ))
    await db.commit()
    before = await completion.issue_if_graduated(db, None, klass, enrollment)

    await marking.mark_session(db, admin_user.id, klass.class_uuid, "session_grad_1", [{"user_id": 41, "status": "present"}])
    await run_queued_graduation_checks(db)

    assert before is False
    assert len(await certificates_of(db, 41)) == 1
