"""Graduation: checklists, exceptions and certificate revocation for classes of a course."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.db.courses.certifications import CertificateUser, Certifications
from src.db.courses.courses import Course
from src.security.auth import get_authenticated_user
from src.services.audit.org_log import record_event
from src.services.classes import access, completion, graduation_overrides, graduation_views
from src.services.courses.certifications import restore_user_certificate, revoke_user_certificate

router = APIRouter()


class ExceptionRequest(BaseModel):
    user_id: int
    reason: str = Field(max_length=graduation_overrides.MAX_REASON_CHARACTERS)


class Decision(BaseModel):
    confirm_username: Optional[str] = Field(default=None, max_length=150)
    note: Optional[str] = Field(default=None, max_length=500)


class Reason(BaseModel):
    reason: str = Field(max_length=500)


@router.get("/classes/{class_uuid}/me", summary="My graduation checklist")
async def api_my_checklist(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await graduation_views.student_checklist(db, user.id, class_uuid, user.id)


@router.get("/classes/{class_uuid}/students/{student_id}", summary="One student's checklist (that student, or class staff)")
async def api_student_checklist(class_uuid: str, student_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await graduation_views.student_checklist(db, user.id, class_uuid, student_id)


@router.get("/classes/{class_uuid}/overview", summary="Eligibility of every student (class staff)")
async def api_overview(
    class_uuid: str, offset: int = Query(0, ge=0), limit: int = Query(graduation_views.PAGE_SIZE, ge=1, le=graduation_views.PAGE_SIZE),
    user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    return await graduation_views.class_overview(db, user.id, class_uuid, offset, limit)


@router.post("/classes/{class_uuid}/students/{student_id}/issue", summary="Certify a student who has met every rule before the class ends (class staff)")
async def api_issue_now(request: Request, class_uuid: str, student_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    klass = await access.require_class_staff(db, user.id, class_uuid)
    return {"issued": await completion.issue_now(db, request, klass, student_id)}


@router.post("/classes/{class_uuid}/exceptions", summary="Ask for a graduation exception (class staff)")
async def api_request_exception(class_uuid: str, body: ExceptionRequest, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    record = await graduation_overrides.request_exception(db, user.id, class_uuid, body.user_id, body.reason)
    return {"override_uuid": record.override_uuid, "status": record.status}


@router.get("/classes/{class_uuid}/exceptions", summary="Exceptions asked for in this class (class staff)")
async def api_class_exceptions(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await graduation_overrides.list_for_class(db, user.id, class_uuid)


@router.get("/orgs/{org_id}/exceptions", summary="Exceptions waiting for a decision (administrators)")
async def api_waiting_exceptions(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await graduation_overrides.list_waiting_for_org(db, user.id, org_id)


@router.post("/exceptions/{override_uuid}/approve", summary="Approve an exception and issue the certificate (administrators)")
async def api_approve(request: Request, override_uuid: str, body: Decision, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    record = await graduation_overrides.decide(
        db, request, user.id, override_uuid, approve=True, confirm_username=body.confirm_username, note=body.note
    )
    return {"status": record.status, "certificate_uuid": record.certificate_uuid, "self_approved": record.self_approved}


@router.post("/exceptions/{override_uuid}/reject", summary="Reject an exception (administrators)")
async def api_reject(request: Request, override_uuid: str, body: Decision, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    record = await graduation_overrides.decide(db, request, user.id, override_uuid, approve=False, note=body.note)
    return {"status": record.status}


@router.post("/exceptions/{override_uuid}/cancel", summary="Withdraw an exception nobody has decided")
async def api_cancel(override_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return {"status": (await graduation_overrides.cancel(db, user.id, override_uuid)).status}


async def _certificate_org(db: AsyncSession, certificate_uuid: str) -> tuple[CertificateUser, int, int]:
    row = (await db.execute(
        select(CertificateUser, Course.org_id, Course.id)
        .join(Certifications, Certifications.id == CertificateUser.certification_id)
        .join(Course, Course.id == Certifications.course_id)
        .where(CertificateUser.user_certification_uuid == certificate_uuid)
    )).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Certificate not found")
    return row[0], row[1], row[2]


async def _admin_certificate(db: AsyncSession, user_id: int, certificate_uuid: str) -> tuple[CertificateUser, int, int]:
    certificate, org_id, course_id = await _certificate_org(db, certificate_uuid)
    await access.require_admin_of(db, user_id, org_id, "Only administrators can change a certificate")
    return certificate, org_id, course_id


def _audit_certificate(action: str, actor_id: int, org_id: int, certificate_uuid: str, reason: Optional[str] = None) -> None:
    record_event(None, action=action, org_id=org_id, actor=actor_id, target_type="certificate", target_id=certificate_uuid, reason=reason)


@router.post("/certificates/{certificate_uuid}/revoke", summary="Revoke a certificate, keeping the record (administrators)")
async def api_revoke(certificate_uuid: str, body: Reason, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    if len(body.reason.strip()) < 10:
        raise HTTPException(status_code=422, detail="Say why the certificate is being revoked (at least 10 characters)")
    certificate, org_id, course_id = await _admin_certificate(db, user.id, certificate_uuid)
    done = await revoke_user_certificate(certificate.user_id, course_id, db, reason=body.reason.strip(), revoked_by=user.id)
    if not done:
        raise HTTPException(status_code=409, detail="This certificate is already revoked")
    _audit_certificate("certificate.revoked", user.id, org_id, certificate_uuid, reason=body.reason.strip())
    return {"revoked": True}


@router.post("/certificates/{certificate_uuid}/restore", summary="Restore a revoked certificate (administrators)")
async def api_restore(certificate_uuid: str, body: Reason, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    _, org_id, _ = await _admin_certificate(db, user.id, certificate_uuid)
    await restore_user_certificate(certificate_uuid, db, user.id, body.reason)
    _audit_certificate("certificate.restored", user.id, org_id, certificate_uuid, reason=body.reason.strip())
    return {"revoked": False}


@router.post("/certificates/{certificate_uuid}/keep", summary="Clear the review flag: the certificate stays as it is (administrators)")
async def api_keep(certificate_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    certificate, org_id, _ = await _admin_certificate(db, user.id, certificate_uuid)
    certificate.review_flag = None
    db.add(certificate)
    await db.commit()
    _audit_certificate("certificate.review_cleared", user.id, org_id, certificate_uuid)
    return {"review_flag": None}
