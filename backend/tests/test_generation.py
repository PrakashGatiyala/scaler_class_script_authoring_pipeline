"""Generator tests (fake LLM): segment shape + bounded self-refine."""

from __future__ import annotations

from app.config import ValidationConfig
from app.pipeline import orchestrator
from app.pipeline.generator import write_segment
from app.schemas.brief import AgendaItem, BriefIn
from app.schemas.script import PlannedSegment


def _brief() -> BriefIn:
    return BriefIn(
        topic="Indexing",
        agenda=[AgendaItem(id="a0", title="B-Trees")],
        beginner_pct=80,
        advanced_pct=20,
        duration_min=60,
        content_pct=50,
        code_pct=50,
        instructor_name="Ada",
    )


def _planned() -> PlannedSegment:
    return PlannedSegment(
        order_index=1,
        agenda_item_id="a0",
        role="agenda",
        title="B-Trees",
        kind="code",
        allocated_min=10,
        word_budget=650,
        concepts_introduced=["b-tree"],
        concepts_assumed=[],
    )


def test_write_segment_produces_full_shape(fake_llm):  # FR-110
    seg = write_segment(_brief(), _planned(), "Opening", "Closing", fake_llm, model="m", temperature=0.0)
    assert seg.body
    assert len(seg.checkpoints) >= 1
    assert seg.rationale
    assert seg.allocated_min == 10  # frozen from the plan slot


def test_self_refine_runs_once_by_default(fake_llm):  # FR-114
    write_segment(_brief(), _planned(), "Opening", "Closing", fake_llm, model="m", temperature=0.0)
    kinds = [c["kind"] for c in fake_llm.calls]
    assert kinds.count("segment") == 1
    assert kinds.count("refine") == 1


def test_self_refine_can_be_disabled(fake_llm):
    write_segment(
        _brief(), _planned(), "Opening", "Closing", fake_llm,
        model="m", temperature=0.0, self_refine=False,
    )
    kinds = [c["kind"] for c in fake_llm.calls]
    assert "refine" not in kinds


def test_single_call_generates_whole_script_in_one_call(fake_llm):  # fast mode
    brief = BriefIn(
        topic="Indexing",
        agenda=[AgendaItem(id=f"a{i}", title=f"Topic {i}") for i in range(4)],
        beginner_pct=70,
        advanced_pct=30,
        duration_min=90,
        content_pct=60,
        code_pct=40,
        instructor_name="Ada",
    )
    script = orchestrator.generate(
        brief, ValidationConfig(), fake_llm, model="m", temperature=0.0, single_call=True
    )
    assert sum(1 for s in script.segments if s.role == "agenda") == 4
    assert any(s.role == "opening" for s in script.segments)
    assert any(s.role == "closing" for s in script.segments)
    assert sum(s.allocated_min for s in script.segments) == 90  # plan still exact

    kinds = [c["kind"] for c in fake_llm.calls]
    assert kinds.count("whole_script") == 1
    assert "concepts" not in kinds  # concept extraction skipped
    assert "segment" not in kinds  # no per-segment calls
