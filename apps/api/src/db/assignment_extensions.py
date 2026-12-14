"""A teacher giving one learner more time on one assignment."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlmodel import Field, SQLModel


class AssignmentExtension(SQLModel, table=True):
    __tablename__ = "assignment_extension"
    __table_args__ = (UniqueConstraint("assignment_id", "user_id", name="uq_assignment_extension_assignment_user"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    assignment_id: int = Field(sa_column=Column(Integer, ForeignKey("assignment.id", ondelete="CASCADE"), nullable=False, index=True))
    user_id: int = Field(sa_column=Column(Integer, ForeignKey("user.id", ondelete="CASCADE"), nullable=False))
    extended_until: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    reason: str = Field(sa_column=Column(String(500), nullable=False))
    granted_by: Optional[int] = Field(default=None, sa_column=Column(Integer, ForeignKey("user.id", ondelete="SET NULL"), nullable=True))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), sa_column=Column(DateTime(timezone=True), nullable=False))
