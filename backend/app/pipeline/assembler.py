"""Assembler (Feature 002): render the opening hook and closing recap segments.

The agenda segments are written by the generator; the assembler renders the opening/closing
planned slots (spec 002 FR-120) into ``Segment`` objects so every time-consuming part of the class
is a segment and the timing sums to the requested duration.
"""

from __future__ import annotations

from app.llm.client import LLMClient, extract_json
from app.llm.prompts import closing_prompt, opening_prompt
from app.schemas.brief import BriefIn
from app.schemas.script import PlannedSegment, Segment


def _render(planned: PlannedSegment, body: str) -> Segment:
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


def render_opening(
    brief: BriefIn,
    planned: PlannedSegment,
    agenda_titles: list[str],
    llm: LLMClient,
    *,
    model: str,
    temperature: float,
) -> Segment:
    system, user = opening_prompt(brief, agenda_titles)
    body = ""
    try:
        raw = llm.complete(
            system=system,
            messages=[{"role": "user", "content": user}],
            model=model,
            temperature=temperature,
            max_tokens=1024,
        )
        body = str(extract_json(raw).get("opening", ""))
    except Exception:
        body = ""
    return _render(planned, body)


def render_closing(
    brief: BriefIn,
    planned: PlannedSegment,
    agenda_titles: list[str],
    llm: LLMClient,
    *,
    model: str,
    temperature: float,
) -> Segment:
    system, user = closing_prompt(brief, agenda_titles)
    body = ""
    try:
        raw = llm.complete(
            system=system,
            messages=[{"role": "user", "content": user}],
            model=model,
            temperature=temperature,
            max_tokens=1024,
        )
        body = str(extract_json(raw).get("closing", ""))
    except Exception:
        body = ""
    return _render(planned, body)
