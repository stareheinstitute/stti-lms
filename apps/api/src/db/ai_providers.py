"""AI providers an administrator connects: a kind, an optional address, and an encrypted API key."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, Column, DateTime, String, Text
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class AiProvider(SQLModel, table=True):
    """One connected provider. The key is encrypted at rest (key derived from the app secret)
    and is never returned by any endpoint; only whether one is set and its last four characters."""

    __tablename__ = "ai_provider"

    id: Optional[int] = Field(default=None, primary_key=True)
    # Short, URL-safe, unique name the administrator sees, e.g. "gemini" or "inferway".
    slug: str = Field(sa_column=Column(String(40), nullable=False, unique=True, index=True))
    label: str = Field(sa_column=Column(String(80), nullable=False))
    # One of providers.KINDS.
    kind: str = Field(sa_column=Column(String(24), nullable=False))
    # Needed for "openai_compatible" and "ollama"; optional override for the other kinds.
    base_url: Optional[str] = Field(default=None, sa_column=Column(String(500), nullable=True))
    encrypted_api_key: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    # Model names the administrator offers from this provider (typed or fetched).
    models: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
    updated_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
