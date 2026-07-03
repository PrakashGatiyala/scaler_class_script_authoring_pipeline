"""Deterministic structural checks (Feature 004 core; used inline by Feature 002 FR-140).

Pure code, no model. Operates on the typed ``Script`` + ``BriefIn`` so faithfulness is arithmetic
on structured fields, not NLP on prose: coverage, timing, ratio, no-reteach, and introduce-before-
use ordering. Returns a JSON-able report with an ``all_pass`` flag.
"""

from __future__ import annotations

from app.config import ValidationConfig
from app.schemas.brief import BriefIn
from app.schemas.script import Script


def _lower_set(values) -> set[str]:
    return {v.strip().lower() for v in values if isinstance(v, str) and v.strip()}


def run_structural(script: Script, brief: BriefIn, config: ValidationConfig) -> dict:
    checks: dict[str, dict] = {}

    agenda_ids = [i.id for i in brief.agenda]
    agenda_segments = [s for s in script.segments if s.role == "agenda"]
    covered = [s.agenda_item_id for s in agenda_segments]
    missing = sorted(set(agenda_ids) - set(covered))
    # Exactly one agenda segment per agenda item (1:1, Decision Q3).
    checks["coverage"] = {
        "pass": not missing and len(agenda_segments) == len(agenda_ids),
        "missing": missing,
        "agenda_segments": len(agenda_segments),
        "agenda_items": len(agenda_ids),
    }

    checks["opening_closing"] = {
        "pass": any(s.role == "opening" for s in script.segments)
        and any(s.role == "closing" for s in script.segments),
    }

    total = sum(s.allocated_min for s in script.segments)
    tol_min = config.duration_tolerance_pct / 100 * brief.duration_min
    checks["timing"] = {
        "pass": abs(total - brief.duration_min) <= tol_min,
        "total_min": total,
        "duration_min": brief.duration_min,
        "tolerance_min": round(tol_min, 2),
    }

    code_minutes = sum(s.allocated_min for s in script.segments if s.kind in ("code", "mixed"))
    code_ratio = (code_minutes / total) if total else 0.0
    target_ratio = brief.code_pct / 100
    checks["ratio"] = {
        "pass": abs(code_ratio - target_ratio) <= config.ratio_tolerance,
        "code_ratio": round(code_ratio, 3),
        "target": round(target_ratio, 3),
        "tolerance": config.ratio_tolerance,
    }

    prior = _lower_set(brief.prior_topics or [])
    reintroduced = sorted(
        {
            c
            for s in script.segments
            for c in s.concepts_introduced
            if c.strip().lower() in prior
        }
    )
    checks["no_reteach"] = {"pass": not reintroduced, "reintroduced": reintroduced}

    introduced_so_far = set(prior)
    violations: list[dict] = []
    for seg in sorted(script.segments, key=lambda s: s.order_index):
        for concept in seg.concepts_assumed:
            key = concept.strip().lower()
            if key not in introduced_so_far:
                violations.append({"segment": seg.title, "concept": concept})
        introduced_so_far.update(_lower_set(seg.concepts_introduced))
    checks["ordering"] = {"pass": not violations, "violations": violations}

    all_pass = all(c.get("pass") for c in checks.values())
    return {"all_pass": all_pass, "checks": checks}
