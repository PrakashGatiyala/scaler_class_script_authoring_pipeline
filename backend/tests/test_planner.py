"""Planner tests (deterministic math + fake-LLM concept extraction)."""

from __future__ import annotations

from app.config import ValidationConfig
from app.pipeline.planner import build_plan
from app.schemas.brief import AgendaItem, BriefIn

CFG = ValidationConfig()


def _brief(**over) -> BriefIn:
    base = dict(
        topic="Indexing in PostgreSQL",
        agenda=[AgendaItem(id=f"a{i}", title=f"Topic {i}") for i in range(4)],
        beginner_pct=70,
        advanced_pct=30,
        duration_min=90,
        content_pct=60,
        code_pct=40,
        instructor_name="Ada",
    )
    base.update(over)
    return BriefIn(**base)


def test_plan_totals_equal_duration(fake_llm):  # FR-102
    plan = build_plan(_brief(), CFG, fake_llm, model="m", temperature=0.0)
    assert sum(s.allocated_min for s in plan.segments) == 90


def test_plan_one_segment_per_item_plus_open_close(fake_llm):  # FR-104
    plan = build_plan(_brief(), CFG, fake_llm, model="m", temperature=0.0)
    roles = [s.role for s in plan.segments]
    assert roles[0] == "opening"
    assert roles[-1] == "closing"
    assert sum(1 for r in roles if r == "agenda") == 4


def test_plan_ratio_within_tolerance(fake_llm):  # FR-103
    plan = build_plan(_brief(code_pct=40, content_pct=60), CFG, fake_llm, model="m", temperature=0.0)
    total = sum(s.allocated_min for s in plan.segments)
    code = sum(s.allocated_min for s in plan.segments if s.kind in ("code", "mixed"))
    assert abs(code / total - 0.40) <= CFG.ratio_tolerance


def test_plan_prior_topics_never_introduced(fake_llm):  # FR-106
    # The fake introduces "a1-concept" for item a1; if it's prior, it must be dropped.
    plan = build_plan(
        _brief(prior_topics=["a1-concept"]), CFG, fake_llm, model="m", temperature=0.0
    )
    for seg in plan.segments:
        assert "a1-concept" not in seg.concepts_introduced


def test_plan_introduce_before_use(fake_llm):  # FR-106
    plan = build_plan(_brief(), CFG, fake_llm, model="m", temperature=0.0)
    introduced: set[str] = set()
    for seg in sorted(plan.segments, key=lambda s: s.order_index):
        assert set(seg.concepts_assumed) <= introduced
        introduced.update(seg.concepts_introduced)


def test_plan_honors_per_item_time_hint(fake_llm):  # FR-107
    agenda = [
        AgendaItem(id="a0", title="Big topic", time_hint_min=30),
        AgendaItem(id="a1", title="T1"),
        AgendaItem(id="a2", title="T2"),
    ]
    plan = build_plan(
        _brief(agenda=agenda, duration_min=90), CFG, fake_llm, model="m", temperature=0.0
    )
    seg = next(s for s in plan.segments if s.agenda_item_id == "a0")
    assert seg.allocated_min == 30


def test_directive_extend_duration_applied(fake_llm):  # FR-105
    agenda = [AgendaItem(id=f"a{i}", title=f"T{i}") for i in range(8)]
    plan = build_plan(
        _brief(agenda=agenda, duration_min=30),
        CFG,
        fake_llm,
        model="m",
        temperature=0.0,
        directives=[{"extend_duration_to": 80}],
    )
    assert plan.duration_min == 80
    assert sum(s.allocated_min for s in plan.segments) == 80


def test_directive_cap_agenda_applied(fake_llm):  # FR-105
    agenda = [AgendaItem(id=f"a{i}", title=f"T{i}") for i in range(10)]
    plan = build_plan(
        _brief(agenda=agenda, duration_min=30),
        CFG,
        fake_llm,
        model="m",
        temperature=0.0,
        directives=[{"cap_agenda_to": 4}],
    )
    assert sum(1 for s in plan.segments if s.role == "agenda") == 4
