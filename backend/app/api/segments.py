"""Segment review endpoints (Feature 003): edit, regenerate, accept/reject, lock, diff."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.api.scripts import get_llm_dep
from app.db import get_session
from app.llm.client import LLMClient
from app.schemas.review import LockIn, RegenerateIn, RequestChangesIn, SegmentEditIn
from app.schemas.script import Segment
from app.services import review_service

router = APIRouter(prefix="/api/scripts", tags=["segments"])


@router.patch("/{script_id}/segments/{segment_id}", response_model=Segment)
def edit_segment(
    script_id: str, segment_id: str, patch: SegmentEditIn, session: Session = Depends(get_session)
) -> Segment:
    return review_service.edit_segment(session, script_id, segment_id, patch)


@router.post("/{script_id}/segments/{segment_id}/regenerate", response_model=Segment)
def regenerate_segment(
    script_id: str,
    segment_id: str,
    body: RegenerateIn,
    session: Session = Depends(get_session),
    llm: LLMClient = Depends(get_llm_dep),
) -> Segment:
    return review_service.regenerate_segment(
        session, script_id, segment_id, llm,
        instructor_name=body.instructor_name, instruction=body.instruction,
    )


@router.post("/{script_id}/segments/{segment_id}/accept", response_model=Segment)
def accept_candidate(
    script_id: str, segment_id: str, session: Session = Depends(get_session)
) -> Segment:
    return review_service.accept_candidate(session, script_id, segment_id)


@router.post("/{script_id}/segments/{segment_id}/reject", response_model=Segment)
def reject_candidate(
    script_id: str, segment_id: str, session: Session = Depends(get_session)
) -> Segment:
    return review_service.reject_candidate(session, script_id, segment_id)


@router.post("/{script_id}/segments/{segment_id}/lock", response_model=Segment)
def lock_segment(
    script_id: str, segment_id: str, body: LockIn, session: Session = Depends(get_session)
) -> Segment:
    return review_service.set_lock(session, script_id, segment_id, body.locked)


@router.post("/{script_id}/segments/{segment_id}/request-changes", response_model=Segment)
def request_changes_segment(
    script_id: str,
    segment_id: str,
    body: RequestChangesIn,
    session: Session = Depends(get_session),
) -> Segment:
    return review_service.request_changes(session, script_id, segment_id)


@router.get("/{script_id}/segments/{segment_id}/diff")
def segment_diff(
    script_id: str, segment_id: str, session: Session = Depends(get_session)
) -> dict:
    diff = review_service.segment_diff(session, script_id, segment_id)
    if diff is None:
        raise HTTPException(status_code=404, detail="no diff for this segment version")
    return diff
