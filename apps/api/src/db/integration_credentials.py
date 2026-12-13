"""Secrets for outside services an institute connects, kept encrypted."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class IntegrationCredential(SQLModel, table=True):
    """One connected account per provider per institute. The token is encrypted
    with a key derived from the app secret and never returned by any endpoint."""

    __tablename__ = "integration_credential"
    __table_args__ = (UniqueConstraint("org_id", "provider", name="uq_integration_credential_org_provider"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    org_id: int = Field(sa_column=Column(BigInteger, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False, index=True))
    provider: str = Field(sa_column=Column(String(24), nullable=False))
    encrypted_token: str = Field(sa_column=Column(Text, nullable=False))
    account_email: Optional[str] = Field(default=None, sa_column=Column(String(320), nullable=True))
    # connected | disconnected
    status: str = Field(default="connected", sa_column=Column(String(14), nullable=False, server_default="connected"))
    connected_by: Optional[int] = Field(default=None, sa_column=Column(BigInteger, nullable=True))
    updated_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
