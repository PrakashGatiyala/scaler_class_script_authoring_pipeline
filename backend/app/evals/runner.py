"""Eval runner (spec 004 FR-340/331). One command -> a full report + go/no-go gate.

Loads sample briefs, generates a script per brief, runs structural + judge + gate (+ pairwise vs a
golden stand-in when available), computes the beginner/advanced adaptivity delta and judge
calibration, and writes ``report.json`` + ``summary.md``. Exits non-zero if any draft is no-go
(CI-friendly). Deltas vs a baseline report are included when ``--baseline`` is given.

Usage:
    python -m app.evals.runner --out report.json
    python -m app.evals.runner --baseline prev_report.json --out report.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.config import get_eval_config, get_settings, get_validation_config
from app.evals.adaptivity import adaptivity_delta
from app.evals.advisory import reteach_advisory
from app.evals.calibration import agreement
from app.evals.gate import evaluate_gate
from app.evals.judge import judge_script
from app.evals.pairwise import blind_pairwise
from app.evals.rendering import script_to_text
from app.evals.structural import run_structural
from app.llm.client import LLMClient, get_llm
from app.pipeline import orchestrator
from app.schemas.brief import BriefIn

_HERE = Path(__file__).parent
DATASETS = _HERE / "datasets"


def load_briefs(briefs_dir: Path) -> list[tuple[str, BriefIn]]:
    out: list[tuple[str, BriefIn]] = []
    for path in sorted(briefs_dir.glob("*.json")):
        data = json.loads(path.read_text())
        out.append((path.stem, BriefIn(**data)))
    return out


def load_golden(golden_dir: Path) -> dict[str, str]:
    golden: dict[str, str] = {}
    if not golden_dir.exists():
        return golden
    for path in sorted(golden_dir.glob("*.json")):
        data = json.loads(path.read_text())
        if "match_brief" in data and "text" in data:
            golden[data["match_brief"]] = data["text"]
    return golden


def load_labels(labels_path: Path) -> dict[str, float]:
    if not labels_path.exists():
        return {}
    data = json.loads(labels_path.read_text())
    return {row["name"]: float(row["human_overall"]) for row in data.get("labels", [])}


def _deltas_vs_baseline(baseline: dict, current: dict) -> list[dict]:
    base = {b["name"]: b for b in baseline.get("briefs", [])}
    deltas = []
    for b in current["briefs"]:
        prev = base.get(b["name"])
        if prev:
            deltas.append(
                {
                    "name": b["name"],
                    "judge_overall_delta": round(
                        b["judge"]["overall"] - prev["judge"]["overall"], 3
                    ),
                    "go": b["gate"]["go"],
                    "was_go": prev["gate"]["go"],
                }
            )
    return deltas


def run_evals(
    named_briefs: list[tuple[str, BriefIn]],
    llm: LLMClient,
    *,
    settings=None,
    validation_config=None,
    eval_config=None,
    golden: dict[str, str] | None = None,
    labels: dict[str, float] | None = None,
    baseline: dict | None = None,
) -> dict:
    settings = settings or get_settings()
    validation_config = validation_config or get_validation_config()
    eval_config = eval_config or get_eval_config()
    golden = golden or {}
    labels = labels or {}

    scripts: dict[str, object] = {}
    brief_results: list[dict] = []
    any_no_go = False

    for name, brief in named_briefs:
        script = orchestrator.generate(
            brief,
            validation_config,
            llm,
            model=settings.generation_model,
            temperature=settings.generation_temperature,
            brief_id=name,
        )
        scripts[name] = script
        structural = script.structural_report or run_structural(script, brief, validation_config)
        judge = judge_script(
            script,
            brief,
            llm,
            model=settings.judge_model,
            temperature=settings.judge_temperature,
            samples=eval_config.judge_samples,
        )
        gate = evaluate_gate(structural, judge, eval_config)
        any_no_go = any_no_go or not gate["go"]

        pairwise = None
        if name in golden:
            pairwise = blind_pairwise(
                script_to_text(script),
                golden[name],
                llm,
                model=settings.judge_model,
                temperature=settings.judge_temperature,
            )

        brief_results.append(
            {
                "name": name,
                "structural": structural,
                "judge": judge.model_dump(),
                "gate": gate,
                "reteach_advisory": reteach_advisory(script, brief),
                "pairwise": pairwise,
            }
        )

    adaptivity = None
    if "indexing_beginner" in scripts and "indexing_advanced" in scripts:
        adaptivity = adaptivity_delta(
            scripts["indexing_beginner"], scripts["indexing_advanced"]
        )

    calibration = None
    if labels:
        judge_overalls, human_overalls = [], []
        for result in brief_results:
            if result["name"] in labels:
                judge_overalls.append(result["judge"]["overall"])
                human_overalls.append(labels[result["name"]])
        calibration = agreement(judge_overalls, human_overalls)

    report = {
        "summary": {"total_briefs": len(brief_results), "all_go": not any_no_go},
        "briefs": brief_results,
        "adaptivity": adaptivity,
        "calibration": calibration,
    }
    if baseline:
        report["deltas_vs_baseline"] = _deltas_vs_baseline(baseline, report)
    return report


def render_summary(report: dict) -> str:
    lines = ["# Eval summary", ""]
    s = report["summary"]
    lines.append(f"- Briefs: **{s['total_briefs']}** | All go: **{s['all_go']}**")
    lines.append("")
    lines.append("| Brief | Judge overall | Weakest dim | Gate | Generated win-rate |")
    lines.append("|---|---|---|---|---|")
    for b in report["briefs"]:
        pw = b["pairwise"]
        win = f"{pw['generated_win_rate']:.2f}" if pw else "—"
        lines.append(
            f"| {b['name']} | {b['judge']['overall']} | {b['gate']['min_dimension']} "
            f"| {'GO' if b['gate']['go'] else 'NO-GO'} | {win} |"
        )
    if report.get("adaptivity"):
        a = report["adaptivity"]
        lines += ["", f"**Level adaptivity (beginner→advanced)** deltas: {a['deltas']} "
                  f"(advanced deeper-or-equal: {a['advanced_is_deeper_or_equal']})"]
    if report.get("calibration"):
        lines += ["", f"**Judge calibration vs human labels:** {report['calibration']}"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the class-script eval harness.")
    parser.add_argument("--briefs", type=Path, default=DATASETS / "briefs")
    parser.add_argument("--golden", type=Path, default=DATASETS / "golden")
    parser.add_argument("--labels", type=Path, default=DATASETS / "labels" / "calibration.json")
    parser.add_argument("--baseline", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=Path("report.json"))
    args = parser.parse_args(argv)

    named = load_briefs(args.briefs)
    golden = load_golden(args.golden)
    labels = load_labels(args.labels)
    baseline = json.loads(args.baseline.read_text()) if args.baseline else None

    report = run_evals(named, get_llm(), golden=golden, labels=labels, baseline=baseline)

    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    args.out.with_suffix(".md").write_text(render_summary(report))
    print(render_summary(report))
    return 0 if report["summary"]["all_go"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
