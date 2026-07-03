"""Brief validator (Feature 001) — pure, deterministic, no LLM, no I/O.

Classifies problems into three tiers and returns a structured ``ValidationReport``:

* **Tier 1 — hard errors** (block): empty topic/agenda, non-positive duration, out-of-range
  percentages, split/ratio not summing to 100 (Decision Q6 — reject, never rescale), and per-item
  time hints exceeding the usable budget (FR-012).
* **Assumptions** (disclosed defaults): cold start when ``prior_topics`` is absent (FR-040).
* **Tier 3 — feasibility tensions** (surface + resolve): ``duration_vs_agenda``, ``code_floor``,
  and ``agenda_prior_overlap``, each carrying machine-applicable resolution directives.

All thresholds come from :class:`app.config.ValidationConfig` so they are calibratable and
unit-testable (FR-051). Tensions are only computed when there are no hard errors — the instructor
fixes blockers first, then resolves tensions.
"""

from __future__ import annotations

from app.config import ValidationConfig
from app.pipeline.allocation import assign_kinds, clamp_pct
from app.schemas.brief import (
    Assumption,
    BriefIn,
    Computed,
    ResolutionOption,
    Tension,
    ValidationReport,
)


def validate_brief(brief: BriefIn, config: ValidationConfig) -> ValidationReport:
    """Validate a brief and return a structured report (spec 001 FR-050)."""
    errors = _hard_errors(brief, config)
    assumptions = _assumptions(brief)
    computed = _compute(brief, config)

    tensions: list[Tension] = []
    if not errors:
        tensions = _tensions(brief, config, computed)

    return ValidationReport(
        ok=not errors,
        errors=errors,
        tensions=tensions,
        assumptions=assumptions,
        computed=computed,
    )


# ── Tier 1: hard errors ───────────────────────────────────────────────────────
def _hard_errors(brief: BriefIn, config: ValidationConfig) -> list[str]:
    errors: list[str] = []

    if not brief.topic.strip():
        errors.append("topic must not be empty")
    if not brief.agenda:
        errors.append("agenda must contain at least one item")
    if brief.duration_min <= 0:
        errors.append("duration_min must be greater than 0")

    for name, val in (
        ("beginner_pct", brief.beginner_pct),
        ("advanced_pct", brief.advanced_pct),
        ("content_pct", brief.content_pct),
        ("code_pct", brief.code_pct),
    ):
        if not 0 <= val <= 100:
            errors.append(f"{name} must be between 0 and 100")

    # Decision Q6: reject on mismatch, never silently rescale.
    if brief.beginner_pct + brief.advanced_pct != 100:
        errors.append("beginner_pct + advanced_pct must equal 100")
    if brief.content_pct + brief.code_pct != 100:
        errors.append("content_pct + code_pct must equal 100")

    # FR-012: per-item time hints must fit the usable budget.
    hint_sum = sum(i.time_hint_min for i in brief.agenda if i.time_hint_min)
    usable = brief.duration_min - config.opening_min - config.closing_min
    if hint_sum and hint_sum > usable:
        errors.append(
            f"per-item time hints sum to {hint_sum} min but only {usable} min are usable "
            f"(duration {brief.duration_min} − opening {config.opening_min} − "
            f"closing {config.closing_min})"
        )

    return errors


# ── Assumptions ───────────────────────────────────────────────────────────────
def _assumptions(brief: BriefIn) -> list[Assumption]:
    assumptions: list[Assumption] = []
    if brief.prior_topics is None:
        assumptions.append(
            Assumption(
                message=(
                    "No prior topics provided — assuming a cold start; nothing is treated "
                    "as pre-known beyond the stated audience level."
                )
            )
        )
    return assumptions


# ── Feasibility math ──────────────────────────────────────────────────────────
def _floor_for(kind: str, config: ValidationConfig) -> int:
    return {
        "content": config.content_floor_min,
        "code": config.code_floor_min,
        "mixed": config.mixed_floor_min,
    }[kind]


def _compute(brief: BriefIn, config: ValidationConfig) -> Computed:
    usable = brief.duration_min - config.opening_min - config.closing_min
    kinds = assign_kinds(brief.agenda, brief.code_pct)
    item_floors = sum(_floor_for(kinds[i.id], config) for i in brief.agenda)
    required = config.opening_min + config.closing_min + item_floors
    return Computed(
        required_min=required,
        usable_min=usable,
        duration=brief.duration_min,
        feasible=brief.duration_min >= required,
    )


# ── Tier 3: tensions ──────────────────────────────────────────────────────────
def _tensions(
    brief: BriefIn, config: ValidationConfig, computed: Computed
) -> list[Tension]:
    tensions: list[Tension] = []
    kinds = assign_kinds(brief.agenda, brief.code_pct)

    if not computed.feasible:
        tensions.append(_duration_vs_agenda(brief, config, computed, kinds))

    code_tension = _code_floor(brief, config, kinds)
    if code_tension is not None:
        tensions.append(code_tension)

    overlap = _agenda_prior_overlap(brief)
    if overlap is not None:
        tensions.append(overlap)

    return tensions


def _duration_vs_agenda(
    brief: BriefIn,
    config: ValidationConfig,
    computed: Computed,
    kinds: dict[str, str],
) -> Tension:
    gap = computed.required_min - brief.duration_min
    usable = computed.usable_min

    # How many agenda items (in order) fit within the usable budget.
    running = 0
    fit = 0
    for item in brief.agenda:
        running += _floor_for(kinds[item.id], config)
        if running <= usable:
            fit += 1
        else:
            break
    fit = max(1, fit)
    suggested_cuts = [i.title for i in brief.agenda[fit:]]

    options = [
        ResolutionOption(
            label=f"Extend duration to {computed.required_min} min",
            description=(
                f"Covering all {len(brief.agenda)} items at teachable depth needs about "
                f"{computed.required_min} min ({gap} min more than requested)."
            ),
            directive={"extend_duration_to": computed.required_min},
        ),
        ResolutionOption(
            label=f"Cover ~{fit} items in {brief.duration_min} min",
            description="Trim or merge the agenda to what fits; move the rest to a later session.",
            directive={"cap_agenda_to": fit, "suggested_cuts": suggested_cuts},
        ),
        ResolutionOption(
            label="Keep all items at survey depth",
            description="Compress every segment to headline depth; fewer checkpoints and less "
            "live coding. Trades depth for coverage.",
            directive={"mode": "compress"},
        ),
    ]

    # Live coding is time-expensive; offer a content-heavier split when code is involved.
    if brief.code_pct > 0:
        new_code = max(0, brief.code_pct - 20)
        options.append(
            ResolutionOption(
                label=f"Shift ratio to {100 - new_code}% content / {new_code}% code",
                description="Reduce live-coding time, which is the most time-expensive part.",
                directive={"shift_ratio_to": {"content": 100 - new_code, "code": new_code}},
            )
        )

    return Tension(
        id="duration_vs_agenda",
        severity="high",
        message=(
            f"{len(brief.agenda)} agenda items need about {computed.required_min} min at "
            f"teachable depth; you allotted {brief.duration_min} ({gap} min short)."
        ),
        options=options,
    )


def _code_floor(
    brief: BriefIn, config: ValidationConfig, kinds: dict[str, str]
) -> Tension | None:
    n_code = sum(1 for k in kinds.values() if k in ("code", "mixed"))
    if n_code == 0:
        return None
    code_minutes = brief.duration_min * clamp_pct(brief.code_pct) / 100
    if code_minutes / n_code >= config.code_floor_min:
        return None

    return Tension(
        id="code_floor",
        severity="medium",
        message=(
            f"{brief.code_pct}% code over {brief.duration_min} min = "
            f"{code_minutes:.0f} code-minutes across ~{n_code} code segment(s); "
            f"that is below the {config.code_floor_min}-min floor for meaningful live coding."
        ),
        options=[
            ResolutionOption(
                label="Use fewer code segments",
                description="Concentrate live coding into fewer, longer segments.",
                directive={"max_code_segments": max(1, int(code_minutes // config.code_floor_min))},
            ),
            ResolutionOption(
                label="Raise the content share",
                description="Lower the code percentage so each code segment has room to breathe.",
                directive={"shift_ratio_to": {"content": min(100, brief.content_pct + 20),
                                              "code": max(0, brief.code_pct - 20)}},
            ),
        ],
    )


def _agenda_prior_overlap(brief: BriefIn) -> Tension | None:
    prior = {p.strip().lower() for p in (brief.prior_topics or [])}
    if not prior:
        return None
    overlaps = [i for i in brief.agenda if i.title.strip().lower() in prior]
    if not overlaps:
        return None

    titles = ", ".join(i.title for i in overlaps)
    return Tension(
        id="agenda_prior_overlap",
        severity="medium",
        message=(
            f"These agenda items are also listed as already covered: {titles}. "
            "Teach them again, or treat them as a quick recap/callback?"
        ),
        options=[
            ResolutionOption(
                label="Treat as recap (default)",
                description="Give a short callback instead of re-teaching from scratch.",
                directive={"overlap_mode": "recap", "items": [i.id for i in overlaps]},
            ),
            ResolutionOption(
                label="Teach fully",
                description="Ignore the prior-coverage note and teach these items in full.",
                directive={"overlap_mode": "teach", "items": [i.id for i in overlaps]},
            ),
        ],
    )
