"""A written request to give one student a certificate without meeting every rule.

The request is the audit record: who asked, why, what was unmet at the time,
who decided and when. Rows are never deleted. Only one request per student and
course may be open at a time (a partial unique index, so two staff members
asking together cannot both succeed).
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, BigInteger, Boolean, Column, DateTime, ForeignKey, Index, Integer, String, text
from sqlmodel import Field, SQLModel

PENDING, APPROVED, REJECTED, CANCELLED, EXPIRED = "pending", "approved", "rejected", "cancelled", "expired"
OVERRIDE_STATUSES = (PENDING, APPROVED, REJECTED, CANCELLED, EXPIRED)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class GraduationOverride(SQLModel, table=True):
    __tablename__ = "graduation_override"
    __table_args__ = (
        Index(
            "uq_graduation_override_one_open", "user_id", "course_id", unique=True,
            postgresql_where=text("status = 'pending'"), sqlite_where=text("status = 'pending'"),
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    override_uuid: str = Field(sa_column=Column(String(64), nullable=False, unique=True, index=True))
    org_id: int = Field(sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False, index=True))
    user_id: int = Field(sa_column=Column(Integer, ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True))
    course_id: int = Field(sa_column=Column(BigInteger, ForeignKey("course.id", ondelete="CASCADE"), nullable=False, index=True))
    class_enrollment_id: Optional[int] = Field(default=None, sa_column=Column(Integer, ForeignKey("class_enrollment.id", ondelete="SET NULL"), nullable=True))
    status: str = Field(default=PENDING, sa_column=Column(String(16), nullable=False, server_default=PENDING))
    reason: str = Field(sa_column=Column(String(1000), nullable=False))
    # The checklist as it stood when the request was made and when it was decided.
    unmet_when_requested: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    unmet_when_decided: Optional[list] = Field(default=None, sa_column=Column(JSON, nullable=True))
    requested_by: Optional[int] = Field(default=None, sa_column=Column(Integer, ForeignKey("user.id", ondelete="SET NULL"), nullable=True))
    requested_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
    decided_by: Optional[int] = Field(default=None, sa_column=Column(Integer, ForeignKey("user.id", ondelete="SET NULL"), nullable=True))
    decided_at: Optional[datetime] = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    decision_note: Optional[str] = Field(default=None, sa_column=Column(String(500), nullable=True))
    # The decider was also the requester (a lone administrator): flagged for review.
    self_approved: bool = Field(default=False, sa_column=Column(Boolean, nullable=False, server_default="false"))
    certificate_uuid: Optional[str] = Field(default=None, sa_column=Column(String(64), nullable=True))
