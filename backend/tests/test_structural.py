"""Structural check tests (deterministic, no LLM)."""

from __future__ import annotations

from app.config import ValidationConfig
from app.evals.structural import run_structural
from app.schemas.brief import AgendaItem, BriefIn
from app.schemas.script import Script, Segment

CFG = ValidationConfig()


def _brief() -> BriefIn:
    return BriefIn(
        topic="Indexing",
        agenda=[AgendaItem(id="a0", title="T0"), AgendaItem(id="a1", title="T1")],
        beginner_pct=70,
        advanced_pct=30,
        duration_min=20,
        content_pct=100,
        code_pct=0,
        instructor_name="Ada",
    )


def _seg(order, role, kind, mins, agenda_id=None, introduced=None, assumed=None) -> Segment:
    return Segment(
        order_index=order,
        agenda_item_id=agenda_id,
        role=role,
        title=f"seg{order}",
        kind=kind,
        allocated_min=mins,
        word_budget=mins * 100,
        body=f"Prose body for segment {order}.",
        transition_out="Onward to the next part." if role == "agenda" else "",
        rationale="Chosen for this audience." if role == "agenda" else "",
        concepts_introduced=introduced or [],
        concepts_assumed=assumed or [],
    )


def _good_script() -> Script:
    # opening 4 + a0 7 + a1 6 + closing 3 = 20 == duration
    return Script(
        brief_id="b",
        model="m",
        prompt_version="v1",
        segments=[
            _seg(0, "opening", "content", 4),
            _seg(1, "agenda", "content", 7, agenda_id="a0", introduced=["idx"]),
            _seg(2, "agenda", "content", 6, agenda_id="a1", assumed=["idx"]),
            _seg(3, "closing", "content", 3, assumed=["idx"]),
        ],
    )


def test_well_formed_script_passes_all():
    report = run_structural(_good_script(), _brief(), CFG)
    assert report["all_pass"] is True


def test_timing_over_budget_fails():
    script = _good_script()
    script.segments[1].allocated_min = 60  # blow the budget
    report = run_structural(script, _brief(), CFG)
    assert report["all_pass"] is False
    assert report["checks"]["timing"]["pass"] is False


def test_missing_agenda_item_fails_coverage():
    script = _good_script()
    script.segments = [s for s in script.segments if s.agenda_item_id != "a1"]
    report = run_structural(script, _brief(), CFG)
    assert report["checks"]["coverage"]["pass"] is False
    assert "a1" in report["checks"]["coverage"]["missing"]


def test_reteaching_prior_topic_fails():
    brief = _brief()
    brief.prior_topics = ["idx"]
    report = run_structural(_good_script(), brief, CFG)
    assert report["checks"]["no_reteach"]["pass"] is False


def test_ordering_violation_detected():
    script = _good_script()
    # a0 now assumes a concept nobody introduced earlier.
    script.segments[1].concepts_assumed = ["never-introduced"]
    report = run_structural(script, _brief(), CFG)
    assert report["checks"]["ordering"]["pass"] is False


def test_raw_json_blob_body_fails_integrity():  # guards the leaked-JSON regression
    script = _good_script()
    script.segments[1].body = '{"body": "# Reading EXPLAIN Plans\\n\\nThink of a plan as directions'
    report = run_structural(script, _brief(), CFG)
    assert report["checks"]["body_integrity"]["pass"] is False
    assert report["all_pass"] is False


def test_empty_body_fails_integrity():
    script = _good_script()
    script.segments[2].body = "   "
    report = run_structural(script, _brief(), CFG)
    assert report["checks"]["body_integrity"]["pass"] is False


def test_truncated_salvaged_agenda_segment_fails_integrity():  # guards the truncation regression
    # A salvaged/truncated segment reads as clean prose but loses its trailing fields.
    script = _good_script()
    script.segments[1].transition_out = ""
    script.segments[1].rationale = ""
    report = run_structural(script, _brief(), CFG)
    assert report["checks"]["body_integrity"]["pass"] is False
    assert {"segment": "seg1", "reason": "incomplete_truncated"} in report["checks"][
        "body_integrity"
    ]["offenders"]
