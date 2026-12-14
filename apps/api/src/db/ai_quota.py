"""Shared counters for the free-model daily budget (see ``services/ai/quota.py``)."""

from sqlalchemy import Column, Integer, String
from sqlmodel import Field, SQLModel


class AiCallCounter(SQLModel, table=True):
    __tablename__ = "ai_call_counter"

    counter_key: str = Field(sa_column=Column(String(64), primary_key=True))
    calls: int = Field(default=0, sa_column=Column(Integer, nullable=False, server_default="0"))
