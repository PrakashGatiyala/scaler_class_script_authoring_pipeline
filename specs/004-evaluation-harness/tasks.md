# Feature 004 — Tasks

**Spec:** [spec.md](spec.md) · **Plan:** [plan.md](plan.md)

Depends on Feature 002 (typed Script + plan metadata). Resolve Open Questions (golden source,
re-teach detection, N/temperature, gate thresholds, human-in-pairwise) before affected tasks.

## Structural (deterministic, TDD) — also used by Feature 002 self-check

- [ ] T301 — `tests/test_structural.py` first: coverage, timing, ratio, no-reteach, ordering, and a
      deliberately over-budget script → fail. _(AC-302)_
- [ ] T302 — `evals/structural.py`: coverage + opening/closing present. _(FR-301)_
- [ ] T303 — `evals/structural.py`: timing within tolerance. _(FR-302)_
- [ ] T304 — `evals/structural.py`: ratio within tolerance. _(FR-303)_
- [ ] T305 — `evals/structural.py`: no-reteach — hard slug/keyword check + **advisory embedding** flag. _(FR-304)_
- [ ] T306 — `evals/structural.py`: introduce-before-use. _(FR-305)_
- [ ] T307 — Ensure `structural.py` is import-clean for Feature 002 inline use. _(FR-306)_

## Rubric & judge

- [ ] T308 — `evals/rubric.py`: dimensions, 1–5 anchors, criteria text, weights. _(FR-310)_
- [ ] T309 — `evals/judge.py`: score with fixed rubric, temp 0, **N=3** self-consistency (median),
      per-dimension justifications; configurable judge model. _(FR-311,312,314)_
- [ ] T310 — `evals/calibration.py`: judge-vs-human agreement on `datasets/labels/`. _(FR-313)_

## Pairwise

- [ ] T311 — `evals/pairwise.py`: blind A/B, both-orders averaging, win-rate + order-sensitivity.
      _(FR-320,321,322)_
- [ ] T312 — Populate `datasets/golden/` with clearly-labeled **hand-authored stand-ins**. _(FR-323)_

## Gate, level-adaptivity, runner

- [ ] T313 — `evals/gate.py`: combine → verdict; config thresholds (overall ≥4.3, floor ≥3.5). _(FR-330)_
- [ ] T314 — Level-adaptivity metric over the beginner/advanced pair. _(plan §7, AC-306)_
- [ ] T315 — `evals/runner.py` CLI: run all, write `report.json` + `summary.md`, baseline deltas,
      non-zero exit on no-go. _(FR-331,340)_
- [ ] T316 — Wire structural checks as pytest for CI. _(FR-341)_

## Datasets

- [ ] T317 — `datasets/briefs/`: 2–3 sample briefs incl. a pair differing only in the beginner/
      advanced split (Deliverable §7.2).

## Done when

- [ ] `pytest backend/tests/test_structural.py` green.
- [ ] `python -m app.evals.runner ...` produces a full report with a go/no-go verdict on the sample
      briefs, position-bias controlled, with a level-adaptivity delta on the pair. _(AC-301,304,306)_
