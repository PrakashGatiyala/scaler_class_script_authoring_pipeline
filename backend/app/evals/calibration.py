"""Judge calibration against human labels (spec 004 FR-313).

Reports agreement (mean absolute error and Pearson correlation) between judge scores and a small
human-labelled set, so we know whether to trust the judge before relying on it.
"""

from __future__ import annotations

from math import sqrt


def _pearson(a: list[float], b: list[float]) -> float | None:
    n = len(a)
    if n < 2:
        return None
    mean_a = sum(a) / n
    mean_b = sum(b) / n
    cov = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b))
    var_a = sum((x - mean_a) ** 2 for x in a)
    var_b = sum((y - mean_b) ** 2 for y in b)
    if var_a == 0 or var_b == 0:
        return None
    return round(cov / sqrt(var_a * var_b), 3)


def agreement(judge_scores: list[float], human_scores: list[float]) -> dict:
    """Compare paired judge vs human overall scores."""
    n = min(len(judge_scores), len(human_scores))
    if n == 0:
        return {"n": 0, "mae": None, "pearson": None}
    js, hs = judge_scores[:n], human_scores[:n]
    mae = round(sum(abs(x - y) for x, y in zip(js, hs)) / n, 3)
    return {"n": n, "mae": mae, "pearson": _pearson(js, hs)}
