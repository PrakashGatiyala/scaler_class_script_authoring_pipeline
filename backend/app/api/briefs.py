"""Brief endpoints (Feature 001).

``POST /api/briefs`` validates and (when there are no hard errors) persists the brief, returning
the brief plus the structured ``ValidationReport``. Hard errors yield 422 with the report so the
instructor sees exactly what to fix.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.db import get_session
from app.models.brief import Brief
from app.schemas.brief import BriefIn, BriefOut, CreateBriefResponse
from app.services.brief_service import create_brief, get_brief

router = APIRouter(prefix="/api", tags=["briefs"])


def _to_out(brief: Brief) -> BriefOut:
    return BriefOut(
        id=brief.id,
        topic=brief.topic,
        agenda=brief.agenda,
        beginner_pct=brief.beginner_pct,
        advanced_pct=brief.advanced_pct,
        duration_min=brief.duration_min,
        content_pct=brief.content_pct,
        code_pct=brief.code_pct,
        prior_topics=brief.prior_topics,
        instructor_name=brief.instructor_name,
    )


@router.post(
    "/briefs",
    response_model=CreateBriefResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_brief_endpoint(
    brief_in: BriefIn, session: Session = Depends(get_session)
) -> CreateBriefResponse:
    brief, report = create_brief(session, brief_in)
    if brief is None:
        # Hard errors — nothing persisted; return the report so the instructor can fix it.
        raise HTTPException(
            status_code=422,  # Unprocessable Content
            detail=report.model_dump(),
        )
    return CreateBriefResponse(brief=_to_out(brief), report=report)


@router.get("/briefs/{brief_id}", response_model=BriefOut)
def get_brief_endpoint(
    brief_id: str, session: Session = Depends(get_session)
) -> BriefOut:
    brief = get_brief(session, brief_id)
    if brief is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="brief not found")
    return _to_out(brief)
