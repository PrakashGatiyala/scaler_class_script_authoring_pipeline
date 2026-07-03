"""Generator (Feature 002): write one segment, then a bounded self-refine pass.

Each planned segment is drafted by the LLM (conditioned on the audience split) and then improved by
a single critique-and-revise pass (spec 002 FR-114, Decision Q5). The pass is bounded to one
iteration to cap cost/latency.
"""

from __future__ import annotations

import json

from app.llm.client import LLMClient, extract_json
from app.llm.prompts import refine_prompt, segment_prompt
from app.schemas.brief import BriefIn
from app.schemas.script import Checkpoint, CodeBlock, PlannedSegment, Segment


def _code_blocks(data: dict) -> list[CodeBlock]:
    blocks = []
    for cb in data.get("code_blocks") or []:
        if not isinstance(cb, dict):
            continue
        blocks.append(
            CodeBlock(
                language=str(cb.get("language", "")),
                code=str(cb.get("code", "")),
                walkthrough=[str(s) for s in (cb.get("walkthrough") or [])],
            )
        )
    return blocks


def _checkpoints(data: dict) -> list[Checkpoint]:
    checks = []
    for c in data.get("checkpoints") or []:
        if not isinstance(c, dict):
            continue
        answer = c.get("answer")
        checks.append(
            Checkpoint(
                kind=str(c.get("kind", "question")),
                prompt=str(c.get("prompt", "")),
                answer=str(answer) if answer is not None else None,
            )
        )
    return checks


def segment_from_data(planned: PlannedSegment, data: dict) -> Segment:
    return Segment(
        order_index=planned.order_index,
        agenda_item_id=planned.agenda_item_id,
        role=planned.role,
        title=planned.title,
        kind=planned.kind,
        allocated_min=planned.allocated_min,
        word_budget=planned.word_budget,
        body=str(data.get("body", "")),
        code_blocks=_code_blocks(data),
        checkpoints=_checkpoints(data),
        transition_out=str(data.get("transition_out", "")),
        rationale=str(data.get("rationale", "")),
        concepts_introduced=planned.concepts_introduced,
        concepts_assumed=planned.concepts_assumed,
    )


def _generate_segment_json(
    llm: LLMClient, system: str, user: str, *, model: str, temperature: float
) -> dict:
    """Generate + parse a segment JSON, retrying with a strict-JSON nudge, then falling back to
    treating the raw text as the body so a single messy response never crashes the pipeline."""
    attempts = [
        system,
        system + " CRITICAL: output MUST be strictly valid JSON — escape every newline as \\n and "
        'every double-quote inside a string as \\".',
    ]
    last_raw = ""
    for sys_prompt in attempts:
        last_raw = llm.complete(
            system=sys_prompt,
            messages=[{"role": "user", "content": user}],
            model=model,
            temperature=temperature,
            max_tokens=4096,
        )
        try:
            return extract_json(last_raw)
        except Exception:
            continue
    return {
        "body": last_raw.strip()[:4000],
        "code_blocks": [],
        "checkpoints": [],
        "transition_out": "",
        "rationale": "",
    }


def write_segment(
    brief: BriefIn,
    planned: PlannedSegment,
    prev_title: str | None,
    next_title: str | None,
    llm: LLMClient,
    *,
    model: str,
    temperature: float,
    self_refine: bool = True,
    instruction: str | None = None,
) -> Segment:
    system, user = segment_prompt(brief, planned, prev_title, next_title, instruction)
    data = _generate_segment_json(llm, system, user, model=model, temperature=temperature)

    if self_refine:
        rsystem, ruser = refine_prompt(brief, planned, json.dumps(data))
        try:
            refined_raw = llm.complete(
                system=rsystem,
                messages=[{"role": "user", "content": ruser}],
                model=model,
                temperature=temperature,
                max_tokens=4096,
            )
            data = extract_json(refined_raw)
        except Exception:
            pass  # keep the draft if the refine pass fails to produce valid JSON

    return segment_from_data(planned, data)
