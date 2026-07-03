# Feature 002 — Tasks

**Spec:** [spec.md](spec.md) · **Plan:** [plan.md](plan.md)

Depends on Feature 001 (validated brief + directives). Resolve this spec's Open Questions before
the affected tasks.

## Schemas & LLM plumbing

- [ ] T101 — `schemas/script.py`: `PlannedSegment`, `ScriptPlan`, `CodeBlock`, `Checkpoint`,
      `Segment`, `Script`. _(FR-101, FR-110, FR-130)_
- [ ] T102 — `llm/client.py`: `LLMClient` protocol; `llm/providers/anthropic_client.py`. _(plan §5)_
- [ ] T103 — Add `generation_model`, `generation_temperature`, `words_per_minute`, ratio tolerance
      to `config.py`.
- [ ] T104 — Create a deterministic **fake LLM** test double for unit tests.

## Planner (deterministic, TDD)

- [ ] T105 — `tests/test_planner.py` first: exact totals, ratio targeting, integer reconciliation,
      introduce-before-use, prior-topics never introduced, directive application, per-item hint
      overrides. _(AC-102,103,105)_
- [ ] T106 — `pipeline/planner.py`: time distribution + opening/closing reserve. _(FR-101,102)_
- [ ] T107 — `pipeline/planner.py`: ratio targeting for `kind`. _(FR-103)_
- [ ] T108 — `pipeline/planner.py`: integer reconciliation to exact `duration_min`. _(FR-102)_
- [ ] T109 — `pipeline/planner.py`: apply resolution directives + record applied. _(FR-105)_
- [ ] T110 — `pipeline/planner.py`: concept graph (LLM assist) + topo order + verify property. _(FR-106)_
- [ ] T111 — `pipeline/planner.py`: `word_budget` computation. _(FR-111)_
- [ ] T111b — `pipeline/planner.py`: honor per-item hints — `time_hint_min` pins minutes,
      `content_code_pref` fixes kind; still reconcile totals. _(FR-107)_

## Prompts & generator

- [ ] T112 — `llm/prompts/`: versioned `plan_concepts`, `segment_content`, `segment_code`,
      `opening`, `transition`, `closing`, `rationale`; set `prompt_version`. _(plan §6)_
- [ ] T113 — `pipeline/generator.py`: `write_segment()` with level conditioning + neighbors +
      word budget → body/code/checkpoints/rationale. _(FR-110,111,112,113)_
- [ ] T113b — `pipeline/generator.py`: **bounded self-refine** — one critique-and-revise pass per
      segment against the rubric before persist. _(FR-114)_
- [ ] T114 — `tests/test_generation.py`: with fake LLM assert segment shape, budgets respected,
      metadata present, ≥1 checkpoint, non-empty rationale, self-refine invoked once. _(AC-106)_

## Assembler & orchestrator

- [ ] T115 — `pipeline/assembler.py`: opening/closing/transitions → `Script`; carry tension
      annotation. _(FR-120,121)_
- [ ] T116 — `pipeline/orchestrator.py`: `generate()` end-to-end; attach structural report. _(FR-140)_
- [ ] T117 — `pipeline/orchestrator.py`: `regenerate_segment(script, segment, instruction?)`
      against frozen plan slot (consumed by Feature 003). _(FR-104 frozen-slot contract)_

## Persistence & API

- [ ] T118 — `models/script.py` (Script, Segment) + repository; `services/script_service.py`.
- [ ] T119 — `api/scripts.py`: `POST /api/briefs/{id}/generate` (enforces Feature 001 tension guard),
      `GET /api/scripts/{id}`. _(FR-034 guard, FR-130)_

## Done when

- [ ] `pytest backend/tests/test_planner.py test_generation.py` green.
- [ ] A real end-to-end generate against Claude produces a draft whose structural self-check passes
      on a feasible sample brief. _(AC-101…107)_
