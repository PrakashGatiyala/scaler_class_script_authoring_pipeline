"""Orchestrator (Feature 002): run the full pipeline and expose single-segment regeneration.

``generate`` runs plan -> generate (agenda segments) -> assemble (opening/closing) -> attach the
structural self-check (FR-140). ``regenerate_segment`` reuses a segment's *frozen plan slot* so
totals and neighbors are untouched -- the contract Feature 003 builds on (FR-104/FR-211).
"""

from __future__ import annotations

from app.config import ValidationConfig
from app.evals.structural import run_structural
from app.llm.client import LLMClient, extract_json
from app.llm.prompts import PROMPT_VERSION, whole_script_prompt
from app.pipeline.assembler import render_closing, render_opening
from app.pipeline.generator import segment_from_data, write_segment
from app.pipeline.planner import apply_directives, build_plan
from app.schemas.brief import BriefIn
from app.schemas.script import PlannedSegment, Script, Segment


def generate(
    brief_in: BriefIn,
    config: ValidationConfig,
    llm: LLMClient,
    *,
    model: str,
    temperature: float,
    brief_id: str = "",
    directives: list[dict] | None = None,
    self_refine: bool = True,
    single_call: bool = False,
) -> Script:
    if single_call:
        return _generate_single_call(
            brief_in,
            config,
            llm,
            model=model,
            temperature=temperature,
            brief_id=brief_id,
            directives=directives,
        )
    plan = build_plan(
        brief_in,
        config,
        llm,
        model=model,
        temperature=temperature,
        brief_id=brief_id,
        directives=directives,
    )
    # The brief the segments are actually written against (directives applied).
    effective_brief, _, _ = apply_directives(brief_in, directives)

    opening_planned = next(p for p in plan.segments if p.role == "opening")
    closing_planned = next(p for p in plan.segments if p.role == "closing")
    agenda_planned = [p for p in plan.segments if p.role == "agenda"]
    agenda_titles = [p.title for p in agenda_planned]

    agenda_segments: list[Segment] = []
    for i, planned in enumerate(agenda_planned):
        prev_title = agenda_planned[i - 1].title if i > 0 else opening_planned.title
        next_title = (
            agenda_planned[i + 1].title if i < len(agenda_planned) - 1 else closing_planned.title
        )
        agenda_segments.append(
            write_segment(
                effective_brief,
                planned,
                prev_title,
                next_title,
                llm,
                model=model,
                temperature=temperature,
                self_refine=self_refine,
            )
        )

    opening_seg = render_opening(
        effective_brief, opening_planned, agenda_titles, llm, model=model, temperature=temperature
    )
    closing_seg = render_closing(
        effective_brief, closing_planned, agenda_titles, llm, model=model, temperature=temperature
    )

    segments = sorted(
        [opening_seg, *agenda_segments, closing_seg], key=lambda s: s.order_index
    )

    script = Script(
        brief_id=brief_id,
        model=model,
        prompt_version=PROMPT_VERSION,
        opening=opening_seg.body,
        closing=closing_seg.body,
        segments=segments,
        annotations=plan.annotations,
    )
    script.structural_report = run_structural(script, effective_brief, config)
    return script


def _text_segment(planned: PlannedSegment, body: str) -> Segment:
    return Segment(
        order_index=planned.order_index,
        agenda_item_id=None,
        role=planned.role,
        title=planned.title,
        kind=planned.kind,
        allocated_min=planned.allocated_min,
        word_budget=planned.word_budget,
        body=body,
        concepts_introduced=planned.concepts_introduced,
        concepts_assumed=planned.concepts_assumed,
    )


def _generate_single_call(
    brief_in: BriefIn,
    config: ValidationConfig,
    llm: LLMClient,
    *,
    model: str,
    temperature: float,
    brief_id: str,
    directives: list[dict] | None,
) -> Script:
    """Fastest path: the whole script in ONE LLM call (no concept call, no per-segment calls).

    The deterministic plan still fixes timing/ratio/kinds, so faithfulness holds by construction.
    """
    plan = build_plan(
        brief_in,
        config,
        llm,
        model=model,
        temperature=temperature,
        brief_id=brief_id,
        directives=directives,
        use_llm_concepts=False,
    )
    effective_brief, _, _ = apply_directives(brief_in, directives)

    opening_planned = next(p for p in plan.segments if p.role == "opening")
    closing_planned = next(p for p in plan.segments if p.role == "closing")
    agenda_planned = [p for p in plan.segments if p.role == "agenda"]

    system, user = whole_script_prompt(effective_brief, agenda_planned)
    data: dict = {}
    try:
        raw = llm.complete(
            system=system,
            messages=[{"role": "user", "content": user}],
            model=model,
            temperature=temperature,
            max_tokens=8000,  # whole script in one call — headroom so it doesn't truncate mid-JSON
        )
        data = extract_json(raw)
    except Exception:
        data = {}

    seg_by_index: dict[int, dict] = {}
    for i, item in enumerate(data.get("segments", []) if isinstance(data, dict) else []):
        if isinstance(item, dict):
            seg_by_index[int(item.get("index", i))] = item

    agenda_segments = [
        segment_from_data(planned, seg_by_index.get(i, {}))
        for i, planned in enumerate(agenda_planned)
    ]
    opening_seg = _text_segment(opening_planned, str(data.get("opening", "")))
    closing_seg = _text_segment(closing_planned, str(data.get("closing", "")))

    segments = sorted([opening_seg, *agenda_segments, closing_seg], key=lambda s: s.order_index)
    script = Script(
        brief_id=brief_id,
        model=model,
        prompt_version=PROMPT_VERSION,
        opening=opening_seg.body,
        closing=closing_seg.body,
        segments=segments,
        annotations=plan.annotations,
    )
    script.structural_report = run_structural(script, effective_brief, config)
    return script


def planned_from_segment(segment: Segment) -> PlannedSegment:
    """Reconstruct the frozen plan slot from a stored segment (spec 002 FR-104)."""
    return PlannedSegment(
        order_index=segment.order_index,
        agenda_item_id=segment.agenda_item_id,
        role=segment.role,
        title=segment.title,
        kind=segment.kind,
        allocated_min=segment.allocated_min,
        word_budget=segment.word_budget,
        concepts_introduced=segment.concepts_introduced,
        concepts_assumed=segment.concepts_assumed,
    )


def regenerate_segment(
    brief_in: BriefIn,
    segments: list[Segment],
    target_order_index: int,
    llm: LLMClient,
    *,
    model: str,
    temperature: float,
    instruction: str | None = None,
    self_refine: bool = True,
) -> Segment:
    """Regenerate a single segment against its frozen plan slot (spec 002 FR-211).

    ``segments`` is the current ordered list; neighbors are read from it. Totals and other segments
    are untouched because the plan slot (minutes/kind/concepts) is preserved.
    """
    ordered = sorted(segments, key=lambda s: s.order_index)
    pos = next(i for i, s in enumerate(ordered) if s.order_index == target_order_index)
    planned = planned_from_segment(ordered[pos])
    prev_title = ordered[pos - 1].title if pos > 0 else None
    next_title = ordered[pos + 1].title if pos < len(ordered) - 1 else None

    new_segment = write_segment(
        brief_in,
        planned,
        prev_title,
        next_title,
        llm,
        model=model,
        temperature=temperature,
        self_refine=self_refine,
        instruction=instruction,
    )
    new_segment.version = ordered[pos].version + 1
    return new_segment
