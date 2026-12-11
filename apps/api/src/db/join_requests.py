"""People who asked to join an institute that approves its members.

Until someone approves, they have an account and no membership, so every
membership check already keeps them out.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Index, Integer, String, text
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class OrgJoinRequest(SQLModel, table=True):
    __tablename__ = "org_join_request"
    # One open request per person; decided ones stay as history.
    __table_args__ = (
        Index(
            "uq_org_join_request_pending", "org_id", "user_id", unique=True,
            postgresql_where=text("status = 'pending'"), sqlite_where=text("status = 'pending'"),
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    user_id: int = Field(
        sa_column=Column(Integer, ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    status: str = Field(default="pending", sa_column=Column(String(16), nullable=False, server_default="pending"))
    # Why it was rejected.
    reason: str = Field(default="", max_length=500)
    created_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
    # No foreign key: history outlives the person who decided.
    decided_by: Optional[int] = None
    decided_at: Optional[datetime] = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    # Set on the request that administrators were told about.
    admins_notified_at: Optional[datetime] = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
