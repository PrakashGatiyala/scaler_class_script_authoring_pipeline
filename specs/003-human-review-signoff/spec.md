# Feature 003 — Human Review & Sign-off

**Status:** Draft
**Constitution:** [.specify/memory/constitution.md](../../.specify/memory/constitution.md)
**Primary articles:** I (human disposes), VI (edits are signal), VII (no silent degradation)

---

## 1. Summary

Make the draft reviewable, editable, and approvable — and capture everything the instructor does as
**first-class, immutable, exportable signal**. The instructor can edit a segment, request a partial
regeneration of a single segment (without discarding the rest), lock good segments, request changes,
and finally sign off. Segments are versioned and never overwritten; edits and approvals are
event-sourced and attributable to the exact brief, plan slot, model, and prompt version that
produced them.

---

## 2. User Stories

- **US-201** — As an instructor, I read the draft with clear per-segment structure, time budgets,
  and a short rationale for each non-obvious choice, so I can trust or challenge it quickly.
- **US-202** — As an instructor, I edit a segment's text inline and my change is saved as a new
  version without touching the rest of the script.
- **US-203** — As an instructor, I reject a single segment and regenerate just that one (optionally
  with an instruction like "more advanced" or "use a different analogy"); the other segments and the
  total timing are unchanged.
- **US-204** — As an instructor, I lock the segments I like so later regenerations can't disturb them.
- **US-205** — As an instructor, I request changes, iterate, and then sign off; the approved version
  is frozen and recorded.
- **US-206** — As the platform, I export the accumulated edits/approvals as training/eval signal
  (preference pairs, few-shot exemplars, golden set).

---

## 3. Functional Requirements

### 3.1 Review surface

- **FR-201** The script MUST be presented as independently addressable segments, each showing body,
  `rationale`, `allocated_min`, `kind`, and status; plus script-level status and the structural
  self-check result from Feature 002.
- **FR-202** A per-segment **diff view** (before vs after) MUST be available once a segment has been
  edited or regenerated.

### 3.2 Editing & partial regeneration (immutable versioning)

- **FR-210** Editing a segment MUST create a **new segment version** (never overwrite) and record an
  `Edit` with `source=manual_edit`, `before`, `after`, computed `diff`, `instructor_id` (free-text
  name, Q1), timestamp, and an optional `reason` = fixed **enum**
  (`tone|inaccuracy|too_shallow|too_deep|pacing|other`) plus an optional free-text note. _(Q1, Q11)_
- **FR-211** Regenerating a single segment MUST reuse its **frozen plan slot** (allocated_min, kind,
  concepts) via Feature 002's `regenerate_segment`, create a new version, and record an `Edit` with
  `source=regeneration_request` including the optional `instruction`. Totals and other segments MUST
  be unaffected.
- **FR-212** Accepting a regenerated segment MAY record `source=regeneration_accepted`; rejecting it
  MUST leave the prior version as current.
- **FR-213** A **locked** segment MUST be immune to regeneration and clearly marked.
- **FR-214** A **bulk "regenerate whole script"** action MUST be supported and MUST preserve locked
  segments (only unlocked segments regenerate, each against its frozen plan slot). _(Decision Q12)_

### 3.3 Sign-off state machine

- **FR-220** Script status MUST follow: `draft → under_review → (changes_requested ⇄ under_review) →
approved`. Transitions MUST be explicit endpoints.
- **FR-221** Approval MUST create an `Approval` record with `approved_version`, a `content_hash` of
  the exact approved script, `instructor_id`, `approved_at`, optional `comment`, and MUST set status
  to `approved`.
- **FR-222** Approval MUST be blocked while any segment is in a `changes_requested` state (Article I:
  nothing is done until a human approves the whole thing).
- **FR-223** After approval, the approved version MUST be **frozen**: further edits fork a new script
  version, leaving the approved artifact immutable.

### 3.4 Signal capture & export

- **FR-230** Every `Edit` MUST be attributable: resolvable to its `brief`, `plan slot`, `model`, and
  `prompt_version` (via the segment/script it belongs to).
- **FR-231** The system MUST expose exports **as both REST endpoints and a CLI** (Decision Q13):
  - preference pairs `{chosen: after, rejected: before, context}` (for DPO/RFT),
  - full edit tuples (`before, after, diff, instruction, reason, context`),
  - approved segments/scripts as exemplars/golden set.
- **FR-232** Exports MUST be available as JSONL suitable for downstream ML use.

---

## 4. Acceptance Criteria

- **AC-201** Editing segment N creates version 2 of segment N; segments ≠ N and their versions are
  unchanged; an `Edit(manual_edit)` row exists with correct before/after/diff.
- **AC-202** Regenerating segment N (with an instruction) creates a new version, records the
  instruction, and leaves `Σ allocated_min` and all other segments identical.
- **AC-203** Approving a script writes an `Approval` with a stable `content_hash` and flips status to
  `approved`; the approved version cannot be mutated in place afterward.
- **AC-204** Attempting to approve while a segment is `changes_requested` is rejected.
- **AC-205** The preference-pair export returns one `{chosen, rejected, context}` row per manual edit
  and per accepted regeneration, with resolvable context.
- **AC-206** A locked segment is not modified by any regeneration action, including bulk regenerate.
- **AC-207** "Regenerate whole script" regenerates every unlocked segment and leaves locked segments
  and totals intact. _(FR-214, Decision Q12)_

---

## 5. Out of Scope

- Real authentication / user management. Identity is a **free-text instructor name** (Decision Q1).
- Real-time multi-reviewer collaboration / comments threads.
- Automated application of learned signal back into prompts (export only; consumption is later work).

---

## 6. Resolved Decisions

1. **Instructor identity**: **free-text name** populating `instructor_id` on Edit/Approval. _(Q1)_
2. **Bulk regenerate**: **included** and honors locks (FR-214). _(Q12)_
3. **Reason vocabulary**: fixed **enum + optional free text** (FR-210). _(Q11)_
4. **Exports**: **both** REST endpoints and CLI (FR-231). _(Q13)_
