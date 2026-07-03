"""Generator (Feature 002): write one segment, then a bounded self-refine pass.

Each planned segment is drafted by the LLM (conditioned on the audience split) and then improved by
a single critique-and-revise pass (spec 002 FR-114, Decision Q5). The pass is bounded to one
iteration to cap cost/latency.
"""

from __future__ import annotations

import json

from app.llm.client import LLMClient, extract_json, salvage_body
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


# Cap the prose target for a single segment so its full JSON (body + code + checkpoints) fits in one
# model call; oversized segments otherwise truncate mid-JSON. The plan's timing/ratio are unaffected
# — only the per-segment prose density is bounded, and the reviewer can expand a segment if needed.
_MAX_GEN_WORDS = 2000


def _max_tokens_for(word_budget: int) -> int:
    """Size the output-token budget to the segment so large segments don't truncate mid-JSON.

    Budget ≈ 2.4 tokens/word of prose plus generous headroom for JSON structure, code blocks, and
    checkpoints (content segments about code carry many example blocks); floored at 6000 and capped
    at the 8192-token model output ceiling.
    """
    return max(6000, min(8192, int(word_budget * 2.4) + 2500))


def _generate_segment_json(
    llm: LLMClient, system: str, user: str, *, model: str, temperature: float, max_tokens: int
) -> dict:
    """Generate + parse a segment JSON. A parse failure retries with a strict-JSON nudge; a
    max-token truncation retries asking for a shorter, self-contained segment. Only after both
    attempts fail do we salvage the body — so one messy or over-long response never crashes the
    pipeline."""
    strict_nudge = (
        " CRITICAL: output MUST be strictly valid JSON — escape every newline as \\n and every "
        'double-quote inside a string as \\".'
    )
    truncated_nudge = (
        " Your previous answer was CUT OFF before the JSON closed. Regenerate a COMPLETE, valid "
        "JSON object that fits the limit: keep the body shorter, use AT MOST 3 concise code blocks "
        "with brief walkthroughs, and make sure every bracket and quote is closed."
    )
    last_raw = ""
    sys_prompt = system
    for _ in range(2):
        last_raw = llm.complete(
            system=sys_prompt,
            messages=[{"role": "user", "content": user}],
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        if getattr(llm, "last_stop_reason", None) == "max_tokens":
            sys_prompt = system + truncated_nudge  # over-long → ask for a shorter, complete segment
            continue
        try:
            return extract_json(last_raw)
        except Exception:
            sys_prompt = system + strict_nudge  # malformed JSON → demand strict escaping
            continue
    return salvage_body(last_raw)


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
    word_target = min(planned.word_budget, _MAX_GEN_WORDS)
    system, user = segment_prompt(
        brief, planned, prev_title, next_title, instruction, word_target=word_target
    )
    max_tokens = _max_tokens_for(planned.word_budget)
    data = _generate_segment_json(
        llm, system, user, model=model, temperature=temperature, max_tokens=max_tokens
    )

    if self_refine:
        rsystem, ruser = refine_prompt(brief, planned, json.dumps(data), word_target=word_target)
        try:
            refined_raw = llm.complete(
                system=rsystem,
                messages=[{"role": "user", "content": ruser}],
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            if getattr(llm, "last_stop_reason", None) != "max_tokens":
                data = extract_json(refined_raw)  # ignore a truncated refine; keep the draft
        except Exception:
            pass  # keep the draft if the refine pass fails to produce valid JSON

    return segment_from_data(planned, data)
