"""Signal export endpoints (Feature 003 FR-231/232). JSONL for downstream ML use."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from sqlmodel import Session

from app.db import get_session
from app.services import review_service

router = APIRouter(prefix="/api/exports", tags=["exports"])


def _jsonl(rows: list[dict]) -> PlainTextResponse:
    body = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    return PlainTextResponse(body, media_type="application/x-ndjson")


@router.get("/preferences")
def export_preferences(session: Session = Depends(get_session)) -> PlainTextResponse:
    return _jsonl(review_service.export_preferences(session))


@router.get("/edits")
def export_edits(session: Session = Depends(get_session)) -> PlainTextResponse:
    return _jsonl(review_service.export_edits(session))


@router.get("/approved")
def export_approved(session: Session = Depends(get_session)) -> PlainTextResponse:
    return _jsonl(review_service.export_approved(session))
