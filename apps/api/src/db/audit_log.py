"""The organization audit log: who did what to which target, and when.

Entries are appended and never edited. The actor has no foreign key: the entry
keeps ``actor_label`` (the person's name when the entry was written) so it still
reads correctly after the account is deleted.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, BigInteger, Column, DateTime, ForeignKey, Index, Integer, String
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class AuditLogEntry(SQLModel, table=True):
    __tablename__ = "audit_log_entry"
    __table_args__ = (
        Index("ix_audit_log_entry_org_created", "org_id", "created_at"),
        Index("ix_audit_log_entry_org_action", "org_id", "action"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False))
    created_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
    # No foreign key on purpose: see the module docstring.
    actor_id: Optional[int] = Field(default=None, sa_column=Column(Integer, nullable=True))
    actor_label: str = Field(default="System", sa_column=Column(String(200), nullable=False))
    # Dotted verb, e.g. ``roles.updated``.
    action: str = Field(sa_column=Column(String(80), nullable=False))
    target_type: Optional[str] = Field(default=None, sa_column=Column(String(40), nullable=True))
    target_id: Optional[str] = Field(default=None, sa_column=Column(String(120), nullable=True))
    target_name: Optional[str] = Field(default=None, sa_column=Column(String(200), nullable=True))
    # success | denied | failed
    outcome: str = Field(default="success", sa_column=Column(String(10), nullable=False))
    reason: Optional[str] = Field(default=None, sa_column=Column(String(300), nullable=True))
    # ui | mcp | api | system
    via: Optional[str] = Field(default=None, sa_column=Column(String(20), nullable=True))
    before: Optional[dict] = Field(default=None, sa_column=Column(JSON, nullable=True))
    after: Optional[dict] = Field(default=None, sa_column=Column(JSON, nullable=True))
    details: Optional[dict] = Field(default=None, sa_column=Column(JSON, nullable=True))
