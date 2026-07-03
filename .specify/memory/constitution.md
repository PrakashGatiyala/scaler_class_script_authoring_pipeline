# Constitution — Class Script Authoring Pipeline

> The non-negotiable principles that govern every spec, plan, and implementation in this
> repository. When a feature spec or plan conflicts with this constitution, the constitution
> wins. Amendments require an explicit entry in the Amendment Log below.

**Version:** 1.0.0
**Ratified:** 2026-07-03
**Source of truth for:** cross-cutting principles, technology constraints, shared data model,
repository layout, and the spec-driven workflow.

---

## Purpose

Convert a structured instructor brief into a **teaching-ready class script** that a strong human
instructor would be happy to teach from after light editing — not a generic LLM dump. The system
drafts; the instructor approves. Closing the last 20% of the human-quality gap is the goal that
outranks feature breadth.

---

## Principles (Articles)

### Article I — The human disposes

Human-in-the-loop sign-off is **required**, not optional. No script is "done" until a human
instructor has explicitly approved it. Every feature MUST preserve a path for the instructor to
review, change, and approve. The system proposes; the human disposes.

### Article II — Faithfulness is observable and checkable

Coverage of every agenda item, fit to the requested duration, the content/code ratio, and the
audience level MUST be **structural properties that can be asserted in code** — never things we
merely hope the model produced. This is why generation is **plan-then-write**: a deterministic
plan fixes per-segment minutes, kind (content/code), and concept sequencing _before_ prose is
written, so totals are correct by construction.

### Article III — Level adaptivity is first-class

The beginner/advanced split MUST measurably change the output — explanations chosen, assumed
background, pacing, and code depth. The same brief differing only in the split MUST produce
meaningfully different scripts. Level is a parameter threaded through planning and generation,
not a cosmetic prompt suffix.

### Article IV — Pedagogical soundness

Concepts MUST be introduced before they are used, build on one another, and be reinforced.
Already-covered topics are assumed knowledge — referenced via callbacks, never re-derived.
The script must teach, not enumerate facts.

### Article V — Eval-driven change

Quality claims MUST be backed by a runnable evaluation harness. Any prompt, model, or pipeline
change is judged by re-running the harness. A single, explicit **go/no-go gate** decides whether
a draft is good enough to send to an instructor. We do not improve what we cannot measure.

### Article VI — Edits are the product's most valuable signal

Instructor edits and sign-offs MUST be captured as **first-class, immutable, event-sourced**
records that are attributable (which brief, which plan slot, which model + prompt version) and
**exportable** for later use (fine-tuning / preference pairs / few-shot exemplars / golden eval
set). Segments are versioned and never overwritten.

### Article VII — Surface tensions; never silently degrade

Invalid or internally inconsistent input (e.g. 30 minutes for a 10-item agenda) MUST be detected,
quantified, and surfaced with concrete resolution options. The system never fails silently and
never silently ships a degraded result — any applied default is annotated in the output.

### Article VIII — Depth over breadth; simplicity

A narrow pipeline that nails level adaptivity and has a real eval beats a sprawling one that
hand-waves both. Prefer a thin, explicit, readable orchestrator over heavy frameworks. Only build
what a spec requires. No speculative abstractions.

---

## Technology Constraints

These are fixed for all features. A feature plan MAY add libraries but MUST NOT contradict these.

| Area             | Decision                                                | Notes                                                                          |
| ---------------- | ------------------------------------------------------- | ------------------------------------------------------------------------------ |
| Backend          | Python 3.10+, **FastAPI**, **Pydantic v2**              | Required stack. Pydantic gives the typed input contract + validation.          |
| Orchestration    | **Thin custom orchestrator** (plain functions)          | No heavy graph framework unless a spec justifies it.                           |
| LLM provider     | **Anthropic Claude**, behind a provider-agnostic client | Key via `ANTHROPIC_API_KEY` in `backend/.env` (gitignored). Never commit keys. |
| Generation model | **Claude Sonnet-class** (configurable)                  | Default in `config.py`.                                                        |
| Judge model      | **Configurable**, may differ from generation            | Set independently in `config.py`.                                              |
| Storage          | **SQLite + SQLModel**, repository pattern               | File-based for the take-home; swappable to Postgres without touching services. |
| Frontend         | **React + Vite + TypeScript + TanStack Query**          | Typed API client mirrors backend schemas.                                      |
| Tests / evals    | **pytest** + a CLI eval runner                          | Runnable on every prompt/model change.                                         |

---

## Shared Data Model (authoritative overview)

The **segment** is the atomic unit of generation, review, regeneration, and evaluation. Feature
plans refine these; they MUST NOT redefine them incompatibly.

- **Brief** — the input contract: `topic`, ordered `agenda` (items MAY carry optional
  `time_hint_min`/`content_code_pref`), `beginner_pct`/`advanced_pct`, `duration_min`,
  `content_pct`/`code_pct`, optional `prior_topics`, and `instructor_name` (free-text identity).
- **ScriptPlan** — deterministic skeleton: ordered planned segments with `allocated_min`, `kind`
  (content|code|mixed), `concepts_introduced`, `concepts_assumed`; totals reconcile to `duration_min`.
- **Script** — `brief_id`, `status` (draft|under_review|changes_requested|approved), `version`,
  `model`, `prompt_version`, ordered segments + opening + closing.
- **Segment** — `order_index`, `agenda_item_id` (null for opening/closing), `kind`, `allocated_min`,
  `word_budget`, `body`, `rationale`, `transition_out`, `version`, `status`, `parent_version_id`.
  Immutable per version.
- **Edit** — `segment_id`, `from_version`, `to_version`, `before`, `after`, `diff`, `source`
  (manual_edit|regeneration_request|regeneration_accepted), optional `instruction`, optional
  `reason` (enum) + `reason_note`, `instructor_id` (free-text name), `created_at`.
- **Approval** — `script_id`, `approved_version`, `content_hash`, `instructor_id`, `approved_at`,
  optional `comment`.

---

## Repository Layout (target)

```
backend/   FastAPI app: api/ schemas/ models/ services/ pipeline/ llm/ evals/  + tests/
frontend/  React + Vite + TS: api/ pages/ components/ hooks/
specs/     Per-feature spec-driven docs (spec.md / plan.md / tasks.md)
.specify/  This constitution + spec-driven memory
```

---

## Spec-Driven Workflow

1. **`spec.md`** — the _what_ and _why_. User stories, functional requirements, acceptance
   criteria. **No technology choices.** Written to be testable.
2. **`plan.md`** — the _how_. Architecture, data model, API contracts, libraries, decisions.
   Must comply with this constitution.
3. **`tasks.md`** — an ordered, actionable checklist derived from the plan. Small, verifiable steps.
4. **Implement** — only after spec + plan exist. Tests/evals trace back to acceptance criteria.

**Unknowns are marked, never assumed.** Any underspecified detail MUST be written inline as
`[NEEDS CLARIFICATION: question]` and resolved by the human before implementation of that item.

---

## Amendment Log

| Version | Date       | Change                |
| ------- | ---------- | --------------------- |
| 1.0.0   | 2026-07-03 | Initial ratification. |
