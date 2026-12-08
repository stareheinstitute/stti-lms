"""State for work that is not done inside the request that caused it.

``job_schedule`` holds one row per recurring job; ``job`` holds one-off work.
Both are claimed by pushing a lease into the future, so a function that dies
mid-run leaves its work to be picked up again when the lease ends.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Column, DateTime, Index, Text
from sqlmodel import Field, SQLModel


def _timestamp(nullable: bool = True) -> Column:
    return Column(DateTime(timezone=True), nullable=nullable)


class JobSchedule(SQLModel, table=True):
    __tablename__ = "job_schedule"

    name: str = Field(primary_key=True)
    every_seconds: int
    last_started_at: Optional[datetime] = Field(default=None, sa_column=_timestamp())
    # Set while a run is in progress; another tick leaves the job alone until then.
    locked_until: Optional[datetime] = Field(default=None, sa_column=_timestamp())
    # Why the latest run failed; cleared by the next success.
    last_error: Optional[str] = Field(default=None, sa_column=Column(Text))


class Job(SQLModel, table=True):
    __tablename__ = "job"
    __table_args__ = (Index("ix_job_status_run_after", "status", "run_after"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    kind: str
    payload: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    # Earliest time to run. Claiming moves it forward by the lease.
    run_after: datetime = Field(sa_column=_timestamp(nullable=False))
    attempts: int = 0
    # "pending" until it succeeds ("done") or has failed too often ("failed").
    status: str = "pending"
    last_error: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(sa_column=_timestamp(nullable=False))
