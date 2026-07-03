# Feature 002 — Script Generation Pipeline

**Status:** Draft
**Constitution:** [.specify/memory/constitution.md](../../.specify/memory/constitution.md)
**Primary articles:** II (faithfulness observable), III (level adaptivity), IV (pedagogy), VIII (simplicity)

---

## 1. Summary

Convert a validated brief (Feature 001) plus any chosen resolution directives into a structured,
teaching-ready **Script**. Generation is **plan-then-write**: a deterministic planner fixes the
per-segment minute budget, kind (content/code/mixed), and concept ordering _before_ an LLM writes
any prose, so faithfulness (coverage, timing, ratio) holds by construction and each segment is
independently regenerable (Feature 003).

---

## 2. User Stories

- **US-101** — As an instructor, I submit a validated brief and receive a complete draft script with
  an opening, one segment per agenda item, comprehension checkpoints, transitions, per-segment time
  allocations that sum to my duration, and a closing.
- **US-102** — As an instructor, the script's depth, vocabulary, pacing, and code detail visibly
  match my beginner/advanced split; the same brief at 80% beginner vs 80% advanced reads
  differently.
- **US-103** — As an instructor, concepts are introduced before they are used and already-covered
  topics are referenced as callbacks, not re-taught.
- **US-104** — As an instructor, each non-obvious choice (why this depth, why this example) has a
  short rationale I can trust or challenge.

---

## 3. Functional Requirements

### 3.1 Planning (deterministic where it matters)

- **FR-101** The planner MUST produce a `ScriptPlan`: an ordered list of planned segments, each with
  `agenda_item_id` (or opening/closing), `allocated_min`, `kind`, `concepts_introduced`,
  `concepts_assumed`.
- **FR-102** `Σ allocated_min` (including opening/closing) MUST equal `duration_min` exactly; integer
  rounding MUST be reconciled deterministically.
- **FR-103** Segment `kind` assignment MUST target the brief's content/code ratio so that
  `code_minutes / duration_min` is within tolerance of `code_pct/100` (tolerance from config).
- **FR-104** There MUST be exactly one primary segment per agenda item (plus opening + closing) —
  **1:1 enforced** in v1 for checkable coverage. _(Decision Q3)_
- **FR-105** The planner MUST apply resolution directives from Feature 001 (extend duration, cap
  agenda, compress, shift ratio) and record which were applied.
- **FR-106** Concept sequencing MUST place a concept's introduction before any segment that uses it;
  `concepts_assumed` MUST include `prior_topics` (never re-introduced). LLM assistance is allowed
  for dependency extraction; the ordering guarantee MUST be verifiable.
- **FR-107** When an agenda item carries per-item hints (`time_hint_min`, `content_code_pref`), the
  planner MUST honor them, overriding the global time distribution / ratio for that item while still
  reconciling totals to `duration_min`. _(Decision Q14)_

### 3.2 Generation (LLM)

- **FR-110** For each planned segment, generation MUST produce: `body` (talking points/narrative),
  optional `code_blocks` (language + code + walkthrough steps) when kind is code/mixed,
  `checkpoints` (≥1 at sensible points across the script), a `transition_out`, and a short
  `rationale`.
- **FR-111** Generation MUST respect a `word_budget` derived from `allocated_min` and the
  content/code split (`words_per_minute` from config), to keep pacing realistic.
- **FR-112** Depth, assumed background, vocabulary, and code detail MUST be conditioned on the
  audience split (Article III). The prompt MUST receive the split explicitly.
- **FR-113** Neighbor context (previous/next planned segment) MUST be passed so narrative connects.
- **FR-114** Each segment MUST go through a **bounded self-refine pass**: after the initial draft, a
  single critique-and-revise step improves it against the rubric dimensions before it is persisted.
  The pass MUST be bounded (one iteration, no loops). _(Decision Q5)_

### 3.3 Assembly

- **FR-120** The assembler MUST generate an opening/hook + one-line framing and a closing/recap +
  pointer to what's next, and stitch segments with transitions into a `Script`.
- **FR-121** When a safe default was auto-applied for an unresolved tension (Feature 001), the
  assembled script header MUST carry a visible annotation (Article VII).

### 3.4 Persistence & metadata

- **FR-130** The `Script` MUST record `model`, `prompt_version`, `version`, and `status=draft`, and
  each `Segment` MUST record `version` and enough plan metadata (`allocated_min`, `kind`,
  `word_budget`, `concepts_*`) to support structural evals and partial regeneration.

### 3.5 Faithfulness self-check

- **FR-140** After assembly, the pipeline MUST run the Feature 004 **structural checks** and attach
  the result to the script so the reviewer sees faithfulness status immediately. A structural
  failure MUST NOT be hidden.

---

## 4. Acceptance Criteria

- **AC-101** For a valid brief, every agenda item maps to exactly one segment, plus opening + closing.
- **AC-102** `Σ allocated_min == duration_min` for every generated script.
- **AC-103** `code_minutes/duration` is within the configured tolerance of `code_pct/100`.
- **AC-104** For a fixed brief, switching the split from 80% beginner to 80% advanced changes the
  output measurably (e.g. assumed-knowledge set, code depth, and reading level differ) — asserted by
  Feature 004's level-adaptivity checks.
- **AC-105** No concept is used in a segment before the segment that introduces it; no `prior_topic`
  is introduced as new.
- **AC-106** Every segment has a non-empty `rationale`; the script has ≥1 checkpoint.
- **AC-107** Structural-check results are attached to the returned script. _(FR-140)_

---

## 5. Out of Scope

- Streaming tokens to the UI — generation is **synchronous** in v1 (full draft in one response).
  _(Decision Q4)_
- Multi-model ensembling and unbounded self-refinement loops. (A **single bounded** self-refine pass
  per segment IS in scope — FR-114, Decision Q5.)
- Retrieval of external reference material (no RAG in v1 unless a spec adds it).

---

## 6. Resolved Decisions

1. **Agenda→segment**: **1:1 enforced** in v1 (FR-104). _(Q3)_
2. **Delivery**: **synchronous** generation, full draft in one response. _(Q4)_
3. **Quality pass**: **bounded self-refine** (one critique-and-revise) per segment (FR-114). _(Q5)_
4. **Per-item hints**: honored by the planner, overriding global split for that item (FR-107). _(Q14)_
5. **Numeric defaults** (wpm, tolerances): **accepted** from Feature 001 plan §4. _(Q10)_
