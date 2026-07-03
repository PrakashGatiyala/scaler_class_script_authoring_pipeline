# Feature 001 — Plan

**Spec:** [spec.md](spec.md) · **Constitution:** [constitution.md](../../.specify/memory/constitution.md)

---

## 1. Architecture

Validation is a **pure, deterministic module** — no LLM, no I/O — so it is fully unit-testable and
fast. It runs at the API boundary and produces a `ValidationReport`.

```
POST /api/briefs ──► BriefService.create()
                        ├─ schema validation (Pydantic)          # Tier 1 hard errors (incl. %-sum FR-011, hints FR-012)
                        ├─ Validator.feasibility(brief, config)   # Tier 3 tensions
                        └─ persist Brief + return ValidationReport
```

Directives chosen by the instructor are applied later, by the **planner** (Feature 002), not here.
This feature only _detects and proposes_.

## 2. Modules & files

```
backend/app/
  schemas/brief.py        # BriefIn, AgendaItem, ValidationReport, Tension, ResolutionOption, ...
  models/brief.py         # SQLModel persistence for Brief + agenda items
  pipeline/validator.py   # feasibility(), overlap(), code_floor() — pure functions
  services/brief_service.py
  api/briefs.py           # POST /api/briefs, GET /api/briefs/{id}
  config.py               # ValidationConfig (floors, overhead, tolerances)
backend/tests/
  test_validator.py
  test_briefs_api.py
```

## 3. Data contracts (Pydantic v2)

```python
class AgendaItem(BaseModel):
    id: str                       # stable slug/uuid
    title: str
    time_hint_min: int | None = None        # optional per-item time override (Q14)
    content_code_pref: str | None = None    # content | code | mixed (Q14)

class BriefIn(BaseModel):
    topic: str
    agenda: list[AgendaItem]      # >= 1
    beginner_pct: int
    advanced_pct: int
    duration_min: int             # > 0
    content_pct: int
    code_pct: int
    prior_topics: list[str] | None = None
    instructor_name: str          # free-text identity (Q1), carried to edits/approvals

class ResolutionOption(BaseModel):
    label: str
    description: str
    directive: dict               # e.g. {"extend_duration_to": 60} | {"cap_agenda_to": 5} |
                                  #      {"mode": "compress"} | {"shift_ratio_to": {...}}

class Tension(BaseModel):
    id: str                       # "duration_vs_agenda" | "code_floor" | "agenda_prior_overlap"
    severity: str                 # low | medium | high
    message: str
    options: list[ResolutionOption]

class Assumption(BaseModel):
    message: str

class Computed(BaseModel):
    required_min: int
    usable_min: int
    duration: int
    feasible: bool

class ValidationReport(BaseModel):
    ok: bool                      # no hard errors
    errors: list[str]
    tensions: list[Tension]
    assumptions: list[Assumption]
    computed: Computed
```

## 4. Feasibility math (config-driven)

```
usable_min     = duration_min - opening_min - closing_min
per_item_floor = content_floor_min           if kind == content
                 code_floor_min              if kind == code
                 mixed_floor_min             if kind == mixed
required_min   = opening_min + closing_min + Σ per_item_floor(item)
feasible       = duration_min >= required_min
gap_min        = max(0, required_min - duration_min)
```

Kind is not yet known at validation time (the planner assigns it). For validation we estimate kind
from the global content/code ratio: the expected number of code segments ≈
`round(len(agenda) * code_pct/100)`, floored items use `code_floor_min`, the rest `content_floor_min`.

### Proposed default config (to calibrate — Feature 004)

| Key                      | Proposed | Meaning                                     |
| ------------------------ | -------- | ------------------------------------------- |
| `opening_min`            | 4        | hook + framing                              |
| `closing_min`            | 3        | recap + next steps                          |
| `content_floor_min`      | 5        | min teachable minutes for a content item    |
| `code_floor_min`         | 8        | min minutes for a live-code item            |
| `mixed_floor_min`        | 6        | min minutes for a mixed item                |
| `duration_tolerance_pct` | 10       | shared with Feature 004 structural checks   |
| `words_per_minute`       | 130      | spoken pace, for word budgets (used by 002) |

> Starting values **accepted** (Decision Q10); config-driven, to be recalibrated against the golden
> set (Feature 004).

## 5. Decisions

- **Validation is pure/deterministic** — no model calls. Keeps it fast, testable, and free.
- **Detect vs. resolve are separated** — this feature emits directives; the planner applies them.
- **Directives are open dicts** with a small documented vocabulary, so new tension types can add
  options without a schema migration.
- **Tolerances shared via config** so Feature 004's structural checks and this feature agree on
  "within tolerance."

## 6. Edge cases

- All-code agenda with tiny duration → both `duration_vs_agenda` and `code_floor` tensions.
- Single agenda item, generous duration → feasible, no tensions.
- `prior_topics` equals the entire agenda → overlap tension on every item (likely a mistake; high
  severity, suggest this may be the wrong session).
