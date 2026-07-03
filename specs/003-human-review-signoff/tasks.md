# Feature 003 — Tasks

**Spec:** [spec.md](spec.md) · **Plan:** [plan.md](plan.md)

Depends on Feature 002 (Script/Segment + `regenerate_segment`). Resolve Open Questions (identity,
reason vocabulary, export surface, bulk-regen) before affected tasks.

## Data model & utils

- [ ] T201 — Extend `Segment` with `version`, `parent_version_id`, `locked`, `status`. _(FR-210)_
- [ ] T202 — `models/review.py`: `Edit`, `Approval` tables. _(FR-210,221,230)_
- [ ] T203 — `util/diffing.py` (word-level diff) + `util/hashing.py` (`content_hash`). _(FR-210,221)_
- [ ] T204 — `schemas/review.py`: `EditIn/Out`, `RegenerateIn`, `ApprovalOut`, `ExportRow`.

## Review service (TDD)

- [ ] T205 — `tests/test_review.py` first: edit versioning + immutability; regen leaves totals/others
      intact; state machine transitions + approve guard; locked immunity; bulk regen honors locks;
      export row shape. _(AC-201…207)_
- [ ] T206 — `services/review_service.py`: `edit()` → new version + `Edit(manual_edit)` with reason
      enum + optional `reason_note`. _(FR-210)_
- [ ] T207 — `services/review_service.py`: `regenerate()` via orchestrator → `Edit(regen_request)`;
      accept/reject. _(FR-211,212)_
- [ ] T208 — `services/review_service.py`: `lock()/unlock()`; enforce immunity (incl. vs bulk). _(FR-213)_
- [ ] T208b — `services/review_service.py`: `regenerate_all()` → regenerate every UNLOCKED segment,
      honor locks, keep totals. _(FR-214)_
- [ ] T209 — `services/review_service.py`: state transitions `request_changes()`, `open_review()`.
      _(FR-220)_
- [ ] T210 — `services/review_service.py`: `approve()` → `Approval` + `content_hash` + guard + freeze.
      _(FR-221,222,223)_

## API

- [ ] T211 — `api/segments.py`: `PATCH /scripts/{id}/segments/{sid}`,
      `POST .../regenerate`, `POST .../lock`, `GET .../diff`. _(FR-201,202,210,211)_
- [ ] T212 — `api/review.py`: `POST /scripts/{id}/request-changes`, `POST /scripts/{id}/approve`,
      `POST /scripts/{id}/regenerate-all`. _(FR-220,221,214)_
- [ ] T213 — `api/exports.py`: `GET /exports/preferences|edits|approved` → JSONL; + `cli/export.py`
      wrapper emitting the same JSONL. _(FR-230,231,232)_

## Frontend

- [ ] T214 — `SegmentCard` + `SegmentEditor` (edit → PATCH). _(US-201,202)_
- [ ] T215 — `RegenerateControls` (instruction → regenerate; accept/reject) + `DiffView`. _(US-203)_
- [ ] T216 — Lock toggle on `SegmentCard` + "Regenerate whole script" control (honors locks). _(US-204)_
- [ ] T217 — `ApprovalBar` (request-changes / approve) + `TimeBudgetBar` + `RatioBadge`. _(US-205)_
- [ ] T218 — Hooks: `useScript`, `useRegenerateSegment`, `useApprove`.

## Done when

- [ ] `pytest backend/tests/test_review.py` green (all AC).
- [ ] End-to-end in the UI: generate → edit one segment → regenerate another with an instruction →
      request changes → approve; exports return correct preference pairs. _(AC-201…205)_
