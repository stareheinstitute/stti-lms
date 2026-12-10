"""Classes: one run of one course or one path, with its own people and dates.

Members are held by a user group the class owns (kind ``class``), so access,
join codes and group managers work as they do for any group. ``ClassEnrollment``
adds what a group does not know: status, when they joined, and the rules that
apply to them.
"""

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlmodel import Field, SQLModel

CLASS_GROUP_KIND = "class"
ENROLLMENT_STATUSES = ("active", "completed", "withdrawn", "alumni")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _fk(target: str, *, ondelete: str = "CASCADE", nullable: bool = False, **kwargs) -> Column:
    return Column(Integer, ForeignKey(target, ondelete=ondelete), nullable=nullable, **kwargs)


def _org_fk() -> Column:
    return Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False, index=True)


class Intake(SQLModel, table=True):
    __tablename__ = "intake"

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=_org_fk())
    name: str = Field(max_length=120)
    starts_on: Optional[date] = Field(default=None, sa_column=Column(Date, nullable=True))
    archived: bool = False


class TeachingClass(SQLModel, table=True):
    __tablename__ = "teaching_class"
    __table_args__ = (
        CheckConstraint("(course_id IS NULL) <> (path_id IS NULL)", name="ck_teaching_class_one_target"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=_org_fk())
    class_uuid: str = Field(sa_column=Column(String(64), nullable=False, unique=True, index=True))
    name: str = Field(max_length=120)
    # NO ACTION: a course or path with classes cannot be deleted from under them,
    # while deleting a whole organization still cascades through both.
    course_id: Optional[int] = Field(default=None, sa_column=_fk("course.id", ondelete="NO ACTION", nullable=True, index=True))
    path_id: Optional[int] = Field(default=None, sa_column=_fk("path.id", ondelete="NO ACTION", nullable=True, index=True))
    intake_id: Optional[int] = Field(default=None, sa_column=_fk("intake.id", ondelete="SET NULL", nullable=True))
    usergroup_id: int = Field(sa_column=_fk("usergroup.id", unique=True))
    status: str = Field(default="draft", sa_column=Column(String(16), nullable=False, server_default="draft"))
    starts_on: Optional[date] = Field(default=None, sa_column=Column(Date, nullable=True))
    ends_on: Optional[date] = Field(default=None, sa_column=Column(Date, nullable=True))
    created_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))


class ClassStaff(SQLModel, table=True):
    __tablename__ = "class_staff"

    class_id: int = Field(sa_column=_fk("teaching_class.id", primary_key=True))
    user_id: int = Field(sa_column=_fk("user.id", primary_key=True, index=True))
    org_id: int = Field(sa_column=_org_fk())


class ClassRep(SQLModel, table=True):
    __tablename__ = "class_rep"

    class_id: int = Field(sa_column=_fk("teaching_class.id", primary_key=True))
    user_id: int = Field(sa_column=_fk("user.id", primary_key=True, index=True))
    org_id: int = Field(sa_column=_org_fk())


class ClassEnrollment(SQLModel, table=True):
    __tablename__ = "class_enrollment"
    __table_args__ = (UniqueConstraint("class_id", "user_id", name="uq_class_enrollment_class_user"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=_org_fk())
    class_id: int = Field(sa_column=_fk("teaching_class.id", index=True))
    user_id: int = Field(sa_column=_fk("user.id", index=True))
    status: str = Field(default="active", sa_column=Column(String(16), nullable=False, server_default="active"))
    # staff | self | code | import | approval
    source: str = Field(default="staff", sa_column=Column(String(16), nullable=False, server_default="staff"))
    joined_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
    # The graduation, assessment and late-work rules as they stood at joining.
    rules_snapshot: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
