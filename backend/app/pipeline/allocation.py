"""Deterministic time/ratio allocation for the planner (Feature 002).

Pure functions, no LLM. This is where faithfulness is guaranteed by construction: kinds are chosen
to hit the content/code ratio, per-item hints are pinned, and minutes are reconciled so the plan
sums exactly to the usable budget (spec 002 FR-102/103/107).
"""

from __future__ import annotations

from app.schemas.brief import AgendaItem

KINDS = ("content", "code", "mixed")

# Spoken-word density per minute varies by kind: code time is spent typing, not talking.
_CONTENT_FRACTION = {"content": 1.0, "mixed": 0.7, "code": 0.5}


def clamp_pct(value: int) -> int:
    return min(100, max(0, value))


def assign_kinds(agenda: list[AgendaItem], code_pct: int) -> dict[str, str]:
    """Assign content/code/mixed per item. Explicit ``content_code_pref`` wins; remaining code
    slots are distributed to hit the global ``code_pct`` share (spec 002 FR-103)."""
    n = len(agenda)
    if n == 0:
        return {}
    target_code = round(n * clamp_pct(code_pct) / 100)

    explicit: dict[str, str] = {}
    explicit_code = 0
    for item in agenda:
        pref = item.content_code_pref
        if pref in KINDS:
            explicit[item.id] = pref
            if pref in ("code", "mixed"):
                explicit_code += 1

    remaining_code = max(0, target_code - explicit_code)
    kinds: dict[str, str] = {}
    for item in agenda:
        if item.id in explicit:
            kinds[item.id] = explicit[item.id]
        elif remaining_code > 0:
            kinds[item.id] = "code"
            remaining_code -= 1
        else:
            kinds[item.id] = "content"
    return kinds


def word_budget(minutes: int, kind: str, words_per_minute: int) -> int:
    return int(round(minutes * words_per_minute * _CONTENT_FRACTION.get(kind, 1.0)))


def _distribute(minutes: dict[str, int], ids: list[str], budget: int) -> None:
    """Split ``budget`` as evenly as possible across ``ids`` (sums exactly to budget)."""
    if not ids:
        return
    budget = max(0, budget)
    base, leftover = divmod(budget, len(ids))
    for i in ids:
        minutes[i] = base
    for i in ids[:leftover]:
        minutes[i] += 1


def _reconcile(minutes: dict[str, int], item_ids: list[str], pinned: set[str], usable: int) -> None:
    """Adjust minutes so ``Σ minutes == usable`` exactly, keeping every segment ≥ 1 min.

    Adjustments prefer unpinned segments so per-item hints stay honored (spec 002 FR-107).
    """
    for i in item_ids:
        if minutes.get(i, 0) < 1:
            minutes[i] = 1

    pool = [i for i in item_ids if i not in pinned] or item_ids
    diff = usable - sum(minutes[i] for i in item_ids)

    order = sorted(pool, key=lambda i: -minutes[i])
    idx = 0
    guard = 0
    while diff != 0 and guard < 100_000:
        guard += 1
        target = order[idx % len(order)]
        idx += 1
        if diff > 0:
            minutes[target] += 1
            diff -= 1
        elif minutes[target] > 1:
            minutes[target] -= 1
            diff += 1


def allocate_minutes(
    agenda: list[AgendaItem],
    kinds: dict[str, str],
    *,
    duration_min: int,
    code_pct: int,
    opening_min: int,
    closing_min: int,
) -> dict[str, int]:
    """Return per-agenda-item minutes summing to the usable budget (spec 002 FR-102/103/107)."""
    if not agenda:
        return {}

    usable = duration_min - opening_min - closing_min
    pinned = {i.id: i.time_hint_min for i in agenda if i.time_hint_min}

    code_ids = [i.id for i in agenda if kinds[i.id] in ("code", "mixed")]
    content_ids = [i.id for i in agenda if kinds[i.id] == "content"]

    # Target code minutes as a share of the whole class keeps code_minutes/duration ≈ code_pct/100.
    target_code = round(duration_min * clamp_pct(code_pct) / 100)
    pinned_code = sum(v for k, v in pinned.items() if k in code_ids)
    pinned_content = sum(v for k, v in pinned.items() if k in content_ids)

    code_budget = target_code - pinned_code
    content_budget = (usable - target_code) - pinned_content

    minutes: dict[str, int] = {}
    _distribute(minutes, [i for i in code_ids if i not in pinned], code_budget)
    _distribute(minutes, [i for i in content_ids if i not in pinned], content_budget)
    for item_id, val in pinned.items():
        minutes[item_id] = val

    _reconcile(minutes, [i.id for i in agenda], set(pinned), usable)
    return minutes
