"""Project groups inside a class, and the hand-ins they make.

A learner is in at most one group per class. A group hands in once per
assignment: ``GroupSubmission`` is that claim, unique per (assignment, group),
so two members pressing submit together make one hand-in. Every member's own
``AssignmentUserSubmission`` row points at the claim and keeps the grade it was
given, so moving a member to another group later never changes what they earned.
"""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import JSON, BigInteger, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ProjectGroup(SQLModel, table=True):
    __tablename__ = "project_group"

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False, index=True))
    class_id: int = Field(sa_column=Column(Integer, ForeignKey("teaching_class.id", ondelete="CASCADE"), nullable=False, index=True))
    group_uuid: str = Field(sa_column=Column(String(64), nullable=False, unique=True, index=True))
    name: str = Field(sa_column=Column(String(120), nullable=False))


class ProjectGroupMember(SQLModel, table=True):
    __tablename__ = "project_group_member"
    __table_args__ = (UniqueConstraint("class_id", "user_id", name="uq_project_group_member_class_user"),)

    group_id: int = Field(sa_column=Column(Integer, ForeignKey("project_group.id", ondelete="CASCADE"), primary_key=True))
    user_id: int = Field(sa_column=Column(Integer, ForeignKey("user.id", ondelete="CASCADE"), primary_key=True, index=True))
    # Repeated from the group so "one group per class" is enforced by the database.
    class_id: int = Field(sa_column=Column(Integer, ForeignKey("teaching_class.id", ondelete="CASCADE"), nullable=False))


class GroupSubmission(SQLModel, table=True):
    __tablename__ = "group_submission"
    __table_args__ = (UniqueConstraint("assignment_id", "group_id", name="uq_group_submission_assignment_group"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    assignment_id: int = Field(sa_column=Column(Integer, ForeignKey("assignment.id", ondelete="CASCADE"), nullable=False, index=True))
    group_id: int = Field(sa_column=Column(Integer, ForeignKey("project_group.id", ondelete="CASCADE"), nullable=False))
    submitted_by: int = Field(sa_column=Column(Integer, ForeignKey("user.id", ondelete="CASCADE"), nullable=False))
    # Who was in the group when it handed in; they all receive its grade, even if moved later.
    member_ids: List[int] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
