"""A class's timetable, the days it does not meet, and the meetings that result.

``TimetableRule`` says "every Tuesday at 09:00 for 90 minutes". Sessions are
generated from the rules (see ``services/classes/sessions.py``) and stored in
UTC, so what a person sees never depends on when the rules were last read.
``CalendarException`` marks days off (holidays) for the institute, an intake or
one class, and lets a class say "we do meet that day".
"""

from datetime import date, datetime, time, timezone
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Time,
    UniqueConstraint,
)
from sqlmodel import Field, SQLModel

SESSION_STATUSES = ("scheduled", "cancelled")
EXCEPTION_SCOPES = ("org", "intake", "class")
EXCEPTION_KINDS = ("holiday", "open")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _fk(target: str, *, ondelete: str = "CASCADE", nullable: bool = False, **kwargs) -> Column:
    return Column(Integer, ForeignKey(target, ondelete=ondelete), nullable=nullable, **kwargs)


def _org_fk() -> Column:
    return Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False, index=True)


class TimetableRule(SQLModel, table=True):
    """A weekly slot, in the class's local time. Monday is 0."""

    __tablename__ = "class_timetable_rule"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_timetable_rule_weekday"),
        CheckConstraint("duration_minutes BETWEEN 1 AND 1440", name="ck_timetable_rule_duration"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=_org_fk())
    class_id: int = Field(sa_column=_fk("teaching_class.id", index=True))
    weekday: int
    starts_at_local: time = Field(sa_column=Column(Time, nullable=False))
    duration_minutes: int
    valid_from: Optional[date] = Field(default=None, sa_column=Column(Date, nullable=True))
    valid_until: Optional[date] = Field(default=None, sa_column=Column(Date, nullable=True))


class CalendarException(SQLModel, table=True):
    """Days off for a scope, or (kind ``open``, class scope only) days a class
    meets although the institute or its intake is off."""

    __tablename__ = "calendar_exception"
    __table_args__ = (
        CheckConstraint(
            "(scope = 'org' AND intake_id IS NULL AND class_id IS NULL) OR "
            "(scope = 'intake' AND intake_id IS NOT NULL AND class_id IS NULL) OR "
            "(scope = 'class' AND class_id IS NOT NULL AND intake_id IS NULL)",
            name="ck_calendar_exception_scope",
        ),
        CheckConstraint("ends_on >= starts_on", name="ck_calendar_exception_dates"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=_org_fk())
    scope: str = Field(sa_column=Column(String(8), nullable=False))
    intake_id: Optional[int] = Field(default=None, sa_column=_fk("intake.id", nullable=True, index=True))
    class_id: Optional[int] = Field(default=None, sa_column=_fk("teaching_class.id", nullable=True, index=True))
    kind: str = Field(default="holiday", sa_column=Column(String(8), nullable=False, server_default="holiday"))
    name: str = Field(max_length=120)
    starts_on: date = Field(sa_column=Column(Date, nullable=False))
    ends_on: date = Field(sa_column=Column(Date, nullable=False))


class ClassSession(SQLModel, table=True):
    """One meeting of a class. Times are UTC.

    ``edited`` is set when staff move or rename a generated session, so a later
    regeneration leaves it alone. ``has_attendance`` is set once attendance is
    taken (phase 04); such a session is never regenerated or deleted.
    """

    __tablename__ = "class_session"
    __table_args__ = (UniqueConstraint("class_id", "starts_at", name="uq_class_session_class_start"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=_org_fk())
    class_id: int = Field(sa_column=_fk("teaching_class.id", index=True))
    session_uuid: str = Field(sa_column=Column(String(64), nullable=False, unique=True, index=True))
    starts_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False, index=True))
    ends_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    title: Optional[str] = Field(default=None, max_length=120)
    status: str = Field(default="scheduled", sa_column=Column(String(12), nullable=False, server_default="scheduled"))
    # holiday | staff: why a cancelled session is cancelled.
    cancel_reason: Optional[str] = Field(default=None, sa_column=Column(String(12), nullable=True))
    # rule | manual
    source: str = Field(default="rule", sa_column=Column(String(8), nullable=False, server_default="rule"))
    rule_id: Optional[int] = Field(default=None, sa_column=_fk("class_timetable_rule.id", ondelete="SET NULL", nullable=True))
    edited: bool = Field(default=False, sa_column=Column(Boolean, nullable=False, server_default="false"))
    has_attendance: bool = Field(default=False, sa_column=Column(Boolean, nullable=False, server_default="false"))
    counts_for_attendance: bool = Field(default=True, sa_column=Column(Boolean, nullable=False, server_default="true"))
    # none | manual | google_meet | zoom
    provider: str = Field(default="none", sa_column=Column(String(12), nullable=False, server_default="none"))
    # The link students and staff join with. The host's link lives in ClassSessionPrivate.
    join_url: Optional[str] = Field(default=None, sa_column=Column(String(500), nullable=True))
    created_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))


class ClassSessionPrivate(SQLModel, table=True):
    """What only staff and the system may see about a session's meeting."""

    __tablename__ = "class_session_private"

    session_id: int = Field(sa_column=_fk("class_session.id", primary_key=True))
    external_id: Optional[str] = Field(default=None, sa_column=Column(String(200), nullable=True))
    host_url: Optional[str] = Field(default=None, sa_column=Column(String(500), nullable=True))
    # ready | pending | failed
    sync_state: str = Field(default="ready", sa_column=Column(String(8), nullable=False, server_default="ready"))
    error: Optional[str] = Field(default=None, sa_column=Column(String(300), nullable=True))
    updated_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
