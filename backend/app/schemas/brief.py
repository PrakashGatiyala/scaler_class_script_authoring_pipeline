"""Brief input contract and validation-report schemas (Feature 001).

These DTOs are the shared contract between the frontend, backend, and evals (spec 001 FR-003).
Field-level type checks live here; business validation (ranges, sums, feasibility) lives in
``app.pipeline.validator`` so it can be reported as a structured ``ValidationReport`` rather than
raised as opaque type errors.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

# Allowed values for a per-item content/code preference (Decision Q14).
ContentCodePref = str  # one of: "content" | "code" | "mixed"


class AgendaItem(BaseModel):
    """One ordered agenda entry. May carry optional per-item hints (Decision Q14)."""

    id: str
    title: str
    time_hint_min: int | None = None
    content_code_pref: ContentCodePref | None = None


class BriefIn(BaseModel):
    """The instructor brief — the pipeline's input contract (spec 001 FR-001)."""

    topic: str
    agenda: list[AgendaItem] = Field(default_factory=list)
    beginner_pct: int
    advanced_pct: int
    duration_min: int
    content_pct: int
    code_pct: int
    prior_topics: list[str] | None = None
    instructor_name: str


class ResolutionOption(BaseModel):
    """A concrete, machine-applicable way to resolve a tension (spec 001 FR-031)."""

    label: str
    description: str
    directive: dict  # e.g. {"extend_duration_to": 60} | {"cap_agenda_to": 5} | {"mode": "compress"}


class Tension(BaseModel):
    """An internal inconsistency surfaced with resolution options (spec 001 §3.4)."""

    id: str  # "duration_vs_agenda" | "code_floor" | "agenda_prior_overlap"
    severity: str  # "low" | "medium" | "high"
    message: str
    options: list[ResolutionOption] = Field(default_factory=list)


class Assumption(BaseModel):
    """A default the system applied and disclosed rather than deciding silently (Article VII)."""

    message: str


class Computed(BaseModel):
    """Transparency block: the feasibility math behind the report (spec 001 FR-050)."""

    required_min: int
    usable_min: int
    duration: int
    feasible: bool


class ValidationReport(BaseModel):
    """Structured result of validating a brief (spec 001 FR-050)."""

    ok: bool  # True when there are no hard (blocking) errors
    errors: list[str] = Field(default_factory=list)
    tensions: list[Tension] = Field(default_factory=list)
    assumptions: list[Assumption] = Field(default_factory=list)
    computed: Computed


class BriefOut(BaseModel):
    """Persisted brief returned to clients."""

    id: str
    topic: str
    agenda: list[AgendaItem]
    beginner_pct: int
    advanced_pct: int
    duration_min: int
    content_pct: int
    code_pct: int
    prior_topics: list[str] | None
    instructor_name: str


class CreateBriefResponse(BaseModel):
    """Response envelope for ``POST /api/briefs`` (spec 001 plan §1)."""

    brief: BriefOut
    report: ValidationReport
