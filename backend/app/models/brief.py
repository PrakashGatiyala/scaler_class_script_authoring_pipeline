"""Persistence model for the instructor brief (Feature 001).

The agenda and prior-topics are stored as JSON columns so the ordered, nested input contract is
preserved without extra tables at this stage.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Brief(SQLModel, table=True):
    id: str = Field(default_factory=_uuid, primary_key=True)
    topic: str
    agenda: list[dict] = Field(sa_column=Column(JSON))
    beginner_pct: int
    advanced_pct: int
    duration_min: int
    content_pct: int
    code_pct: int
    prior_topics: list[str] | None = Field(default=None, sa_column=Column(JSON))
    instructor_name: str
    created_at: datetime = Field(default_factory=_now)
