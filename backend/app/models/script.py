"""Persistence models for scripts and segments (Feature 002; versioned for Feature 003).

Segments are stored as individual rows (not embedded JSON) so Feature 003 can version, edit, and
regenerate them independently. Nested value objects (code blocks, checkpoints, concept lists) are
JSON columns.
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


class ScriptRow(SQLModel, table=True):
    __tablename__ = "script"

    id: str = Field(default_factory=_uuid, primary_key=True)
    brief_id: str = Field(index=True)
    status: str = "draft"
    version: int = 1
    model: str = ""
    prompt_version: str = ""
    opening: str = ""
    closing: str = ""
    annotations: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    structural_report: dict | None = Field(default=None, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now)


class SegmentRow(SQLModel, table=True):
    __tablename__ = "segment"

    id: str = Field(default_factory=_uuid, primary_key=True)
    script_id: str = Field(index=True)
    order_index: int
    agenda_item_id: str | None = None
    role: str = "agenda"
    title: str = ""
    kind: str = "content"
    allocated_min: int = 0
    word_budget: int = 0
    body: str = ""
    code_blocks: list[dict] = Field(default_factory=list, sa_column=Column(JSON))
    checkpoints: list[dict] = Field(default_factory=list, sa_column=Column(JSON))
    transition_out: str = ""
    rationale: str = ""
    concepts_introduced: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    concepts_assumed: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    version: int = 1
    status: str = "generated"
    parent_version_id: str | None = None
    is_current: bool = Field(default=True, index=True)
    locked: bool = False
    created_at: datetime = Field(default_factory=_now)
