"""Reusable grading criteria.

A template is a named list of criteria, each with points. Applying one to an
assignment copies its text into the assignment's AI grading instructions, so
editing or deleting the template later never changes assignments that used it.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, BigInteger, Column, DateTime, ForeignKey, Integer, String
from sqlmodel import Field, SQLModel


class RubricTemplate(SQLModel, table=True):
    __tablename__ = "rubric_template"

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False, index=True))
    name: str = Field(sa_column=Column(String(120), nullable=False))
    # [{"name": str, "points": int, "description": str}]
    criteria: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    created_by: Optional[int] = Field(default=None, sa_column=Column(Integer, ForeignKey("user.id", ondelete="SET NULL"), nullable=True))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), sa_column=Column(DateTime(timezone=True), nullable=False))
