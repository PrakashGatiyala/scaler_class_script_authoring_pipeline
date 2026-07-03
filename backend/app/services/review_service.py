"""Review service (Feature 003): immutable versioning, regeneration, locks, sign-off, exports.

Segments are event-sourced: edits and regenerations never overwrite — they create new versions and
record ``Edit`` rows. Single regeneration produces a *candidate* (current only after accept, so
reject leaves the prior version current, FR-212). Bulk regeneration auto-applies to every unlocked
segment (FR-214). Approval freezes the script (further in-place edits are blocked, FR-223).
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.config import get_settings
from app.llm.client import LLMClient
from app.models.brief import Brief
from app.models.review import Approval, Edit
from app.models.script import ScriptRow, SegmentRow
from app.pipeline import orchestrator
from app.pipeline.assembler import render_closing, render_opening
from app.schemas.review import REASON_ENUM, SegmentEditIn
from app.schemas.script import Script, Segment
from app.services.script_service import (
    brief_in_from_model,
    get_script,
    segment_from_row,
)
from app.util.diffing import text_diff
from app.util.hashing import content_hash


class ReviewError(Exception):
    def __init__(self, status: int, message: str) -> None:
        self.status = status
        self.message = message
        super().__init__(message)


# ── helpers ───────────────────────────────────────────────────────────────────
def _script(session: Session, script_id: str) -> ScriptRow:
    row = session.get(ScriptRow, script_id)
    if row is None:
        raise ReviewError(404, "script not found")
    return row


def _guard_not_approved(script: ScriptRow) -> None:
    if script.status == "approved":
        raise ReviewError(409, "script is approved and immutable; create a new version to edit")


def _current_segments(session: Session, script_id: str) -> list[SegmentRow]:
    rows = session.exec(
        select(SegmentRow).where(
            SegmentRow.script_id == script_id, SegmentRow.is_current == True  # noqa: E712
        )
    ).all()
    return sorted(rows, key=lambda r: r.order_index)


def _require_current(session: Session, script_id: str, segment_id: str) -> SegmentRow:
    row = session.get(SegmentRow, segment_id)
    if row is None or row.script_id != script_id:
        raise ReviewError(404, "segment not found")
    if not row.is_current:
        raise ReviewError(409, "stale segment version; refresh to the current version")
    return row


def _touch_status(script: ScriptRow) -> None:
    if script.status in ("draft", "changes_requested"):
        script.status = "under_review"


def _new_row_from(old: SegmentRow, *, status: str, is_current: bool) -> SegmentRow:
    """A fresh SegmentRow copying the frozen plan slot + content from ``old`` (new id/version)."""
    return SegmentRow(
        script_id=old.script_id,
        order_index=old.order_index,
        agenda_item_id=old.agenda_item_id,
        role=old.role,
        title=old.title,
        kind=old.kind,
        allocated_min=old.allocated_min,
        word_budget=old.word_budget,
        body=old.body,
        code_blocks=list(old.code_blocks),
        checkpoints=list(old.checkpoints),
        transition_out=old.transition_out,
        rationale=old.rationale,
        concepts_introduced=list(old.concepts_introduced),
        concepts_assumed=list(old.concepts_assumed),
        version=old.version + 1,
        status=status,
        parent_version_id=old.id,
        is_current=is_current,
        locked=old.locked,
    )


def _apply_segment_schema(row: SegmentRow, seg: Segment) -> None:
    row.body = seg.body
    row.code_blocks = [cb.model_dump() for cb in seg.code_blocks]
    row.checkpoints = [c.model_dump() for c in seg.checkpoints]
    row.transition_out = seg.transition_out
    row.rationale = seg.rationale


# ── edit ──────────────────────────────────────────────────────────────────────
def edit_segment(
    session: Session, script_id: str, segment_id: str, patch: SegmentEditIn
) -> Segment:
    script = _script(session, script_id)
    _guard_not_approved(script)
    old = _require_current(session, script_id, segment_id)
    if patch.reason is not None and patch.reason not in REASON_ENUM:
        raise ReviewError(422, f"reason must be one of {sorted(REASON_ENUM)} or null")

    new = _new_row_from(old, status="edited", is_current=True)
    if patch.body is not None:
        new.body = patch.body
    if patch.code_blocks is not None:
        new.code_blocks = patch.code_blocks
    if patch.checkpoints is not None:
        new.checkpoints = patch.checkpoints
    if patch.transition_out is not None:
        new.transition_out = patch.transition_out
    if patch.rationale is not None:
        new.rationale = patch.rationale

    old.is_current = False
    session.add(old)
    session.add(new)
    session.add(
        Edit(
            script_id=script_id,
            segment_id=new.id,
            order_index=old.order_index,
            from_version=old.version,
            to_version=new.version,
            before=old.body,
            after=new.body,
            diff=text_diff(old.body, new.body),
            source="manual_edit",
            reason=patch.reason,
            reason_note=patch.reason_note,
            instructor_id=patch.instructor_name,
        )
    )
    _touch_status(script)
    session.add(script)
    session.commit()
    session.refresh(new)
    return segment_from_row(new)


# ── single regeneration (candidate -> accept/reject) ──────────────────────────
def regenerate_segment(
    session: Session,
    script_id: str,
    segment_id: str,
    llm: LLMClient,
    *,
    instructor_name: str,
    instruction: str | None = None,
) -> Segment:
    script = _script(session, script_id)
    _guard_not_approved(script)
    old = _require_current(session, script_id, segment_id)
    if old.locked:
        raise ReviewError(409, "segment is locked; unlock it before regenerating")

    brief_model = session.get(Brief, script.brief_id)
    if brief_model is None:
        raise ReviewError(404, "brief not found")
    brief_in = brief_in_from_model(brief_model)
    settings = get_settings()

    if old.role == "agenda":
        current_schema = [segment_from_row(r) for r in _current_segments(session, script_id)]
        new_seg = orchestrator.regenerate_segment(
            brief_in,
            current_schema,
            old.order_index,
            llm,
            model=settings.generation_model,
            temperature=settings.generation_temperature,
            instruction=instruction,
        )
    else:
        new_seg = _rerender_opening_closing(session, script_id, old, brief_in, llm, settings)

    cand = _new_row_from(old, status="candidate", is_current=False)
    _apply_segment_schema(cand, new_seg)
    session.add(cand)
    session.add(
        Edit(
            script_id=script_id,
            segment_id=cand.id,
            order_index=old.order_index,
            from_version=old.version,
            to_version=cand.version,
            before=old.body,
            after=cand.body,
            diff=text_diff(old.body, cand.body),
            source="regeneration_request",
            instruction=instruction,
            instructor_id=instructor_name,
        )
    )
    _touch_status(script)
    session.add(script)
    session.commit()
    session.refresh(cand)
    return segment_from_row(cand)


def accept_candidate(
    session: Session, script_id: str, candidate_id: str, *, instructor_name: str = ""
) -> Segment:
    script = _script(session, script_id)
    _guard_not_approved(script)
    cand = session.get(SegmentRow, candidate_id)
    if cand is None or cand.script_id != script_id or cand.status != "candidate":
        raise ReviewError(404, "candidate not found")

    current = next(
        (r for r in _current_segments(session, script_id) if r.order_index == cand.order_index),
        None,
    )
    if current is not None:
        current.is_current = False
        session.add(current)
    cand.is_current = True
    cand.status = "generated"
    session.add(cand)
    session.add(
        Edit(
            script_id=script_id,
            segment_id=cand.id,
            order_index=cand.order_index,
            from_version=current.version if current else cand.version - 1,
            to_version=cand.version,
            before=current.body if current else "",
            after=cand.body,
            diff=text_diff(current.body if current else "", cand.body),
            source="regeneration_accepted",
            instructor_id=instructor_name,
        )
    )
    session.commit()
    session.refresh(cand)
    return segment_from_row(cand)


def reject_candidate(session: Session, script_id: str, candidate_id: str) -> Segment:
    _script(session, script_id)
    cand = session.get(SegmentRow, candidate_id)
    if cand is None or cand.script_id != script_id or cand.status != "candidate":
        raise ReviewError(404, "candidate not found")
    cand.status = "rejected"
    cand.is_current = False
    session.add(cand)
    session.commit()
    current = next(
        r for r in _current_segments(session, script_id) if r.order_index == cand.order_index
    )
    return segment_from_row(current)


# ── locks ─────────────────────────────────────────────────────────────────────
def set_lock(session: Session, script_id: str, segment_id: str, locked: bool) -> Segment:
    script = _script(session, script_id)
    _guard_not_approved(script)
    seg = _require_current(session, script_id, segment_id)
    seg.locked = locked
    session.add(seg)
    session.commit()
    session.refresh(seg)
    return segment_from_row(seg)


# ── segment-level change request ──────────────────────────────────────────────
def request_changes(session: Session, script_id: str, segment_id: str) -> Segment:
    script = _script(session, script_id)
    _guard_not_approved(script)
    seg = _require_current(session, script_id, segment_id)
    seg.status = "changes_requested"
    script.status = "changes_requested"
    session.add(seg)
    session.add(script)
    session.commit()
    session.refresh(seg)
    return segment_from_row(seg)


# ── bulk regeneration ─────────────────────────────────────────────────────────
def _rerender_opening_closing(
    session: Session,
    script_id: str,
    row: SegmentRow,
    brief_in,
    llm: LLMClient,
    settings,
) -> Segment:
    agenda_titles = [
        r.title for r in _current_segments(session, script_id) if r.role == "agenda"
    ]
    planned = orchestrator.planned_from_segment(segment_from_row(row))
    render = render_opening if row.role == "opening" else render_closing
    return render(
        brief_in,
        planned,
        agenda_titles,
        llm,
        model=settings.generation_model,
        temperature=settings.generation_temperature,
    )


def regenerate_all(
    session: Session,
    script_id: str,
    llm: LLMClient,
    *,
    instructor_name: str,
    instruction: str | None = None,
) -> Script:
    script = _script(session, script_id)
    _guard_not_approved(script)
    brief_model = session.get(Brief, script.brief_id)
    if brief_model is None:
        raise ReviewError(404, "brief not found")
    brief_in = brief_in_from_model(brief_model)
    settings = get_settings()

    snapshot = _current_segments(session, script_id)
    snapshot_schema = [segment_from_row(r) for r in snapshot]

    for old in snapshot:
        if old.locked:
            continue  # AC-206: locked segments are never touched
        if old.role == "agenda":
            new_seg = orchestrator.regenerate_segment(
                brief_in,
                snapshot_schema,
                old.order_index,
                llm,
                model=settings.generation_model,
                temperature=settings.generation_temperature,
                instruction=instruction,
            )
        else:
            new_seg = _rerender_opening_closing(session, script_id, old, brief_in, llm, settings)

        new_row = _new_row_from(old, status="regenerated", is_current=True)
        _apply_segment_schema(new_row, new_seg)
        old.is_current = False
        session.add(old)
        session.add(new_row)
        session.add(
            Edit(
                script_id=script_id,
                segment_id=new_row.id,
                order_index=old.order_index,
                from_version=old.version,
                to_version=new_row.version,
                before=old.body,
                after=new_row.body,
                diff=text_diff(old.body, new_row.body),
                source="regeneration_request",
                instruction=instruction or "bulk regenerate",
                instructor_id=instructor_name,
            )
        )

    _touch_status(script)
    session.add(script)
    session.commit()
    result = get_script(session, script_id)
    assert result is not None
    return result


# ── sign-off ──────────────────────────────────────────────────────────────────
def _canonical(segments: list[SegmentRow]) -> dict:
    ordered = sorted(segments, key=lambda s: s.order_index)
    opening = next((s.body for s in ordered if s.role == "opening"), "")
    closing = next((s.body for s in ordered if s.role == "closing"), "")
    return {
        "opening": opening,
        "closing": closing,
        "segments": [
            {
                "order_index": s.order_index,
                "title": s.title,
                "kind": s.kind,
                "allocated_min": s.allocated_min,
                "body": s.body,
                "code_blocks": s.code_blocks,
                "checkpoints": s.checkpoints,
            }
            for s in ordered
        ],
    }


def approve(
    session: Session, script_id: str, *, instructor_name: str, comment: str | None = None
) -> Approval:
    script = _script(session, script_id)
    if script.status == "approved":
        raise ReviewError(409, "script is already approved")
    current = _current_segments(session, script_id)
    if any(s.status == "changes_requested" for s in current):
        raise ReviewError(409, "resolve segments marked 'changes_requested' before approving")

    approval = Approval(
        script_id=script_id,
        approved_version=script.version,
        content_hash=content_hash(_canonical(current)),
        instructor_id=instructor_name,
        comment=comment,
    )
    session.add(approval)
    script.status = "approved"
    session.add(script)
    for seg in current:
        seg.status = "approved"
        session.add(seg)
    session.commit()
    session.refresh(approval)
    return approval


# ── diff & exports ────────────────────────────────────────────────────────────
def segment_diff(session: Session, script_id: str, segment_id: str) -> dict | None:
    edit = session.exec(
        select(Edit).where(Edit.script_id == script_id, Edit.segment_id == segment_id)
    ).first()
    if edit is None:
        return None
    return {
        "segment_id": segment_id,
        "order_index": edit.order_index,
        "from_version": edit.from_version,
        "to_version": edit.to_version,
        "before": edit.before,
        "after": edit.after,
        "diff": edit.diff,
        "source": edit.source,
    }


def _resolve_context(session: Session, edit: Edit) -> dict:
    seg = session.get(SegmentRow, edit.segment_id)
    script = session.get(ScriptRow, edit.script_id)
    brief = session.get(Brief, script.brief_id) if script else None
    return {
        "brief": (
            {
                "topic": brief.topic,
                "beginner_pct": brief.beginner_pct,
                "advanced_pct": brief.advanced_pct,
                "duration_min": brief.duration_min,
                "content_pct": brief.content_pct,
                "code_pct": brief.code_pct,
                "prior_topics": brief.prior_topics,
            }
            if brief
            else None
        ),
        "plan_slot": (
            {
                "order_index": edit.order_index,
                "allocated_min": seg.allocated_min,
                "kind": seg.kind,
                "concepts_introduced": seg.concepts_introduced,
                "concepts_assumed": seg.concepts_assumed,
            }
            if seg
            else None
        ),
        "model": script.model if script else None,
        "prompt_version": script.prompt_version if script else None,
        "instruction": edit.instruction,
        "reason": edit.reason,
        "reason_note": edit.reason_note,
        "instructor_id": edit.instructor_id,
    }


def export_preferences(session: Session) -> list[dict]:
    edits = session.exec(
        select(Edit).where(Edit.source.in_(["manual_edit", "regeneration_accepted"]))
    ).all()
    return [
        {"chosen": e.after, "rejected": e.before, "context": _resolve_context(session, e)}
        for e in edits
    ]


def export_edits(session: Session) -> list[dict]:
    edits = session.exec(select(Edit)).all()
    return [
        {
            "before": e.before,
            "after": e.after,
            "diff": e.diff,
            "source": e.source,
            "instruction": e.instruction,
            "reason": e.reason,
            "reason_note": e.reason_note,
            "context": _resolve_context(session, e),
        }
        for e in edits
    ]


def export_approved(session: Session) -> list[dict]:
    approvals = session.exec(select(Approval)).all()
    rows: list[dict] = []
    for appr in approvals:
        script = get_script(session, appr.script_id)
        if script is None:
            continue
        rows.append(
            {
                "script_id": appr.script_id,
                "content_hash": appr.content_hash,
                "approved_version": appr.approved_version,
                "opening": script.opening,
                "closing": script.closing,
                "segments": [
                    {
                        "title": s.title,
                        "kind": s.kind,
                        "allocated_min": s.allocated_min,
                        "body": s.body,
                    }
                    for s in script.segments
                ],
            }
        )
    return rows
