"""Go/no-go gate (spec 004 FR-330, Decision Q9).

A draft is good enough to send to an instructor only if ALL structural checks pass AND the judge
overall meets the threshold AND no single dimension falls below the floor.
"""

from __future__ import annotations

from app.config import EvalConfig
from app.evals.judge import JudgeResult


def evaluate_gate(structural_report: dict, judge: JudgeResult, config: EvalConfig) -> dict:
    structural_pass = bool(structural_report.get("all_pass"))
    min_dimension = min(judge.scores.values()) if judge.scores else 0.0

    reasons: list[str] = []
    if not structural_pass:
        reasons.append("structural checks failed")
    if judge.overall < config.overall_threshold:
        reasons.append(
            f"judge overall {judge.overall} < threshold {config.overall_threshold}"
        )
    if min_dimension < config.dimension_floor:
        reasons.append(
            f"weakest dimension {min_dimension} < floor {config.dimension_floor}"
        )

    return {
        "go": not reasons,
        "reasons": reasons,
        "structural_pass": structural_pass,
        "judge_overall": judge.overall,
        "min_dimension": min_dimension,
    }
