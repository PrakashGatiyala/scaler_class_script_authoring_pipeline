"""Deterministic allocation tests (no LLM)."""

from __future__ import annotations

from app.pipeline.allocation import allocate_minutes, assign_kinds, word_budget
from app.schemas.brief import AgendaItem


def _items(n: int) -> list[AgendaItem]:
    return [AgendaItem(id=f"a{i}", title=f"T{i}") for i in range(n)]


def test_allocate_sums_to_usable_budget():
    agenda = _items(5)
    kinds = assign_kinds(agenda, code_pct=40)
    minutes = allocate_minutes(
        agenda, kinds, duration_min=90, code_pct=40, opening_min=4, closing_min=3
    )
    assert sum(minutes.values()) == 90 - 4 - 3


def test_allocate_hits_code_ratio_within_tolerance():
    agenda = _items(6)
    kinds = assign_kinds(agenda, code_pct=50)
    minutes = allocate_minutes(
        agenda, kinds, duration_min=100, code_pct=50, opening_min=4, closing_min=3
    )
    code_min = sum(minutes[i.id] for i in agenda if kinds[i.id] in ("code", "mixed"))
    assert abs(code_min / 100 - 0.5) <= 0.10


def test_per_item_time_hint_is_pinned():
    agenda = [
        AgendaItem(id="a0", title="T0", time_hint_min=20),
        AgendaItem(id="a1", title="T1"),
        AgendaItem(id="a2", title="T2"),
    ]
    kinds = assign_kinds(agenda, code_pct=0)
    minutes = allocate_minutes(
        agenda, kinds, duration_min=90, code_pct=0, opening_min=4, closing_min=3
    )
    assert minutes["a0"] == 20
    assert sum(minutes.values()) == 83


def test_explicit_content_code_pref_overrides_global():
    agenda = [
        AgendaItem(id="a0", title="T0", content_code_pref="code"),
        AgendaItem(id="a1", title="T1"),
    ]
    kinds = assign_kinds(agenda, code_pct=0)  # global says no code, but the item pref wins
    assert kinds["a0"] == "code"


def test_word_budget_scales_with_kind():
    # Content spends all minutes talking; code spends time typing -> fewer words.
    assert word_budget(10, "content", 130) > word_budget(10, "code", 130)
