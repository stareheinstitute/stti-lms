from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlmodel import Field, SQLModel


class EmailPreference(SQLModel, table=True):
    """
    Per-user opt-out state for non-transactional email.

    Created lazily: the absence of a row means "opted in, never asked", which
    is why this is a table rather than a column on ``user``: it needs a
    tri-state, and adding a column to the hottest table in the schema for it
    would be a poor trade.

    Transactional mail (password reset, invitation, address verification)
    ignores this table entirely.
    """

    __tablename__ = "email_preference"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_email_preference_user"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(
            Integer,
            ForeignKey("user.id", ondelete="CASCADE"),
            nullable=False,
        )
    )
    lifecycle_opt_out: bool = Field(
        default=False, sa_column=Column(Boolean, nullable=False, default=False)
    )
    # Reserved for a future "product updates" category; a separate flag now
    # avoids a migration when that category ships.
    product_updates_opt_out: bool = Field(
        default=False, sa_column=Column(Boolean, nullable=False, default=False)
    )
    unsubscribed_at: Optional[datetime] = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    # "email_link" | "dashboard" | "admin" | "bounce" | "complaint"
    source: Optional[str] = Field(default=None, sa_column=Column(String(32), nullable=True))
    # Set by a hard bounce or a spam complaint. Unlike lifecycle_opt_out this is
    # not the reader's preference; it is a delivery fact, and it must survive
    # any later re-subscribe, because continuing to mail a dead address or a
    # complainant is what actually costs a sending domain its reputation.
    suppressed: bool = Field(
        default=False, sa_column=Column(Boolean, nullable=False, default=False)
    )
    suppressed_reason: Optional[str] = Field(
        default=None, sa_column=Column(String(32), nullable=True)
    )
