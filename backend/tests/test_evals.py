"""Evaluation unit tests: judge, gate, pairwise, calibration, adaptivity."""

from __future__ import annotations

from app.config import EvalConfig
from app.evals.adaptivity import adaptivity_delta
from app.evals.calibration import agreement
from app.evals.gate import evaluate_gate
from app.evals.judge import JudgeResult, judge_script
from app.evals.pairwise import blind_pairwise
from app.evals.rubric import DIMENSIONS
from app.schemas.brief import AgendaItem, BriefIn
from app.schemas.script import CodeBlock, Script, Segment


def _brief() -> BriefIn:
    return BriefIn(
        topic="Indexing",
        agenda=[AgendaItem(id="a0", title="T0"), AgendaItem(id="a1", title="T1")],
        beginner_pct=70,
        advanced_pct=30,
        duration_min=90,
        content_pct=60,
        code_pct=40,
        instructor_name="Ada",
    )


def _script() -> Script:
    return Script(
        brief_id="b",
        model="m",
        prompt_version="v1",
        opening="Hook",
        closing="Recap",
        segments=[
            Segment(order_index=0, agenda_item_id=None, role="opening", title="Opening",
                    kind="content", allocated_min=4, word_budget=500, body="Welcome."),
            Segment(order_index=1, agenda_item_id="a0", role="agenda", title="T0",
                    kind="content", allocated_min=40, word_budget=5000, body="We explain. It matters."),
            Segment(order_index=2, agenda_item_id="a1", role="agenda", title="T1",
                    kind="code", allocated_min=43, word_budget=2700, body="Now we code.",
                    code_blocks=[CodeBlock(language="sql", code="SELECT 1;\nSELECT 2;")]),
            Segment(order_index=3, agenda_item_id=None, role="closing", title="Closing",
                    kind="content", allocated_min=3, word_budget=400, body="Recap."),
        ],
    )


def test_judge_scores_all_dimensions(fake_llm):  # FR-311/312
    res = judge_script(_script(), _brief(), fake_llm, model="j", temperature=0.0, samples=3)
    assert set(res.scores.keys()) == set(DIMENSIONS)
    assert res.overall == 4.5
    assert res.samples == 3


def test_gate_go_when_all_pass():  # FR-330
    judge = JudgeResult(scores={d: 4.5 for d in DIMENSIONS}, overall=4.5, samples=3)
    gate = evaluate_gate({"all_pass": True}, judge, EvalConfig())
    assert gate["go"] is True


def test_gate_no_go_on_weak_dimension():  # Q9 floor
    scores = {d: 4.7 for d in DIMENSIONS}
    scores["coverage"] = 3.0
    overall = round(sum(scores.values()) / len(scores), 3)
    gate = evaluate_gate({"all_pass": True}, JudgeResult(scores=scores, overall=overall), EvalConfig())
    assert gate["go"] is False
    assert any("floor" in r for r in gate["reasons"])


def test_gate_no_go_on_structural_failure():
    judge = JudgeResult(scores={d: 5.0 for d in DIMENSIONS}, overall=5.0, samples=3)
    gate = evaluate_gate({"all_pass": False}, judge, EvalConfig())
    assert gate["go"] is False


def test_pairwise_position_bias_controlled(fake_llm):  # AC-304
    result = blind_pairwise(
        "a generated draft with no marker",
        "<!-- GOLDEN --> a human-written reference",
        fake_llm,
        model="j",
    )
    assert result["order_consistent"] is True
    assert result["golden_win_rate"] == 1.0
    assert len(result["runs"]) == 2


def test_calibration_agreement():  # FR-313
    result = agreement([4.5, 4.0, 3.8], [4.2, 4.0, 3.8])
    assert result["n"] == 3
    assert result["mae"] is not None


def test_adaptivity_delta_reports_metrics():  # plan §7
    result = adaptivity_delta(_script(), _script())
    assert set(result["deltas"].keys()) == {"reading_level", "assumed_knowledge", "code_depth"}
    assert "advanced_is_deeper_or_equal" in result
