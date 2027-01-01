"""Support tickets: a student's question to the institute's administrators, and the replies."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Index, Integer, String, Text
from sqlmodel import Field, SQLModel

OPEN, ANSWERED, CLOSED = "open", "answered", "closed"
STATUSES = (OPEN, ANSWERED, CLOSED)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class SupportTicket(SQLModel, table=True):
    __tablename__ = "support_ticket"
    __table_args__ = (
        Index("ix_support_ticket_org_status", "org_id", "status"),
        Index("ix_support_ticket_user_created", "user_id", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    ticket_uuid: str = Field(sa_column=Column(String(64), nullable=False, unique=True, index=True))
    org_id: int = Field(sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False))
    user_id: int = Field(sa_column=Column(Integer, ForeignKey("user.id", ondelete="CASCADE"), nullable=False))
    subject: str = Field(sa_column=Column(String(200), nullable=False))
    # open: waiting for an administrator; answered: waiting for the student; closed.
    status: str = Field(default=OPEN, sa_column=Column(String(10), nullable=False))
    created_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
    last_message_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
    closed_at: Optional[datetime] = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    # When administrators were last told this ticket waits for them; None means they have not been told yet.
    admin_notified_at: Optional[datetime] = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))


class SupportMessage(SQLModel, table=True):
    __tablename__ = "support_message"

    id: Optional[int] = Field(default=None, primary_key=True)
    ticket_id: int = Field(sa_column=Column(Integer, ForeignKey("support_ticket.id", ondelete="CASCADE"), nullable=False, index=True))
    author_id: Optional[int] = Field(default=None, sa_column=Column(Integer, ForeignKey("user.id", ondelete="SET NULL"), nullable=True))
    # Whether the author answered as an administrator (not who they are today).
    from_staff: bool = Field(default=False, sa_column=Column(Boolean, nullable=False, default=False))
    body: str = Field(sa_column=Column(Text, nullable=False))
    created_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))


class SupportEmailLog(SQLModel, table=True):
    """One row per batch of support email sent, so the daily budget can be counted."""

    __tablename__ = "support_email_log"

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False))
    sent_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False, index=True))
    recipients: int = Field(default=0, sa_column=Column(Integer, nullable=False))
