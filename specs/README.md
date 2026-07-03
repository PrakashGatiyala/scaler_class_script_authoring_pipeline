# Specs — Class Script Authoring Pipeline

Spec-driven development using the **GitHub Spec Kit** convention. Cross-cutting principles,
technology constraints, and the shared data model live in
[.specify/memory/constitution.md](../.specify/memory/constitution.md) — read it first.

Each feature folder contains three files:

- **spec.md** — the _what/why_ (requirements + acceptance criteria, no tech).
- **plan.md** — the _how_ (architecture, data model, contracts, decisions).
- **tasks.md** — an ordered, verifiable implementation checklist.

## Features

| #                                       | Feature                       | Covers                                                                                                                            |
| --------------------------------------- | ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| [001](001-instructor-brief/spec.md)     | Instructor Brief & Validation | Input contract/schema; hard errors, auto-fixes, and feasibility **tensions** with resolution directives; missing optional fields. |
| [002](002-generation-pipeline/spec.md)  | Script Generation Pipeline    | Plan-then-write pipeline (validate → plan → generate → assemble); faithfulness, level adaptivity, pedagogical soundness.          |
| [003](003-human-review-signoff/spec.md) | Human Review & Sign-off       | Reviewer-friendly draft; partial regeneration; edit + approval capture as first-class exportable signal.                          |
| [004](004-evaluation-harness/spec.md)   | Evaluation Harness            | Structural checks, LLM-as-judge rubric, blind pairwise vs golden set, single go/no-go gate.                                       |

## Convention for unknowns

Anything not yet decided is flagged inline as `[NEEDS CLARIFICATION: ...]` and must be resolved by
a human before that item is implemented. See each feature's **Open Questions** section.
