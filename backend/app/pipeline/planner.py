"""Planner (Feature 002): brief + directives -> deterministic ScriptPlan.

Time and ratio math are deterministic (app.pipeline.allocation); the LLM only assists with
per-item concept extraction. Concepts_assumed for each segment is computed so that it contains
only prior topics or concepts introduced in earlier segments -- i.e. introduce-before-use holds by
construction (spec 002 FR-106).
"""

from __future__ import annotations

from app.config import ValidationConfig
from app.llm.client import LLMClient, extract_json
from app.llm.prompts import plan_concepts_prompt
from app.pipeline.allocation import allocate_minutes, assign_kinds, word_budget
from app.schemas.brief import BriefIn
from app.schemas.script import PlannedSegment, ScriptPlan


def apply_directives(
    brief: BriefIn, directives: list[dict] | None
) -> tuple[BriefIn, list[str], list[dict]]:
    """Apply resolution directives from Feature 001 (spec 002 FR-105)."""
    annotations: list[str] = []
    applied: list[dict] = []
    effective = brief

    for directive in directives or []:
        if "extend_duration_to" in directive:
            effective = effective.model_copy(
                update={"duration_min": int(directive["extend_duration_to"])}
            )
            annotations.append(f"Duration extended to {directive['extend_duration_to']} min.")
        elif "cap_agenda_to" in directive:
            k = int(directive["cap_agenda_to"])
            effective = effective.model_copy(update={"agenda": effective.agenda[:k]})
            annotations.append(f"Agenda capped to {k} items to fit the budget.")
        elif "shift_ratio_to" in directive:
            ratio = directive["shift_ratio_to"]
            effective = effective.model_copy(
                update={"content_pct": int(ratio["content"]), "code_pct": int(ratio["code"])}
            )
            annotations.append(
                f"Content/code ratio shifted to {ratio['content']}/{ratio['code']}."
            )
        elif directive.get("mode") == "compress":
            annotations.append("Depth reduced to fit the time budget (survey depth).")
        else:
            continue
        applied.append(directive)

    return effective, annotations, applied


def extract_concepts(
    brief: BriefIn, llm: LLMClient, *, model: str, temperature: float
) -> dict[str, list[str]]:
    """Ask the LLM for the concepts each agenda item introduces (prior topics removed)."""
    if not brief.agenda:
        return {}
    system, user = plan_concepts_prompt(brief)
    try:
        raw = llm.complete(
            system=system,
            messages=[{"role": "user", "content": user}],
            model=model,
            temperature=temperature,
            max_tokens=1024,
        )
        data = extract_json(raw)
        concepts = data.get("concepts", {}) if isinstance(data, dict) else {}
    except Exception:
        concepts = {}

    prior = {p.strip().lower() for p in (brief.prior_topics or [])}
    result: dict[str, list[str]] = {}
    for item in brief.agenda:
        raw_list = concepts.get(item.id) or []
        result[item.id] = [
            c.strip()
            for c in raw_list
            if isinstance(c, str) and c.strip() and c.strip().lower() not in prior
        ]
    return result


def build_plan(
    brief_in: BriefIn,
    config: ValidationConfig,
    llm: LLMClient,
    *,
    model: str,
    temperature: float,
    brief_id: str = "",
    directives: list[dict] | None = None,
    use_llm_concepts: bool = True,
) -> ScriptPlan:
    brief, annotations, applied = apply_directives(brief_in, directives)
    kinds = assign_kinds(brief.agenda, brief.code_pct)
    minutes = allocate_minutes(
        brief.agenda,
        kinds,
        duration_min=brief.duration_min,
        code_pct=brief.code_pct,
        opening_min=config.opening_min,
        closing_min=config.closing_min,
    )
    introduced_map = (
        extract_concepts(brief, llm, model=model, temperature=temperature)
        if use_llm_concepts
        else {}
    )
    prior = list(brief.prior_topics or [])

    segments: list[PlannedSegment] = []
    idx = 0

    segments.append(
        PlannedSegment(
            order_index=idx,
            agenda_item_id=None,
            role="opening",
            title="Opening & framing",
            kind="content",
            allocated_min=config.opening_min,
            word_budget=word_budget(config.opening_min, "content", config.words_per_minute),
            concepts_introduced=[],
            concepts_assumed=list(prior),
        )
    )
    idx += 1

    seen: list[str] = []
    for item in brief.agenda:
        kind = kinds[item.id]
        mins = minutes[item.id]
        introduced = introduced_map.get(item.id, [])
        segments.append(
            PlannedSegment(
                order_index=idx,
                agenda_item_id=item.id,
                role="agenda",
                title=item.title,
                kind=kind,
                allocated_min=mins,
                word_budget=word_budget(mins, kind, config.words_per_minute),
                concepts_introduced=introduced,
                concepts_assumed=list(prior) + list(seen),
            )
        )
        seen.extend(introduced)
        idx += 1

    segments.append(
        PlannedSegment(
            order_index=idx,
            agenda_item_id=None,
            role="closing",
            title="Recap & next steps",
            kind="content",
            allocated_min=config.closing_min,
            word_budget=word_budget(config.closing_min, "content", config.words_per_minute),
            concepts_introduced=[],
            concepts_assumed=list(prior) + list(seen),
        )
    )

    total = sum(s.allocated_min for s in segments)
    if total != brief.duration_min:
        annotations.append(
            f"Timing sums to {total} min vs requested {brief.duration_min} min "
            "(agenda too large for the budget; compressed as far as possible)."
        )

    return ScriptPlan(
        brief_id=brief_id,
        duration_min=brief.duration_min,
        segments=segments,
        applied_directives=applied,
        annotations=annotations,
    )
