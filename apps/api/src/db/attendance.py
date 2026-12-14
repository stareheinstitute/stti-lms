"""Who was in each class session.

``AttendanceRecord`` is the current answer for a student and a session.
``AttendanceChange`` is the append-only history: every write, by whom and from
where, so two people saving at once leave both writes on record even though
only the later one stands.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlmodel import Field, SQLModel

ATTENDANCE_STATUSES = ("present", "late", "absent", "excused")
ATTENDANCE_SOURCES = ("staff", "representative", "automatic", "imported")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _fk(target: str, *, ondelete: str = "CASCADE", nullable: bool = False, **kwargs) -> Column:
    return Column(Integer, ForeignKey(target, ondelete=ondelete), nullable=nullable, **kwargs)


def _user_fk(*, nullable: bool = False) -> Column:
    return Column(Integer, ForeignKey("user.id", ondelete="CASCADE" if not nullable else "SET NULL"), nullable=nullable, index=True)


def _org_fk() -> Column:
    return Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False, index=True)


class AttendanceRecord(SQLModel, table=True):
    __tablename__ = "attendance_record"
    __table_args__ = (UniqueConstraint("session_id", "user_id", name="uq_attendance_session_user"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=_org_fk())
    session_id: int = Field(sa_column=_fk("class_session.id", index=True))
    user_id: int = Field(sa_column=_user_fk())
    # present | late | absent | excused
    status: str = Field(sa_column=Column(String(8), nullable=False))
    marked_by: Optional[int] = Field(default=None, sa_column=_user_fk(nullable=True))
    # staff | representative | automatic | imported
    source: str = Field(sa_column=Column(String(14), nullable=False))
    marked_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))


class AttendanceChange(SQLModel, table=True):
    __tablename__ = "attendance_change"

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=_org_fk())
    session_id: int = Field(sa_column=_fk("class_session.id", index=True))
    user_id: int = Field(sa_column=_user_fk())
    status: str = Field(sa_column=Column(String(8), nullable=False))
    marked_by: Optional[int] = Field(default=None, sa_column=_user_fk(nullable=True))
    source: str = Field(sa_column=Column(String(14), nullable=False))
    marked_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
