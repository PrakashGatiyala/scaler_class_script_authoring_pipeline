# Feature 002 — Plan

**Spec:** [spec.md](spec.md) · **Constitution:** [constitution.md](../../.specify/memory/constitution.md)

---

## 1. Architecture — plan-then-write

```
validated Brief + directives
      │
      ▼
 planner.build_plan()  ─ deterministic time/ratio math + LLM concept-dependency assist
      │  ScriptPlan (segments: allocated_min, kind, concepts_introduced/assumed)  ← totals exact
      ▼
 generator.write_segment()  ─ per slot: draft → bounded self-refine → body, code, checkpoints,
                              rationale (word-budgeted)
      │
      ▼
 assembler.assemble()  ─ opening/hook, transitions, closing; stitch → Script (status=draft)
      │
      ▼
 structural self-check (Feature 004) attached to Script → persist → return
```

The **orchestrator** ties these together and also exposes `regenerate_segment(script, segment,
instruction?)` used by Feature 003 — regeneration reuses the _frozen_ plan slot, so totals and
neighbors are untouched.

## 2. Modules & files

```
backend/app/
  pipeline/
    planner.py         # build_plan(brief, directives) -> ScriptPlan
    generator.py       # write_segment(plan_slot, brief, neighbors) -> Segment content
    assembler.py       # opening/closing/transitions -> Script
    orchestrator.py    # generate(brief,...) ; regenerate_segment(...)
  llm/
    client.py          # LLMClient protocol (provider-agnostic)
    providers/anthropic_client.py
    prompts/           # versioned templates: plan_concepts, segment_content, segment_code,
                       #   opening, transition, closing, rationale
  schemas/script.py    # ScriptPlan, PlannedSegment, Script, Segment, CodeBlock, Checkpoint
  models/script.py     # SQLModel: Script, Segment
  services/script_service.py
  api/scripts.py       # POST /api/briefs/{id}/generate ; GET /api/scripts/{id}
backend/tests/
  test_planner.py      # deterministic math: FR-102, FR-103, FR-106
  test_generation.py   # contract-level (mock LLM): shape, budgets, metadata
```

## 3. Data contracts

```python
class PlannedSegment(BaseModel):
    order_index: int
    agenda_item_id: str | None          # None => opening/closing
    role: str                           # opening | agenda | closing
    title: str
    kind: str                           # content | code | mixed
    allocated_min: int
    word_budget: int
    concepts_introduced: list[str]
    concepts_assumed: list[str]

class ScriptPlan(BaseModel):
    brief_id: str
    segments: list[PlannedSegment]      # Σ allocated_min == duration_min
    applied_directives: list[dict]
    annotations: list[str]              # e.g. "Depth reduced to fit budget"

class CodeBlock(BaseModel):
    language: str
    code: str
    walkthrough: list[str]

class Checkpoint(BaseModel):
    kind: str                           # question | exercise
    prompt: str
    answer: str | None

class Segment(BaseModel):
    order_index: int
    agenda_item_id: str | None
    title: str
    kind: str
    allocated_min: int
    word_budget: int
    body: str
    code_blocks: list[CodeBlock] = []
    checkpoints: list[Checkpoint] = []
    transition_out: str = ""
    rationale: str = ""
    concepts_introduced: list[str] = []
    concepts_assumed: list[str] = []
    version: int = 1
    status: str = "generated"

class Script(BaseModel):
    brief_id: str
    status: str = "draft"
    version: int = 1
    model: str
    prompt_version: str
    opening: str
    closing: str
    segments: list[Segment]
    annotations: list[str] = []
    structural_report: dict | None = None   # attached by FR-140
```

## 4. Planner algorithm (deterministic core)

1. Reserve `opening_min` + `closing_min` (config).
2. Distribute `usable_min` across agenda items. Base = equal share; then reweight by:
   - kind (code/mixed items get a higher weight — live coding costs time);
   - audience depth (advanced-heavy topics get a modest bump);
   - **per-item hints** (`time_hint_min` pins that item; `content_code_pref` fixes its kind).
     Weighting policy (v1): **equal base + code/mixed multiplier**, then hint overrides. _(Q3/Q10/Q14)_
3. **Ratio targeting:** choose the set of code/mixed items so `Σ code-ish minutes` lands within
   tolerance of `code_pct/100 * duration_min`.
4. **Integer reconciliation:** round to whole minutes; distribute the rounding remainder to the
   largest segments until `Σ == duration_min` exactly.
5. **Concept graph:** ask the LLM to extract, per agenda item, `concepts_introduced` and
   `depends_on`; seed `concepts_assumed` with `prior_topics`. Topologically order so dependencies
   precede dependents; if the instructor's agenda order conflicts with a hard dependency, keep the
   agenda order but record a warning annotation. Verify the "introduce-before-use" property in code.
6. `word_budget = round(allocated_min * words_per_minute * content_fraction_of_segment)`.

## 5. LLM client (provider-agnostic)

```python
class LLMClient(Protocol):
    def complete(self, *, system: str, messages: list[dict],
                 model: str, temperature: float, max_tokens: int) -> str: ...
```

- `providers/anthropic_client.py` implements it against Claude; reads `ANTHROPIC_API_KEY`.
- `config.py`: `generation_model` (Sonnet-class default), `generation_temperature`.
- Prompts are **versioned** (`prompt_version`) and stored on the Script for attributability
  (needed by Feature 003 export + Feature 004 regression).

## 6. Prompt design notes

- **Planner concept prompt** — structured JSON out (concepts + deps). Low temperature.
- **Segment prompt** — inputs: topic, audience split, this slot (title, minutes, kind, word budget,
  concepts introduced/assumed), neighbors, and prior-topics (as "assume known; may callback,
  never re-teach"). Output: body + code + checkpoints + rationale as JSON.
- **Level conditioning** — explicit instructions keyed to the split (e.g. beginner-heavy: more
  scaffolding, analogies, smaller code steps; advanced-heavy: denser, assume fundamentals, deeper
  code) so Article III is enforced by the prompt, not left implicit.

## 7. Decisions

- **Deterministic totals** — all time/ratio arithmetic in code; the LLM never decides minutes.
- **Frozen plan slot enables cheap partial regen** (Feature 003).
- **JSON-structured LLM output** so downstream stays typed and evals assert on fields.
- **Bounded self-refine per segment** (one critique-and-revise) for the last-20% quality bar (Q5);
  bounded to a single iteration to cap cost/latency.
- **Mock LLM in tests** — deterministic math is tested without network; generation tests assert
  shape/budgets against a fake client.
