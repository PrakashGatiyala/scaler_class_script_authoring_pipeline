"""Review/sign-off request & response schemas (Feature 003)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

# Fixed reason vocabulary (Decision Q11) plus an optional free-text note.
REASON_ENUM = {"tone", "inaccuracy", "too_shallow", "too_deep", "pacing", "other"}


class SegmentEditIn(BaseModel):
    """Patch a segment's editable content. Omitted fields are left unchanged."""

    instructor_name: str
    body: str | None = None
    code_blocks: list[dict] | None = None
    checkpoints: list[dict] | None = None
    transition_out: str | None = None
    rationale: str | None = None
    reason: str | None = None  # one of REASON_ENUM
    reason_note: str | None = None


class RegenerateIn(BaseModel):
    instructor_name: str
    instruction: str | None = None


class LockIn(BaseModel):
    locked: bool = True


class ApprovalIn(BaseModel):
    instructor_name: str
    comment: str | None = None


class RequestChangesIn(BaseModel):
    instructor_name: str
    note: str | None = None


class ApprovalOut(BaseModel):
    id: str
    script_id: str
    approved_version: int
    content_hash: str
    instructor_id: str
    comment: str | None = None
    approved_at: datetime


class DiffOut(BaseModel):
    segment_id: str
    order_index: int
    from_version: int
    to_version: int
    before: str
    after: str
    diff: str
    source: str


class ExportRow(BaseModel):
    """Generic export row (also serialized as JSONL)."""

    data: dict = Field(default_factory=dict)
