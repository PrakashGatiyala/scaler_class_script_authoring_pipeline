"""Persistence models for the review signal (Feature 003).

``Edit`` and ``Approval`` are immutable, event-sourced records. They are the product's most valuable
signal (Article VI), attributable back to the exact brief, plan slot, model, and prompt version.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Edit(SQLModel, table=True):
    __tablename__ = "edit"

    id: str = Field(default_factory=_uuid, primary_key=True)
    script_id: str = Field(index=True)
    segment_id: str = Field(index=True)  # the id of the NEW (to_version) segment row
    order_index: int
    from_version: int
    to_version: int
    before: str = ""
    after: str = ""
    diff: str = ""
    source: str = "manual_edit"  # manual_edit | regeneration_request | regeneration_accepted
    instruction: str | None = None
    reason: str | None = None  # enum: tone|inaccuracy|too_shallow|too_deep|pacing|other
    reason_note: str | None = None
    instructor_id: str = ""  # free-text instructor name (Q1)
    created_at: datetime = Field(default_factory=_now)


class Approval(SQLModel, table=True):
    __tablename__ = "approval"

    id: str = Field(default_factory=_uuid, primary_key=True)
    script_id: str = Field(index=True)
    approved_version: int
    content_hash: str
    instructor_id: str = ""
    comment: str | None = None
    approved_at: datetime = Field(default_factory=_now)
