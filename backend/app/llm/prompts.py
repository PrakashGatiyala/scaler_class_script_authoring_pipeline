"""Versioned prompt templates for the generation pipeline (Feature 002).

Every prompt returns ``(system, user)`` strings. ``PROMPT_VERSION`` is stamped onto each Script so
edits/regenerations are attributable (Feature 003) and prompt changes are traceable in evals
(Feature 004). Level conditioning (Article III) is applied via ``audience_guidance``.
"""

from __future__ import annotations

from app.schemas.brief import BriefIn
from app.schemas.script import PlannedSegment

PROMPT_VERSION = "v1"

_JSON_ONLY = "Respond with ONLY a single valid JSON object, no prose, no markdown fences."


def audience_guidance(beginner_pct: int, advanced_pct: int) -> str:
    if beginner_pct >= 65:
        return (
            "Audience is mostly BEGINNERS. Scaffold heavily: define terms before using them, use "
            "concrete analogies, take small steps, avoid unexplained jargon, and keep code short "
            "and thoroughly commented."
        )
    if advanced_pct >= 65:
        return (
            "Audience is mostly ADVANCED. Be dense and fast: assume fundamentals, skip basic "
            "definitions, go deep into mechanisms, trade-offs and edge cases, and use idiomatic, "
            "non-trivial code."
        )
    return (
        "Audience is MIXED. Layer the delivery: a clear baseline for beginners plus depth and "
        "asides for advanced learners so neither group is bored or lost."
    )


def plan_concepts_prompt(brief: BriefIn) -> tuple[str, str]:
    system = (
        "You are a senior curriculum designer. For each agenda item, list the key concepts that "
        "item introduces. Be concise; use short concept names. " + _JSON_ONLY
    )
    items = "\n".join(f"- id={i.id}: {i.title}" for i in brief.agenda)
    prior = ", ".join(brief.prior_topics or []) or "(none)"
    user = (
        f"Topic: {brief.topic}\n"
        f"Already-covered (assume known, do not list as newly introduced): {prior}\n"
        f"Agenda items:\n{items}\n\n"
        'Return JSON: {"concepts": {"<item_id>": ["concept", ...], ...}}'
    )
    return system, user


def segment_prompt(
    brief: BriefIn,
    planned: PlannedSegment,
    prev_title: str | None,
    next_title: str | None,
    instruction: str | None = None,
    *,
    word_target: int | None = None,
) -> tuple[str, str]:
    system = (
        "You are a strong instructor writing the running script for one segment of a live class. "
        "Write what you will SAY and DO, not a summary. Introduce concepts before using them, use "
        "worked examples, and keep pacing realistic for the time budget. "
        + audience_guidance(brief.beginner_pct, brief.advanced_pct)
        + " "
        + _JSON_ONLY
    )
    assumed = ", ".join(planned.concepts_assumed) or "(none)"
    introduce = ", ".join(planned.concepts_introduced) or "(instructor's judgement)"
    wants_code = planned.kind in ("code", "mixed")
    instruction_line = (
        f"\nInstructor's revision instruction (apply it): {instruction}\n" if instruction else ""
    )
    words = word_target or planned.word_budget
    user = (
        f"Class topic: {brief.topic}\n"
        f"Segment title: {planned.title}\n"
        f"Segment kind: {planned.kind} (content=explanation, code=live coding, mixed=both)\n"
        f"Time budget: {planned.allocated_min} min (~{words} spoken words)\n"
        f"Concepts to INTRODUCE here: {introduce}\n"
        f"Assume ALREADY KNOWN (callback allowed, never re-teach): {assumed}\n"
        f"Previous segment: {prev_title or '(start of class)'}\n"
        f"Next segment: {next_title or '(end of class)'}\n"
        + instruction_line
        + "\nReturn JSON with keys:\n"
        '{"body": "the narrative/talking points as markdown", '
        '"code_blocks": [{"language": "...", "code": "...", "walkthrough": ["step", ...]}], '
        '"checkpoints": [{"kind": "question|exercise", "prompt": "...", "answer": "..."}], '
        '"transition_out": "one or two sentences bridging to the next segment", '
        '"rationale": "1-2 sentences: why this depth/example for this audience"}\n'
        + ("Include at least one meaningful code_block.\n" if wants_code else "code_blocks may be empty.\n")
        + "Include at least one checkpoint."
    )
    return system, user


def refine_prompt(
    brief: BriefIn, planned: PlannedSegment, draft_json: str, *, word_target: int | None = None
) -> tuple[str, str]:
    system = (
        "You are a meticulous teaching editor. Improve the given segment draft so it reads as if a "
        "capable human instructor wrote it. Judge it on: coverage of the intended concepts, "
        "level-appropriateness for the audience, pedagogical flow (introduce-before-use), tone, "
        "factual accuracy, and pacing against the time budget. Fix weaknesses; keep what works. "
        + audience_guidance(brief.beginner_pct, brief.advanced_pct)
        + " Return the improved segment in the SAME JSON schema. "
        + _JSON_ONLY
    )
    user = (
        f"Segment title: {planned.title} | kind: {planned.kind} | "
        f"budget: {planned.allocated_min} min (~{word_target or planned.word_budget} words)\n"
        f"Draft to improve:\n{draft_json}"
    )
    return system, user


def opening_prompt(brief: BriefIn, segment_titles: list[str]) -> tuple[str, str]:
    system = (
        "You are an instructor opening a live class. Write a short hook and a one-line framing of "
        "what the session delivers. "
        + audience_guidance(brief.beginner_pct, brief.advanced_pct)
        + " "
        + _JSON_ONLY
    )
    agenda = "; ".join(segment_titles)
    user = (
        f"Topic: {brief.topic}\nAgenda: {agenda}\n\n"
        'Return JSON: {"opening": "the hook + one-line framing as markdown"}'
    )
    return system, user


def closing_prompt(brief: BriefIn, segment_titles: list[str]) -> tuple[str, str]:
    system = (
        "You are an instructor closing a live class. Write a concise recap of what was covered and "
        "a pointer to what comes next. " + _JSON_ONLY
    )
    agenda = "; ".join(segment_titles)
    user = (
        f"Topic: {brief.topic}\nCovered: {agenda}\n\n"
        'Return JSON: {"closing": "recap + what-comes-next as markdown"}'
    )
    return system, user


def whole_script_prompt(brief: BriefIn, agenda: list[PlannedSegment]) -> tuple[str, str]:
    """One-shot prompt that writes the entire script (opening + all segments + closing) in a
    SINGLE pass. Used by fast/interactive single-call generation."""
    system = (
        "You are a strong instructor writing a COMPLETE running class script in a SINGLE pass. "
        "For each segment write what you will SAY and DO (not a summary), introduce concepts before "
        "using them. Keep each segment to 3-6 sentences plus optional short code (<=10 lines), and "
        "ALWAYS finish the whole JSON (opening, every segment, closing) rather than writing at length. "
        + audience_guidance(brief.beginner_pct, brief.advanced_pct)
        + " "
        + _JSON_ONLY
    )
    items = "\n".join(
        f"- index={i}: {p.title} [{p.kind}, {p.allocated_min} min, ~{p.word_budget} words]"
        for i, p in enumerate(agenda)
    )
    prior = ", ".join(brief.prior_topics or []) or "(none)"
    user = (
        f"Class topic: {brief.topic}\n"
        f"Audience: {brief.beginner_pct}% beginner / {brief.advanced_pct}% advanced\n"
        f"Already covered (assume known, never re-teach): {prior}\n"
        f"Segments to write, in order:\n{items}\n\n"
        "Return JSON:\n"
        '{"opening": "hook + one-line framing", '
        '"closing": "recap + what-comes-next", '
        '"segments": [{"index": <int matching above>, "body": "narrative/talking points", '
        '"code_blocks": [{"language": "...", "code": "...", "walkthrough": ["step", ...]}], '
        '"checkpoints": [{"kind": "question|exercise", "prompt": "...", "answer": "..."}], '
        '"transition_out": "bridge to next segment", "rationale": "1 sentence: why this depth"}]}\n'
        "Add a code_block only for code/mixed segments; include at least one checkpoint in the class."
    )
    return system, user
