from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.db.classes import Intake
from src.security.auth import get_authenticated_user
from src.security.org_auth import require_org_membership
from src.services.classes import classes, members, reps
from src.services.classes.access import load_class, require_class_staff
from src.services.classes.enrollment import enroll, set_enrollment_status

router = APIRouter()

ClassStatus = Literal["draft", "open", "running", "completed", "archived"]
EnrollmentStatus = Literal["active", "completed", "withdrawn", "alumni"]


class IntakeCreate(BaseModel):
    org_id: int
    name: str
    starts_on: Optional[date] = None


class IntakeChange(BaseModel):
    name: Optional[str] = None
    starts_on: Optional[date] = None
    archived: Optional[bool] = None


class ClassCreate(BaseModel):
    org_id: int
    name: str
    course_uuid: Optional[str] = None
    path_uuid: Optional[str] = None
    intake_id: Optional[int] = None
    starts_on: Optional[date] = None
    ends_on: Optional[date] = None


class ClassChange(BaseModel):
    name: Optional[str] = None
    intake_id: Optional[int] = None
    starts_on: Optional[date] = None
    ends_on: Optional[date] = None


class StatusChange(BaseModel):
    status: ClassStatus


class EnrollmentChange(BaseModel):
    status: EnrollmentStatus


class Email(BaseModel):
    email: str = Field(max_length=320)


class Emails(BaseModel):
    emails: list[str] = Field(max_length=members.MAX_ADDRESSES)


class CsvImport(BaseModel):
    csv: str = Field(max_length=1_000_000)


@router.get("/intakes", summary="List intakes", response_model=list[Intake])
async def api_list_intakes(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await classes.list_intakes(db, user.id, org_id)


@router.post("/intakes", summary="Create an intake", response_model=Intake)
async def api_create_intake(body: IntakeCreate, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await classes.create_intake(db, user.id, body.org_id, body.name, body.starts_on)


@router.patch("/intakes/{intake_id}", summary="Change an intake", response_model=Intake)
async def api_update_intake(
    intake_id: int, body: IntakeChange, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    return await classes.update_intake(db, user.id, intake_id, body.model_dump(exclude_unset=True))


@router.get("/", summary="Classes I teach, am in or can join")
async def api_list(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await classes.list_classes(db, user.id, org_id)


@router.post("/", summary="Create a class")
async def api_create(body: ClassCreate, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    fields = body.model_dump(exclude={"org_id", "name"})
    klass = await classes.create_class(db, user.id, body.org_id, body.name, **fields)
    return await classes.class_detail(db, user.id, klass.class_uuid)


@router.get("/{class_uuid}", summary="A class; staff also see its students")
async def api_detail(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await classes.class_detail(db, user.id, class_uuid)


@router.patch("/{class_uuid}", summary="Change a class's name, intake or dates")
async def api_update(
    class_uuid: str, body: ClassChange, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    await classes.update_class(db, user.id, class_uuid, body.model_dump(exclude_unset=True))
    return await classes.class_detail(db, user.id, class_uuid)


@router.put("/{class_uuid}/status", summary="Move a class to another status")
async def api_status(
    class_uuid: str, body: StatusChange, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    await classes.set_status(db, user.id, class_uuid, body.status)
    return await classes.class_detail(db, user.id, class_uuid)


@router.delete("/{class_uuid}", summary="Delete a class nobody joined")
async def api_delete(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    await classes.delete_class(db, user.id, class_uuid)
    return {"detail": "Class deleted"}


@router.post("/{class_uuid}/join", summary="Join a class myself")
async def api_join(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    klass = await load_class(db, class_uuid)
    await require_org_membership(user.id, klass.org_id, db)
    record = await enroll(db, klass, user.id, "self")
    return {"status": record.status}


@router.post("/{class_uuid}/students", summary="Add students by email address")
async def api_add_students(
    class_uuid: str, body: Emails, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    return await members.add_students(db, user.id, class_uuid, body.emails)


@router.post("/{class_uuid}/students/import", summary="Add students from a CSV file")
async def api_import_students(
    class_uuid: str, body: CsvImport, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    return await members.import_students(db, user.id, class_uuid, body.csv)


@router.put("/{class_uuid}/students/{student_id}", summary="Withdraw, complete or reactivate a student")
async def api_set_student_status(
    class_uuid: str,
    student_id: int,
    body: EnrollmentChange,
    user=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db_session),
):
    klass = await require_class_staff(db, user.id, class_uuid)
    record = await set_enrollment_status(db, klass, student_id, body.status)
    return {"status": record.status}


@router.post("/{class_uuid}/staff", summary="Make a member staff of this class")
async def api_add_staff(
    class_uuid: str, body: Email, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    await classes.add_staff_by_email(db, user.id, class_uuid, body.email)
    return {"detail": "Added"}


@router.delete("/{class_uuid}/staff/{staff_id}", summary="Remove a member from the staff")
async def api_remove_staff(
    class_uuid: str, staff_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    await classes.remove_staff(db, user.id, class_uuid, staff_id)
    return {"detail": "Removed"}


@router.put("/{class_uuid}/reps/{student_id}", summary="Make a student a class representative")
async def api_add_rep(
    class_uuid: str, student_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    await reps.add_rep(db, user.id, class_uuid, student_id)
    return {"detail": "Added"}


@router.delete("/{class_uuid}/reps/{student_id}", summary="Remove a class representative")
async def api_remove_rep(
    class_uuid: str, student_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)
):
    await reps.remove_rep(db, user.id, class_uuid, student_id)
    return {"detail": "Removed"}
