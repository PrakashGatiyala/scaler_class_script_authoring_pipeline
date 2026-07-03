"""LLM-as-judge rubric (spec 004 FR-310). Explicit dimensions, anchors, and prompt.

The rubric text is fixed (a reliability guard). The judge system prompt contains the phrase
"strict grader" so the test fake can recognise it.
"""

from __future__ import annotations

from app.schemas.brief import BriefIn

DIMENSIONS = [
    "coverage",
    "level_appropriateness",
    "pedagogical_flow",
    "tone",
    "factual_accuracy",
    "pacing",
]

ANCHORS = {
    "coverage": "1 = agenda items missing or shallow; 5 = every item covered at appropriate depth.",
    "level_appropriateness": "1 = wrong level (too basic/advanced); 5 = depth, vocabulary and code match the audience split.",
    "pedagogical_flow": "1 = concepts used before introduced / disjointed; 5 = builds logically and reinforces.",
    "tone": "1 = robotic or generic LLM tone; 5 = reads like a capable human instructor.",
    "factual_accuracy": "1 = notable errors; 5 = technically correct throughout.",
    "pacing": "1 = time budget ignored; 5 = realistic pacing for the stated minutes.",
}


def judge_system() -> str:
    lines = [
        "You are a strict grader of live-class teaching scripts. Score each dimension 1-5 using the "
        "anchors. Be calibrated and critical; reserve 5 for genuinely excellent work.",
        "",
        "Dimensions and anchors:",
    ]
    lines += [f"- {dim}: {ANCHORS[dim]}" for dim in DIMENSIONS]
    lines.append("")
    lines.append(
        'Respond with ONLY JSON: {"scores": {"<dim>": <1-5>, ...}, '
        '"justifications": {"<dim>": "<one sentence>", ...}}'
    )
    return "\n".join(lines)


def judge_user(script_text: str, brief: BriefIn) -> str:
    agenda = "; ".join(i.title for i in brief.agenda)
    prior = ", ".join(brief.prior_topics or []) or "(none)"
    return (
        f"Class topic: {brief.topic}\n"
        f"Audience: {brief.beginner_pct}% beginner / {brief.advanced_pct}% advanced\n"
        f"Duration: {brief.duration_min} min | content/code: {brief.content_pct}/{brief.code_pct}\n"
        f"Agenda: {agenda}\n"
        f"Already covered (should not be re-taught): {prior}\n\n"
        f"SCRIPT:\n{script_text}"
    )
