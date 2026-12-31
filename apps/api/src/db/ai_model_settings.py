"""The one row of AI model choices an administrator makes in the admin panel."""

from typing import Optional

from sqlalchemy import JSON, Column, ForeignKey, Integer, String
from sqlmodel import Field, SQLModel

from src.db.ai_providers import AiProvider  # noqa: F401  (the provider_id foreign key needs its table)

SETTINGS_ROW_ID = 1


class AiModelSettings(SQLModel, table=True):
    __tablename__ = "ai_model_settings"

    id: int = Field(default=SETTINGS_ROW_ID, sa_column=Column(Integer, primary_key=True, autoincrement=False))
    # OpenRouter model slug used for every AI feature; None keeps the configured defaults.
    primary_model: Optional[str] = Field(default=None, sa_column=Column(String(200), nullable=True))
    # Tried in order when the primary model fails.
    fallback_models: list = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    # Calls per UTC day across all free models (OpenRouter's account-wide free allowance).
    daily_call_limit: Optional[int] = Field(default=None, sa_column=Column(Integer, nullable=True))
    # Free-model calls one user may cause per UTC day.
    per_user_daily_limit: Optional[int] = Field(default=None, sa_column=Column(Integer, nullable=True))
    # The saved provider every AI feature runs on; None keeps the server's configured provider.
    provider_id: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, ForeignKey("ai_provider.id", ondelete="SET NULL"), nullable=True),
    )
