"""Where rule settings are stored: one row per place that overrides something."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, BigInteger, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class RuleSettings(SQLModel, table=True):
    __tablename__ = "rule_settings"
    __table_args__ = (UniqueConstraint("scope", "scope_id", name="uq_rule_settings_scope"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    # org | course | path | class; scope_id is that row's id.
    scope: str = Field(sa_column=Column(String(8), nullable=False))
    scope_id: int
    # Only what this scope sets itself: {group: {field: value}}.
    values: dict = Field(default_factory=dict, sa_column=Column("overrides", JSON, nullable=False))
    updated_by: Optional[int] = None
    updated_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))


class RulesApplication(SQLModel, table=True):
    """A record of staff replacing current students' rules with today's."""

    __tablename__ = "rules_application"

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False)
    )
    class_id: int = Field(
        sa_column=Column(Integer, ForeignKey("teaching_class.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    # No foreign key: the record outlives the person.
    applied_by: int
    applied_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
    students: int = 0
