"""Generation-pipeline schemas (Feature 002).

Pipeline DTOs (plain Pydantic) — distinct from the SQLModel persistence models in
``app.models.script``. The planner emits a deterministic ``ScriptPlan`` (per-segment minutes,
kind, concepts); the generator/assembler fill it into a ``Script`` of ``Segment`` objects.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class PlannedSegment(BaseModel):
    """One slot in the deterministic plan (spec 002 FR-101)."""

    order_index: int
    agenda_item_id: str | None  # None for opening / closing
    role: str  # "opening" | "agenda" | "closing"
    title: str
    kind: str  # "content" | "code" | "mixed"
    allocated_min: int
    word_budget: int
    concepts_introduced: list[str] = Field(default_factory=list)
    concepts_assumed: list[str] = Field(default_factory=list)


class ScriptPlan(BaseModel):
    """The full deterministic skeleton; Σ allocated_min == duration_min (spec 002 FR-102)."""

    brief_id: str
    duration_min: int
    segments: list[PlannedSegment]
    applied_directives: list[dict] = Field(default_factory=list)
    annotations: list[str] = Field(default_factory=list)


class CodeBlock(BaseModel):
    language: str
    code: str
    walkthrough: list[str] = Field(default_factory=list)


class Checkpoint(BaseModel):
    kind: str  # "question" | "exercise"
    prompt: str
    answer: str | None = None


class Segment(BaseModel):
    """A written segment (spec 002 FR-110)."""

    id: str | None = None
    order_index: int
    agenda_item_id: str | None
    role: str = "agenda"
    title: str
    kind: str
    allocated_min: int
    word_budget: int
    body: str = ""
    code_blocks: list[CodeBlock] = Field(default_factory=list)
    checkpoints: list[Checkpoint] = Field(default_factory=list)
    transition_out: str = ""
    rationale: str = ""
    concepts_introduced: list[str] = Field(default_factory=list)
    concepts_assumed: list[str] = Field(default_factory=list)
    version: int = 1
    status: str = "generated"


class Script(BaseModel):
    """A full draft script (spec 002 FR-130)."""

    id: str | None = None
    brief_id: str
    status: str = "draft"
    version: int = 1
    model: str
    prompt_version: str
    opening: str = ""
    closing: str = ""
    segments: list[Segment] = Field(default_factory=list)
    annotations: list[str] = Field(default_factory=list)
    structural_report: dict | None = None  # attached by FR-140


class GenerateRequest(BaseModel):
    """Body for ``POST /api/briefs/{id}/generate``.

    ``directives`` are resolution directives chosen for tensions (Feature 001). ``acknowledge``
    lets the instructor proceed past unresolved tensions with a documented safe default (FR-034).
    """

    directives: list[dict] = Field(default_factory=list)
    acknowledge: bool = False
