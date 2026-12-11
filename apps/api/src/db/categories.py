"""Subjects an institute files its courses and paths under."""

from typing import Optional

from sqlalchemy import BigInteger, Column, ForeignKey, Index, Integer
from sqlmodel import Field, SQLModel


class Category(SQLModel, table=True):
    # The slug is the name without case or extra spaces, so this index is what
    # stops "Mathematics" and " mathematics " existing side by side.
    __table_args__ = (Index("uq_category_org_slug", "org_id", "slug", unique=True),)

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False)
    )
    name: str = Field(max_length=80)
    slug: str = Field(max_length=80)
    position: int = 0
    # Archived: kept on what already has it, offered and filtered by nowhere.
    archived: bool = False


class CourseCategory(SQLModel, table=True):
    __tablename__ = "course_category"

    course_id: int = Field(
        sa_column=Column(Integer, ForeignKey("course.id", ondelete="CASCADE"), primary_key=True)
    )
    category_id: int = Field(
        sa_column=Column(Integer, ForeignKey("category.id", ondelete="CASCADE"), primary_key=True, index=True)
    )


class PathCategory(SQLModel, table=True):
    __tablename__ = "path_category"

    path_id: int = Field(
        sa_column=Column(Integer, ForeignKey("path.id", ondelete="CASCADE"), primary_key=True)
    )
    category_id: int = Field(
        sa_column=Column(Integer, ForeignKey("category.id", ondelete="CASCADE"), primary_key=True, index=True)
    )
