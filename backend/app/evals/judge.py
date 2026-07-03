"""LLM-as-judge with self-consistency (spec 004 FR-311/312, Decision Q8: N=3, temp 0).

Runs the fixed rubric N times, takes the median per dimension (robust to outliers), and reports an
equal-weight overall plus per-dimension justifications. The judge model is configurable and may
differ from the generation model (FR-314).
"""

from __future__ import annotations

from statistics import median

from pydantic import BaseModel, Field

from app.llm.client import LLMClient, extract_json
from app.evals.rendering import script_to_text
from app.evals.rubric import DIMENSIONS, judge_system, judge_user
from app.schemas.brief import BriefIn
from app.schemas.script import Script


class JudgeResult(BaseModel):
    scores: dict[str, float] = Field(default_factory=dict)
    justifications: dict[str, str] = Field(default_factory=dict)
    overall: float = 0.0
    samples: int = 0


def _clamp_score(value) -> float | None:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return max(1.0, min(5.0, v))


def judge_script(
    script: Script,
    brief: BriefIn,
    llm: LLMClient,
    *,
    model: str,
    temperature: float = 0.0,
    samples: int = 3,
) -> JudgeResult:
    system = judge_system()
    user = judge_user(script_to_text(script), brief)

    per_dim: dict[str, list[float]] = {d: [] for d in DIMENSIONS}
    justifications: dict[str, str] = {}
    ok_samples = 0

    for _ in range(max(1, samples)):
        try:
            raw = llm.complete(
                system=system,
                messages=[{"role": "user", "content": user}],
                model=model,
                temperature=temperature,
                max_tokens=1024,
            )
            data = extract_json(raw)
        except Exception:
            continue
        scores = data.get("scores", {}) if isinstance(data, dict) else {}
        got_any = False
        for dim in DIMENSIONS:
            score = _clamp_score(scores.get(dim))
            if score is not None:
                per_dim[dim].append(score)
                got_any = True
        if got_any:
            ok_samples += 1
        if not justifications:
            justifications = {
                d: str(v) for d, v in (data.get("justifications", {}) or {}).items()
            }

    medians = {d: (median(vals) if vals else 0.0) for d, vals in per_dim.items()}
    overall = round(sum(medians.values()) / len(DIMENSIONS), 3) if DIMENSIONS else 0.0
    return JudgeResult(
        scores={d: round(v, 3) for d, v in medians.items()},
        justifications=justifications,
        overall=overall,
        samples=ok_samples,
    )
