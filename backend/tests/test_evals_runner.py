"""Eval runner integration test over the sample datasets (fake LLM)."""

from __future__ import annotations

from app.evals import runner


def test_runner_over_sample_datasets(fake_llm):  # AC-301/304/306
    named = runner.load_briefs(runner.DATASETS / "briefs")
    golden = runner.load_golden(runner.DATASETS / "golden")
    labels = runner.load_labels(runner.DATASETS / "labels" / "calibration.json")

    report = runner.run_evals(named, fake_llm, golden=golden, labels=labels)

    assert report["summary"]["total_briefs"] == 3
    assert report["summary"]["all_go"] is True  # fake judge scores 4.5 -> passes the gate

    # Beginner/advanced adaptivity delta present (AC-306 tie-in).
    assert report["adaptivity"] is not None
    assert set(report["adaptivity"]["deltas"]) == {
        "reading_level",
        "assumed_knowledge",
        "code_depth",
    }

    # Calibration computed against the 3 human labels.
    assert report["calibration"]["n"] == 3

    # Pairwise present + position-bias controlled for the brief that has a golden.
    idx = next(b for b in report["briefs"] if b["name"] == "indexing_beginner")
    assert idx["pairwise"] is not None
    assert idx["pairwise"]["order_consistent"] is True


def test_runner_baseline_deltas(fake_llm):  # FR-331
    named = runner.load_briefs(runner.DATASETS / "briefs")
    first = runner.run_evals(named, fake_llm)
    second = runner.run_evals(named, fake_llm, baseline=first)
    assert "deltas_vs_baseline" in second
    assert len(second["deltas_vs_baseline"]) == 3
    assert all(d["judge_overall_delta"] == 0.0 for d in second["deltas_vs_baseline"])
