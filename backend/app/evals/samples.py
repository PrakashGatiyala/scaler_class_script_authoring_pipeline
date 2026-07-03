"""Generate sample scripts for the dataset briefs and evaluate them (Deliverables §7.2/§7.3).

Runs each brief through the real pipeline ONCE, saves the script as JSON + human-readable Markdown,
then runs judge + gate + pairwise + adaptivity + calibration and writes report.json / summary.md to
the repo-level ``samples/`` directory.

    cd backend && . .venv/bin/activate && python -m app.evals.samples
"""

from __future__ import annotations

import json
from pathlib import Path

from app.config import get_eval_config, get_settings, get_validation_config
from app.evals import runner
from app.evals.adaptivity import adaptivity_delta
from app.evals.advisory import reteach_advisory
from app.evals.calibration import agreement
from app.evals.gate import evaluate_gate
from app.evals.judge import judge_script
from app.evals.pairwise import blind_pairwise
from app.evals.rendering import script_to_text
from app.llm.client import get_llm
from app.pipeline import orchestrator
from app.schemas.brief import BriefIn
from app.schemas.script import Script

OUT = Path(__file__).resolve().parents[3] / "samples"


def render_markdown(name: str, brief: BriefIn, script: Script) -> str:
    lines = [
        f"# Class script — {brief.topic}",
        "",
        f"*Audience {brief.beginner_pct}% beginner / {brief.advanced_pct}% advanced · "
        f"{brief.duration_min} min · content/code {brief.content_pct}/{brief.code_pct} · "
        f"brief: `{name}`*",
    ]
    sr = script.structural_report
    if sr:
        lines += ["", f"**Faithfulness self-check:** {'PASS' if sr.get('all_pass') else 'ISSUES'}"]
    if script.annotations:
        lines += ["", *[f"> ⚠ {a}" for a in script.annotations]]

    for s in sorted(script.segments, key=lambda x: x.order_index):
        lines += ["", f"## {s.title}  _({s.kind}, {s.allocated_min} min)_", "", s.body]
        for cb in s.code_blocks:
            lines += ["", f"```{cb.language}", cb.code, "```"]
            lines += [f"- {w}" for w in cb.walkthrough]
        for c in s.checkpoints:
            lines += ["", f"> **Checkpoint ({c.kind}):** {c.prompt}"]
            if c.answer:
                lines += [f">", f"> _Expected:_ {c.answer}"]
        if s.rationale:
            lines += ["", f"_Why this: {s.rationale}_"]
        if s.transition_out:
            lines += ["", f"→ {s.transition_out}"]
    return "\n".join(lines) + "\n"


def main() -> int:
    OUT.mkdir(exist_ok=True)
    settings = get_settings()
    vcfg = get_validation_config()
    ecfg = get_eval_config()
    llm = get_llm()

    named = runner.load_briefs(runner.DATASETS / "briefs")
    golden = runner.load_golden(runner.DATASETS / "golden")
    labels = runner.load_labels(runner.DATASETS / "labels" / "calibration.json")

    scripts: dict[str, Script] = {}
    brief_results: list[dict] = []
    any_no_go = False

    for name, brief in named:
        print(f"[generate] {name} …", flush=True)
        script = orchestrator.generate(
            brief,
            vcfg,
            llm,
            model=settings.generation_model,
            temperature=settings.generation_temperature,
            brief_id=name,
        )
        scripts[name] = script
        (OUT / f"{name}.script.json").write_text(script.model_dump_json(indent=2))
        (OUT / f"{name}.md").write_text(render_markdown(name, brief, script))

        print(f"[judge]    {name} …", flush=True)
        judge = judge_script(
            script,
            brief,
            llm,
            model=settings.judge_model,
            temperature=settings.judge_temperature,
            samples=ecfg.judge_samples,
        )
        gate = evaluate_gate(script.structural_report or {}, judge, ecfg)
        any_no_go = any_no_go or not gate["go"]

        pairwise = None
        if name in golden:
            print(f"[pairwise] {name} …", flush=True)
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
                "structural": script.structural_report,
                "judge": judge.model_dump(),
                "gate": gate,
                "reteach_advisory": reteach_advisory(script, brief),
                "pairwise": pairwise,
            }
        )

    adaptivity = None
    if "indexing_beginner" in scripts and "indexing_advanced" in scripts:
        adaptivity = adaptivity_delta(scripts["indexing_beginner"], scripts["indexing_advanced"])

    calibration = None
    if labels:
        jo, ho = [], []
        for r in brief_results:
            if r["name"] in labels:
                jo.append(r["judge"]["overall"])
                ho.append(labels[r["name"]])
        calibration = agreement(jo, ho)

    report = {
        "summary": {"total_briefs": len(brief_results), "all_go": not any_no_go},
        "briefs": brief_results,
        "adaptivity": adaptivity,
        "calibration": calibration,
    }
    (OUT / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    (OUT / "summary.md").write_text(runner.render_summary(report))
    print("\n" + runner.render_summary(report))
    print(f"\nWrote sample scripts + report to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
