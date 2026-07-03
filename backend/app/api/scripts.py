"""Script generation and retrieval endpoints (Feature 002).

``POST /api/briefs/{brief_id}/generate`` runs the pipeline. It enforces the tension guard: if the
brief has unresolved tensions and the request supplies neither directives nor ``acknowledge``, it
returns 409 with the validation report (spec 001 FR-034).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.db import get_session
from app.llm.client import LLMClient, get_llm
from app.schemas.script import GenerateRequest, Script
from app.services import script_service
from app.services.script_service import BriefNotFound, UnresolvedTensions

router = APIRouter(prefix="/api", tags=["scripts"])


def get_llm_dep() -> LLMClient:
    return get_llm()


@router.post("/briefs/{brief_id}/generate", response_model=Script)
def generate_script_endpoint(
    brief_id: str,
    req: GenerateRequest | None = None,
    session: Session = Depends(get_session),
    llm: LLMClient = Depends(get_llm_dep),
) -> Script:
    req = req or GenerateRequest()
    try:
        return script_service.generate_script(
            session,
            brief_id,
            llm,
            directives=req.directives,
            acknowledge=req.acknowledge,
        )
    except BriefNotFound:
        raise HTTPException(status_code=404, detail="brief not found")
    except UnresolvedTensions as exc:
        raise HTTPException(
            status_code=409,
            detail={"reason": "unresolved_tensions", "report": exc.report.model_dump()},
        )


@router.get("/scripts/{script_id}", response_model=Script)
def get_script_endpoint(
    script_id: str, session: Session = Depends(get_session)
) -> Script:
    script = script_service.get_script(session, script_id)
    if script is None:
        raise HTTPException(status_code=404, detail="script not found")
    return script
