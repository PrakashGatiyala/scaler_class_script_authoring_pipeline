"""Feature 001 validator tests (TDD — written before the implementation).

Covers acceptance criteria AC-001…AC-008 from specs/001-instructor-brief/spec.md.
"""

from __future__ import annotations

from app.config import ValidationConfig
from app.pipeline.validator import validate_brief
from app.schemas.brief import AgendaItem, BriefIn


def make_brief(
    *,
    n_items: int = 3,
    duration_min: int = 90,
    beginner_pct: int = 70,
    advanced_pct: int = 30,
    content_pct: int = 60,
    code_pct: int = 40,
    prior_topics: list[str] | None = None,
    agenda: list[AgendaItem] | None = None,
    topic: str = "Indexing in PostgreSQL",
    instructor_name: str = "Ada L.",
) -> BriefIn:
    if agenda is None:
        agenda = [AgendaItem(id=f"a{i}", title=f"Topic {i}") for i in range(n_items)]
    return BriefIn(
        topic=topic,
        agenda=agenda,
        beginner_pct=beginner_pct,
        advanced_pct=advanced_pct,
        duration_min=duration_min,
        content_pct=content_pct,
        code_pct=code_pct,
        prior_topics=prior_topics,
        instructor_name=instructor_name,
    )


CFG = ValidationConfig()


# ── Tier 1 hard errors ────────────────────────────────────────────────────────
def test_valid_feasible_brief_is_ok():
    # 3 items in 90 min is comfortably feasible.
    report = validate_brief(make_brief(n_items=3, duration_min=90), CFG)
    assert report.ok is True
    assert report.errors == []
    assert report.computed.feasible is True


def test_empty_agenda_is_hard_error():  # AC-001
    report = validate_brief(make_brief(agenda=[]), CFG)
    assert report.ok is False
    assert any("agenda" in e.lower() for e in report.errors)


def test_empty_topic_is_hard_error():
    report = validate_brief(make_brief(topic="   "), CFG)
    assert report.ok is False
    assert any("topic" in e.lower() for e in report.errors)


def test_non_positive_duration_is_hard_error():
    report = validate_brief(make_brief(duration_min=0), CFG)
    assert report.ok is False
    assert any("duration" in e.lower() for e in report.errors)


def test_percentage_out_of_range_is_hard_error():
    report = validate_brief(make_brief(beginner_pct=120, advanced_pct=-20), CFG)
    assert report.ok is False
    assert any("beginner_pct" in e for e in report.errors)


def test_split_not_summing_to_100_is_rejected():  # AC-002 (Decision Q6)
    report = validate_brief(make_brief(beginner_pct=60, advanced_pct=30), CFG)
    assert report.ok is False
    assert any("beginner_pct + advanced_pct" in e for e in report.errors)


def test_ratio_not_summing_to_100_is_rejected():  # Decision Q6
    report = validate_brief(make_brief(content_pct=60, code_pct=30), CFG)
    assert report.ok is False
    assert any("content_pct + code_pct" in e for e in report.errors)


# ── Per-item hints (FR-012 / Decision Q14) ────────────────────────────────────
def test_per_item_time_hints_over_budget_rejected():  # AC-008
    agenda = [AgendaItem(id=f"a{i}", title=f"T{i}", time_hint_min=20) for i in range(3)]
    report = validate_brief(make_brief(agenda=agenda, duration_min=30), CFG)
    assert report.ok is False
    assert any("hint" in e.lower() for e in report.errors)


def test_per_item_time_hints_within_budget_ok():
    agenda = [AgendaItem(id=f"a{i}", title=f"T{i}", time_hint_min=10) for i in range(3)]
    report = validate_brief(make_brief(agenda=agenda, duration_min=90), CFG)
    assert report.ok is True
    assert not any("hint" in e.lower() for e in report.errors)


# ── Tier 3 feasibility tensions ───────────────────────────────────────────────
def test_infeasible_duration_vs_agenda_surfaces_tension():  # AC-003
    report = validate_brief(make_brief(n_items=10, duration_min=30), CFG)
    assert report.ok is True  # no hard errors — this is a tension, not an error
    assert report.computed.feasible is False
    tension = next(t for t in report.tensions if t.id == "duration_vs_agenda")
    assert len(tension.options) >= 3
    assert all(isinstance(o.directive, dict) and o.directive for o in tension.options)
    assert any("extend_duration_to" in o.directive for o in tension.options)


def test_code_floor_tension_when_code_time_too_thin():
    # 5 items, high code share, tiny duration → code minutes per code segment below floor.
    report = validate_brief(
        make_brief(n_items=5, duration_min=30, content_pct=20, code_pct=80), CFG
    )
    assert any(t.id == "code_floor" for t in report.tensions)


def test_config_driven_feasibility_flip():  # AC-007
    brief = make_brief(n_items=8, duration_min=40, content_pct=100, code_pct=0)
    assert validate_brief(brief, CFG).computed.feasible is False
    loose = ValidationConfig(content_floor_min=2, code_floor_min=2, mixed_floor_min=2)
    assert validate_brief(brief, loose).computed.feasible is True


# ── Prior topics ──────────────────────────────────────────────────────────────
def test_missing_prior_topics_discloses_cold_start_assumption():  # AC-005
    report = validate_brief(make_brief(prior_topics=None), CFG)
    assert any("cold start" in a.message.lower() for a in report.assumptions)


def test_agenda_prior_overlap_surfaces_tension():  # AC-006
    agenda = [
        AgendaItem(id="a0", title="B-Tree basics"),
        AgendaItem(id="a1", title="Query planner"),
    ]
    report = validate_brief(
        make_brief(agenda=agenda, duration_min=90, prior_topics=["B-Tree basics"]), CFG
    )
    assert any(t.id == "agenda_prior_overlap" for t in report.tensions)
