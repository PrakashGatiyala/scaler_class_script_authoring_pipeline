# Feature 001 — Instructor Brief & Validation

**Status:** Draft
**Constitution:** [.specify/memory/constitution.md](../../.specify/memory/constitution.md)
**Primary articles:** VII (surface tensions), II (faithfulness inputs), III (level input)

---

## 1. Summary

Define the **input contract** an instructor fills in, and the validation that runs the moment a
brief is submitted. Validation classifies problems into three tiers — hard errors, auto-fixes, and
**feasibility tensions** — and returns a structured report that surfaces inconsistencies with
concrete, machine-applicable resolution options. Nothing is silently rejected or silently degraded.

This feature owns the boundary between the human and the pipeline. Downstream generation
(Feature 002) consumes a validated brief plus any chosen resolutions.

---

## 2. User Stories

- **US-001** — As an instructor, I submit a brief (topic, agenda, audience split, duration,
  content/code ratio, optional prior topics) and get back either a validated brief or a clear list
  of what is wrong and how to fix it.
- **US-002** — As an instructor who asked for 10 agenda items in 30 minutes, I am told this is
  infeasible, by how much, and offered concrete choices (extend time, trim/merge agenda, reduce
  depth, shift ratio) rather than getting a silently over-stuffed or truncated script.
- **US-003** — As an instructor who omitted "topics already covered", I am told the system will
  assume a cold start, so the assumption is explicit and I can correct it.
- **US-004** — As an instructor, when I list an item in both the agenda and "already covered", I am
  asked whether to teach it or treat it as a recap.

---

## 3. Functional Requirements

### 3.1 Input contract (the brief)

- **FR-001** The brief MUST capture: `topic` (non-empty string); `agenda` (ordered, ≥1 item);
  `beginner_pct` + `advanced_pct`; `duration_min` (> 0); `content_pct` + `code_pct`;
  optional `prior_topics`; and an `instructor_name` (free-text identity, Decision Q1).
- **FR-002** Each agenda item MUST have a stable identifier and a title, and MAY carry optional
  per-item hints: `time_hint_min` and/or `content_code_pref` (content|code|mixed). When present,
  these override the global split for that item; the planner (Feature 002) MUST honor them and the
  validator MUST check they stay consistent with the total duration. _(Decision Q14)_
- **FR-003** The schema MUST be explicit and machine-readable (a documented JSON schema), so the
  frontend, backend, and evals share one contract.

### 3.2 Tier 1 — Hard errors (block)

- **FR-010** Empty `topic`, empty `agenda`, `duration_min <= 0`, or any percentage outside
  `[0, 100]` MUST block submission with a clear, field-level message.
- **FR-011** If `beginner_pct + advanced_pct != 100` or `content_pct + code_pct != 100`, submission
  MUST be **rejected** with a clear, field-level message. The instructor fixes the exact numbers;
  the system does NOT silently rescale. _(Decision Q6)_
- **FR-012** If any per-item `time_hint_min` is present, `Σ time_hint_min` MUST NOT exceed
  `duration_min − opening_min − closing_min`; otherwise reject with a field-level message. _(FR-002)_

### 3.3 Tier 2 — Auto-fixes (normalize + disclose)

- **FR-020** Reserved. Percentage-sum mismatches are **hard errors** (FR-011), per Decision Q6
  (reject, do not rescale). No silent auto-fixes exist in v1; any future auto-fix MUST be disclosed
  as an `assumption`, never applied silently.

### 3.4 Tier 3 — Feasibility tensions (surface + resolve)

- **FR-030** The validator MUST compute a feasibility estimate:
  `required_min = opening + closing + Σ per_item_floor`, and compare it to `duration_min`.
- **FR-031** When `duration_min < required_min`, the system MUST return a **tension** describing the
  gap in minutes and offering resolution options, each carrying a machine-applicable directive:
  extend duration (to the computed value), cap/trim agenda (with suggested cuts/merges), compress
  depth (survey mode), or shift the content/code ratio.
- **FR-032** The validator MUST detect a **code-floor** tension: if
  `code_minutes / num_code_segments < code_floor`, warn that live coding will not fit and offer to
  reduce code segments or raise content share.
- **FR-033** The validator MUST detect **agenda ↔ prior-topics overlap** and ask whether to teach
  or treat as a recap/callback (default: recap).
- **FR-034** Per Article VII, the system MUST NOT generate while unresolved tensions exist unless
  the instructor supplies a resolution directive **or** an explicit acknowledgment; if acknowledged
  without a choice, a safe default (compress) is applied **and annotated** downstream.

### 3.5 Missing optional field

- **FR-040** When `prior_topics` is absent, treat it as an empty set (cold start) and disclose the
  assumption in the report.

### 3.6 Output of validation

- **FR-050** Validation MUST return a structured `ValidationReport` containing: `ok`, `errors[]`,
  `tensions[]` (each with `options[]` → `directive`), `assumptions[]`, and a `computed` block
  (`required_min`, `usable_min`, `duration`, `feasible`).
- **FR-051** All floors, overheads, and tolerances MUST be configuration-driven (not hard-coded in
  logic) so they can be calibrated and unit-tested.

---

## 4. Acceptance Criteria

- **AC-001** Submitting a brief with an empty agenda returns a hard error and no script is created.
- **AC-002** Submitting `beginner=60, advanced=30` (sums to 90) is **rejected** with a clear
  field-level error; no brief is created until the instructor fixes the numbers. _(Decision Q6)_
- **AC-003** Submitting 10 agenda items at 30 minutes returns `feasible=false`, a numeric gap, and
  ≥3 resolution options each with a valid directive.
- **AC-004** Calling generate with unresolved tensions and no acknowledgment is rejected (409) and
  returns the report.
- **AC-005** Omitting `prior_topics` yields an `assumptions[]` entry stating a cold-start assumption.
- **AC-006** An item present in both agenda and prior-topics produces an overlap tension.
- **AC-007** Every threshold used above is read from config; a unit test can change a floor and see
  feasibility flip.
- **AC-008** Per-item `time_hint_min` values summing beyond the usable budget are rejected; valid
  hints are carried through to the plan and honored. _(FR-002, FR-012, Decision Q14)_

---

## 5. Out of Scope

- Authentication / multi-tenant instructor accounts. (Identity is a **free-text instructor name**
  captured on submit/edit/approve — Decision Q1 — not an authenticated account.)
- Persisting many brief revisions per instructor beyond what Feature 003 needs.
- Natural-language brief parsing (the brief is structured, not free text).

---

## 6. Resolved Decisions

1. **Per-item hints** (FR-002): **allowed** — optional `time_hint_min` + `content_code_pref`. _(Q14)_
2. **Percentage mismatch** (FR-011): **reject and ask to fix** — no silent rescaling. _(Q6)_
3. **Instructor identity**: **free-text name** captured on submit/edit/approve. _(Q1)_
4. **Numeric defaults** (plan §4): **accepted** as starting values (open 4 / close 3 / content 5 /
   code 8 / mixed 6 min, 130 wpm, 10% tolerances), to calibrate against the golden set. _(Q10)_
