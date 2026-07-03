# Feature 001 — Tasks

**Spec:** [spec.md](spec.md) · **Plan:** [plan.md](plan.md)

Ordered, verifiable steps. Each task notes the acceptance criteria (AC) or functional requirement
(FR) it satisfies. Do not start until Open Questions in the spec are resolved for the affected task.

## Setup

- [ ] T001 — Create `backend/` project (`pyproject.toml`, `app/` package, `config.py` skeleton).
- [ ] T002 — Add `ValidationConfig` to `config.py` with the proposed defaults (plan §4). _(FR-051)_

## Schemas

- [ ] T003 — `schemas/brief.py`: `AgendaItem` (+ optional `time_hint_min`, `content_code_pref`),
      `BriefIn` (+ `instructor_name`). _(FR-001, FR-002)_
- [ ] T004 — `schemas/brief.py`: `ResolutionOption`, `Tension`, `Assumption`, `Computed`,
      `ValidationReport`. _(FR-050)_

## Validator (pure, TDD)

- [ ] T005 — Write `tests/test_validator.py` first: hard errors, %-sum reject, per-item hint budget,
      feasibility gap, code-floor, overlap, cold-start, config-driven flip. _(AC-001…008)_
- [ ] T006 — `pipeline/validator.py`: Tier 1 hard-error checks incl. **%-sum reject** (no rescale). _(FR-010, FR-011)_
- [ ] T007 — `pipeline/validator.py`: per-item `time_hint_min` budget check → reject if over budget. _(FR-012)_
- [ ] T008 — `pipeline/validator.py`: `feasibility()` per plan §4. _(FR-030, FR-031)_
- [ ] T009 — `pipeline/validator.py`: `code_floor()` tension. _(FR-032)_
- [ ] T010 — `pipeline/validator.py`: `overlap()` agenda ↔ prior-topics. _(FR-033)_
- [ ] T011 — `pipeline/validator.py`: cold-start assumption when `prior_topics` is None. _(FR-040)_
- [ ] T012 — Assemble `ValidationReport`; ensure `ok` reflects hard errors only. _(FR-050)_

## Persistence

- [ ] T013 — `models/brief.py`: SQLModel `Brief` (+ agenda items); `db.py` engine/session.
- [ ] T014 — `services/brief_service.py`: `create()` → validate, persist, return report.

## API

- [ ] T015 — `api/briefs.py`: `POST /api/briefs` returns `{brief, report}`; `GET /api/briefs/{id}`.
- [ ] T016 — Wire generate-guard contract: expose whether unresolved tensions block generation
      (enforced in Feature 002, but the report must carry enough for the guard). _(FR-034)_
- [ ] T017 — `tests/test_briefs_api.py`: happy path + hard error + tension response. _(AC-001…006)_

## Done when

- [ ] All AC in spec pass in CI (`pytest backend/tests/test_validator.py test_briefs_api.py`).
- [ ] No hard-coded thresholds remain in `validator.py` (all via `ValidationConfig`). _(FR-051)_
