"""Blind pairwise preference vs a human golden script (spec 004 FR-320/321/322).

The closest proxy to the stated bar ("as close to human-authored as possible"). Runs BOTH orders
and averages to control position bias (AC-304). For the take-home the judge is the LLM, with a hook
to swap in real instructor judgments (Decision Q15).
"""

from __future__ import annotations

from app.llm.client import LLMClient, extract_json


def _pairwise_system() -> str:
    return (
        "You compare two class scripts blind and pick the one that reads more like it was written "
        "by a capable human instructor rather than a generic LLM."
    )


def _pairwise_user(text_a: str, text_b: str) -> str:
    return (
        f"Script A:\n{text_a}\n\n"
        f"Script B:\n{text_b}\n\n"
        'Which reads more like a capable human instructor wrote it? '
        'Reply with ONLY JSON {"winner": "A"} or {"winner": "B"}.'
    )


def _pairwise_once(
    text_a: str, text_b: str, llm: LLMClient, *, model: str, temperature: float
) -> str:
    try:
        raw = llm.complete(
            system=_pairwise_system(),
            messages=[{"role": "user", "content": _pairwise_user(text_a, text_b)}],
            model=model,
            temperature=temperature,
            max_tokens=64,
        )
        winner = str(extract_json(raw).get("winner", "A")).strip().upper()
    except Exception:
        winner = "A"
    return "B" if winner.startswith("B") else "A"


def blind_pairwise(
    generated_text: str,
    golden_text: str,
    llm: LLMClient,
    *,
    model: str,
    temperature: float = 0.0,
) -> dict:
    # Order 1: generated is A, golden is B.
    w1 = _pairwise_once(generated_text, golden_text, llm, model=model, temperature=temperature)
    golden_won_1 = w1 == "B"
    # Order 2: golden is A, generated is B.
    w2 = _pairwise_once(golden_text, generated_text, llm, model=model, temperature=temperature)
    golden_won_2 = w2 == "A"

    golden_wins = int(golden_won_1) + int(golden_won_2)
    return {
        "golden_win_rate": golden_wins / 2,
        "generated_win_rate": 1 - golden_wins / 2,
        "order_consistent": golden_won_1 == golden_won_2,
        "runs": [
            {"order": "generated_first", "winner": w1},
            {"order": "golden_first", "winner": w2},
        ],
    }
