# Feature 004 — Plan

**Spec:** [spec.md](spec.md) · **Constitution:** [constitution.md](../../.specify/memory/constitution.md)

---

## 1. Architecture — three layers + a gate

```
Script (+ its Brief)
   ├─ structural.py   ── deterministic asserts ─────────────►  StructuralResult (hard pass/fail)
   ├─ judge.py        ── rubric, temp 0, N-sample ──────────►  JudgeResult (per-dim + justif.)
   └─ pairwise.py     ── blind A/B vs golden, order-swapped ─►  PairwiseResult (win-rate)
                                        │
                                        ▼
                                    gate.py  ── combine ──►  Verdict (go / no-go) + report
```

`structural.py` is imported by Feature 002 for the inline self-check (FR-306). `judge.py` and
`pairwise.py` use the provider-agnostic `LLMClient` with a **configurable judge model**.

## 2. Modules & files

```
backend/app/evals/
  structural.py     # pure checks (FR-301..306)
  rubric.py         # dimension definitions, scales, criteria text, weights
  judge.py          # LLM-as-judge, self-consistency, calibration report
  pairwise.py       # blind pairwise, position-bias control, win-rate
  gate.py           # go/no-go aggregation
  runner.py         # CLI: run all over briefs → report.json + summary.md
  calibration.py    # judge-vs-human agreement on labeled set
  datasets/
    briefs/         # 2–3 sample briefs (incl. beginner/advanced pair)
    golden/         # human-authored (or clearly-labeled stand-in) scripts
    labels/         # human labels for calibration
backend/tests/
  test_structural.py
```

## 3. Structural checks (deterministic)

Operate on the typed `Script` + `Brief` (not raw markdown), which is why Feature 002 stores plan
metadata on each segment.

| Check      | Rule                                                                                                                                               |
| ---------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| coverage   | one segment per agenda item id; opening + closing present                                                                                          |
| timing     | `abs(Σ allocated_min − duration_min) ≤ duration_tolerance_pct%`                                                                                    |
| ratio      | `abs(code_minutes/duration − code_pct/100) ≤ ratio_tolerance`                                                                                      |
| no-reteach | hard: no `prior_topic` in any segment's `concepts_introduced` + keyword scan; advisory: embedding-similarity flag for paraphrased re-teaching (Q7) |
| ordering   | every used concept introduced in an earlier-or-equal segment                                                                                       |

## 4. Judge rubric (FR-310)

Dimensions (each scored 1–5 with written anchors in `rubric.py`):
`coverage`, `level_appropriateness`, `pedagogical_flow`, `tone`, `factual_accuracy`, `pacing`.

Reliability:

- fixed rubric text; **temperature 0**; **self-consistency** over N samples (median per dimension).
- **calibration**: `calibration.py` scores the human-labeled set and reports agreement
  (e.g. correlation / mean abs error) so we know whether to trust the judge (FR-313).
- justifications required per dimension (FR-311).

Confirmed: **N=3**, scale **1–5**, **equal weights** (Decision Q8).

## 5. Gate (FR-330) — proposed starting thresholds (to calibrate)

```
go = structural.all_pass
     and judge.overall >= overall_threshold           # 4.3 / 5  (Q9)
     and min(judge.dimension_scores) >= dim_floor      # 3.5 / 5  (Q9)
```

> **Decision Q9:** overall **≥ 4.3**, per-dimension floor **≥ 3.5** (config-driven, recalibratable).

Report (`report.json` + `summary.md`) includes per-dimension scores, structural detail, pairwise
win-rate, the verdict, and **deltas vs a baseline report** when `--baseline` is passed (FR-331).

## 6. Pairwise (FR-320)

- Input: generated script + a golden script for a comparable brief.
- Present as A/B to the judge (and optionally a human) blind; **run both orders**, average, report
  win-rate and any order-sensitivity (FR-321, AC-304).
- Golden set lives in `datasets/golden/` as **hand-authored stand-ins**, clearly labeled (Q2);
  swappable for real scripts later.

## 7. Level-adaptivity metric (ties Feature 002 AC-104)

For the beginner-vs-advanced sample pair, compute and report objective deltas:

- reading-level proxy (e.g. avg sentence length / syllables),
- assumed-knowledge set size (`concepts_assumed`),
- code depth (lines / steps per code segment),
- judge `level_appropriateness` at the correct target.
  A meaningful, correctly-signed difference is required (AC-306).

## 8. Runner CLI (FR-340)

```
python -m app.evals.runner --briefs app/evals/datasets/briefs \
    [--golden app/evals/datasets/golden] [--baseline prev_report.json] \
    --out report.json
```

Generates (or loads) scripts for each brief, runs all layers, writes `report.json` + `summary.md`,
exits non-zero if the gate says no-go (CI-friendly).

## 9. Decisions

- **Structural before model-graded** — cheap hard gates first; never let a nicely-worded but
  over-budget script pass.
- **Judge is guarded, not trusted blindly** — temp 0 + self-consistency + calibration vs humans.
- **Pairwise is the closest proxy to the real bar** ("as close to human-authored as possible").
- **One number decides shipping** — the gate; everything else is diagnostics.
- **Thresholds/tolerances in config**, shared with Feature 001, so "faithful" means the same thing
  everywhere.
