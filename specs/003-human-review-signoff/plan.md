# Feature 003 — Plan

**Spec:** [spec.md](spec.md) · **Constitution:** [constitution.md](../../.specify/memory/constitution.md)

---

## 1. Architecture — event-sourced review

Segments are immutable per version. Instructor actions produce **events** (`Edit`, `Approval`) that
never overwrite prior state. Current state = latest version per segment + script status. Exports are
projections over the event tables.

```
review surface (frontend)
   ├─ PATCH segment      ─► ReviewService.edit()      → new Segment version + Edit(manual_edit)
   ├─ POST regenerate    ─► orchestrator.regenerate() → new Segment version + Edit(regen_request)
   ├─ POST regenerate-all─► regenerate every UNLOCKED segment (honor locks) + Edits   (Q12)
   ├─ POST lock          ─► segment.locked = true
   ├─ POST request-changes ─► status = changes_requested
   └─ POST approve       ─► Approval(content_hash) + status = approved (frozen)

exports ── projections over Edit / Approval ── JSONL (preferences | edits | approved)
```

## 2. Modules & files

```
backend/app/
  models/review.py         # SQLModel: Edit, Approval (+ Segment.version/parent/locked/status)
  schemas/review.py        # EditIn, EditOut, ApprovalOut, RegenerateIn, ExportRow
  services/review_service.py
  api/segments.py          # PATCH edit ; POST regenerate ; POST lock ; GET diff
  api/review.py            # POST request-changes ; POST approve ; POST regenerate-all (Q12)
  api/exports.py           # GET /exports/preferences|edits|approved  (JSONL)
  cli/export.py            # CLI wrapper emitting the same JSONL (Q13)
  util/diffing.py          # word-level diff ; util/hashing.py content_hash
backend/tests/
  test_review.py           # versioning, immutability, state machine, export shape
```

## 3. Data model additions

```python
class Edit(SQLModel, table=True):
    id: str
    script_id: str
    segment_id: str
    from_version: int
    to_version: int
    before: str
    after: str
    diff: str                      # unified/word-level
    source: str                    # manual_edit | regeneration_request | regeneration_accepted
    instruction: str | None = None
    reason: str | None = None      # enum: tone|inaccuracy|too_shallow|too_deep|pacing|other (Q11)
    reason_note: str | None = None # optional free-text note (Q11)
    instructor_id: str             # free-text instructor name (Q1)
    created_at: datetime

class Approval(SQLModel, table=True):
    id: str
    script_id: str
    approved_version: int
    content_hash: str              # sha256 of canonical serialized approved script
    instructor_id: str
    approved_at: datetime
    comment: str | None = None

# Segment (extends Feature 002): version, parent_version_id, locked: bool, status
#   status: generated | edited | regenerating | changes_requested | approved
```

## 4. Sign-off state machine (guards)

```
draft ──open──► under_review ──approve──► approved(frozen)
                     ▲   │
        edits/regen  │   │ request-changes
                     └───┴──► changes_requested
```

- `approve` guard: reject if any segment.status == `changes_requested` (FR-222).
- `content_hash` = sha256 over a canonical JSON of the approved script (segments in order, current
  versions only) — tamper-evident and lets us verify exactly what shipped (FR-221).
- Post-approval edits fork a new **script version** (approved one stays immutable) (FR-223).

## 5. Export projections (FR-231/232)

| Export                 | Row shape                                                                                                      |
| ---------------------- | -------------------------------------------------------------------------------------------------------------- |
| `/exports/preferences` | `{chosen: after, rejected: before, context: {brief, plan_slot, model, prompt_version, instruction?, reason?}}` |
| `/exports/edits`       | full `Edit` + resolved `context`                                                                               |
| `/exports/approved`    | approved segments/scripts as exemplars                                                                         |

`context` is resolved by joining Edit → Segment (plan slot, model, prompt_version) → Script → Brief
(Article VI attributability). Emitted as JSONL via **both REST endpoints and a CLI** (Decision Q13).

## 6. Frontend components

```
frontend/src/components/script/
  SegmentCard.tsx        # body + rationale + minutes + kind + status; Edit / Regenerate / Lock
  SegmentEditor.tsx      # inline edit → PATCH
  RegenerateControls.tsx # instruction box → POST regenerate ; accept/reject
  DiffView.tsx           # before vs after
  ApprovalBar.tsx        # status; Request changes ; Approve & sign off
  TimeBudgetBar.tsx      # Σ minutes vs duration (faithfulness at a glance)
  RatioBadge.tsx         # content/code share
frontend/src/hooks/
  useScript.ts ; useRegenerateSegment.ts ; useApprove.ts
```

## 7. Decisions

- **Event sourcing over mutable rows** — the edit/approval history _is_ the product's valuable
  signal (Article VI); never destroy it.
- **content_hash on approval** — immutable, verifiable record of what a human actually signed off.
- **Approval guarded by segment states** — enforces "the human disposes" structurally.
- **Exports are projections**, computed on demand — no duplicated signal storage.
- **Identity is a free-text name** (Q1) — `instructor_id` is the instructor's typed name, required on
  every write path (edit/regenerate/approve) so all captured signal is attributable.
