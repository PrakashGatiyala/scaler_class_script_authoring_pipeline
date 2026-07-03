# Feature 004 — Evaluation Harness

**Status:** Draft
**Constitution:** [.specify/memory/constitution.md](../../.specify/memory/constitution.md)
**Primary articles:** V (eval-driven change), II (faithfulness checkable), III (level adaptivity)

---

## 1. Summary

A runnable harness that answers one question on every prompt/model/pipeline change: _did quality go
up or down, and is this draft good enough to send to an instructor?_ Three layers — deterministic
**structural** checks, an **LLM-as-judge** rubric, and **blind pairwise** comparison against a
golden set of human-authored scripts — combine into a single **go/no-go gate**.

---

## 2. User Stories

- **US-301** — As a developer, I run one command over the sample briefs and get a report of
  structural pass/fail, judge scores per dimension, pairwise win-rate vs human scripts, and a single
  go/no-go verdict.
- **US-302** — As a developer, when I change a prompt, I re-run the harness and can see whether each
  dimension moved up or down.
- **US-303** — As a reviewer, the structural result is attached to a draft so I immediately see
  whether it is faithful to the brief before reading it.
- **US-304** — As a developer, I trust the judge because it is calibrated against human labels and
  guarded against position bias.

---

## 3. Functional Requirements

### 3.1 Structural checks (deterministic, no model)

- **FR-301** MUST assert every agenda item is covered by exactly one segment (+opening/closing).
- **FR-302** MUST assert `Σ allocated_min == duration_min` within `duration_tolerance_pct`.
- **FR-303** MUST assert `code_minutes/duration` within tolerance of `code_pct/100`.
- **FR-304** MUST assert no `prior_topic` is introduced as new (callbacks allowed). The **hard**
  check is concept-slug + keyword scan of segment bodies; an **advisory** embedding-similarity flag
  additionally catches paraphrased re-teaching (non-blocking). _(Decision Q7)_
- **FR-305** MUST assert introduce-before-use across the concept graph.
- **FR-306** MUST run as pure code (usable inline by Feature 002's self-check).

### 3.2 LLM-as-judge (model-graded)

- **FR-310** MUST score a script on an explicit rubric: coverage, level-appropriateness, pedagogical
  flow, tone, factual accuracy, pacing — each on a defined scale with written criteria.
- **FR-311** MUST return per-dimension scores **with justifications**, plus an overall.
- **FR-312** Reliability guards MUST include: fixed rubric text, **temperature 0**, and
  **self-consistency over N=3 samples** (median per dimension). _(Decision Q8)_
- **FR-313** The judge MUST be **calibrated** against a small human-labeled set; the harness reports
  judge-vs-human agreement so we know if the judge is trustworthy.
- **FR-314** The judge model MUST be configurable and MAY differ from the generation model.

### 3.3 Pairwise vs human (the stated bar)

- **FR-320** MUST support blind pairwise preference: given a generated script and a human golden
  script for a comparable brief, ask which is better / which is human-authored. For the take-home
  this is **judge-based**, with a small **developer-provided human-label set** for calibration; the
  design MUST keep a hook for real instructor pairwise as the production step. _(Decision Q15)_
- **FR-321** MUST control position bias by randomizing A/B order and/or running both orders and
  averaging.
- **FR-322** MUST report win-rate vs the golden set.
- **FR-323** The golden set is a small set of **hand-authored stand-in scripts**, clearly labeled as
  such (real Scaler scripts can replace them later without code changes). _(Decision Q2)_

### 3.4 Gate & tracking

- **FR-330** MUST combine results into one **go/no-go** verdict: all structural checks pass (hard) AND
  judge overall **≥ 4.3/5** AND **no single dimension < 3.5/5**. Thresholds are config-driven and
  calibratable. _(Decision Q9)_
- **FR-331** MUST emit a machine-readable report (JSON) and a human-readable summary, including the
  per-dimension deltas vs a previous run when a baseline is provided.

### 3.5 Runner

- **FR-340** MUST provide a CLI: run all evals over a set of sample briefs and write a report.
- **FR-341** Structural checks MUST also be runnable as pytest for CI.

---

## 4. Acceptance Criteria

- **AC-301** Running the CLI over the sample briefs produces a report with structural results, judge
  scores + justifications, pairwise win-rate, and one go/no-go verdict.
- **AC-302** A deliberately over-stuffed script (timing over budget) fails structural checks and the
  gate says no-go.
- **AC-303** The judge run at temperature 0 with N samples returns stable per-dimension scores and an
  agreement number vs the human-labeled calibration set.
- **AC-304** Swapping A/B order in pairwise does not flip the aggregate winner (position-bias control
  verified).
- **AC-305** Changing a prompt and re-running shows per-dimension deltas vs the baseline.
- **AC-306** The beginner-vs-advanced sample pair shows a measurable level-adaptivity difference in
  the report (ties Feature 002 AC-104).

---

## 5. Out of Scope

- A hosted eval dashboard / long-term metrics DB (report files are enough for v1).
- Automatic prompt optimization from eval results (manual iteration in v1).

---

## 6. Resolved Decisions

1. **Golden set**: **hand-authored stand-ins**, clearly labeled (FR-323). _(Q2)_
2. **Re-teach detection**: **keyword/slug (hard) + embedding advisory** (FR-304). _(Q7)_
3. **Judge config**: **N=3, temperature 0** (FR-312). _(Q8)_
4. **Gate thresholds**: overall **≥ 4.3**, per-dimension floor **≥ 3.5** (FR-330). _(Q9)_
5. **Pairwise**: **judge-based** for the take-home with developer human-labels; production hook for
   real instructor pairwise (FR-320). _(Q15)_
