"""Staff releasing one learner from one required activity, with a written reason."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlmodel import Field, SQLModel


class GateOverride(SQLModel, table=True):
    __tablename__ = "gate_override"
    __table_args__ = (UniqueConstraint("course_id", "user_id", "activity_id", name="uq_gate_override_course_user_activity"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    course_id: int = Field(sa_column=Column(BigInteger, ForeignKey("course.id", ondelete="CASCADE"), nullable=False, index=True))
    user_id: int = Field(sa_column=Column(Integer, ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True))
    activity_id: int = Field(sa_column=Column(BigInteger, ForeignKey("activity.id", ondelete="CASCADE"), nullable=False))
    reason: str = Field(sa_column=Column(String(500), nullable=False))
    granted_by: Optional[int] = Field(default=None, sa_column=Column(Integer, ForeignKey("user.id", ondelete="SET NULL"), nullable=True))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), sa_column=Column(DateTime(timezone=True), nullable=False))
