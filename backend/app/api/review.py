"""Sign-off and bulk-regeneration endpoints (Feature 003)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.api.scripts import get_llm_dep
from app.db import get_session
from app.llm.client import LLMClient
from app.schemas.review import ApprovalIn, ApprovalOut, RegenerateIn
from app.schemas.script import Script
from app.services import review_service

router = APIRouter(prefix="/api/scripts", tags=["review"])


@router.post("/{script_id}/approve", response_model=ApprovalOut)
def approve_script(
    script_id: str, body: ApprovalIn, session: Session = Depends(get_session)
) -> ApprovalOut:
    approval = review_service.approve(
        session, script_id, instructor_name=body.instructor_name, comment=body.comment
    )
    return ApprovalOut(
        id=approval.id,
        script_id=approval.script_id,
        approved_version=approval.approved_version,
        content_hash=approval.content_hash,
        instructor_id=approval.instructor_id,
        comment=approval.comment,
        approved_at=approval.approved_at,
    )


@router.post("/{script_id}/regenerate-all", response_model=Script)
def regenerate_all(
    script_id: str,
    body: RegenerateIn,
    session: Session = Depends(get_session),
    llm: LLMClient = Depends(get_llm_dep),
) -> Script:
    return review_service.regenerate_all(
        session, script_id, llm, instructor_name=body.instructor_name, instruction=body.instruction
    )
