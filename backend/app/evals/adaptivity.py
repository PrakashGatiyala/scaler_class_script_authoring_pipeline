"""Level-adaptivity metric (spec 004 plan §7; ties Feature 002 AC-104).

Objective, model-free deltas between the same brief at two audience splits. Advanced should read
denser (longer sentences), assume more prior knowledge, and have deeper code than beginner.
"""

from __future__ import annotations

import re

from app.schemas.script import Script


def _agenda(script: Script):
    return [s for s in script.segments if s.role == "agenda"]


def _reading_level(script: Script) -> float:
    text = " ".join(s.body for s in script.segments)
    sentences = [s for s in re.split(r"[.!?]+", text) if s.strip()]
    words = text.split()
    return round(len(words) / max(1, len(sentences)), 2)


def _assumed_knowledge(script: Script) -> float:
    agenda = _agenda(script)
    return round(sum(len(s.concepts_assumed) for s in agenda) / max(1, len(agenda)), 2)


def _code_depth(script: Script) -> float:
    code_segs = [s for s in script.segments if s.kind in ("code", "mixed")]
    if not code_segs:
        return 0.0
    total_lines = sum(len(cb.code.splitlines()) for s in code_segs for cb in s.code_blocks)
    return round(total_lines / len(code_segs), 2)


def _metrics(script: Script) -> dict:
    return {
        "reading_level": _reading_level(script),
        "assumed_knowledge": _assumed_knowledge(script),
        "code_depth": _code_depth(script),
    }


def adaptivity_delta(beginner: Script, advanced: Script) -> dict:
    b, a = _metrics(beginner), _metrics(advanced)
    deltas = {k: round(a[k] - b[k], 2) for k in b}
    return {
        "beginner": b,
        "advanced": a,
        "deltas": deltas,
        # Advanced should be at least as dense/deep as beginner on every axis.
        "advanced_is_deeper_or_equal": all(v >= 0 for v in deltas.values()),
    }
