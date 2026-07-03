"""Brief service: validate, persist, retrieve (Feature 001).

Validation runs first. A brief with hard errors is *not* persisted — the report is returned so the
API can surface the errors. A brief with only tensions/assumptions is persisted; the tension guard
for generation is enforced later (Feature 002).
"""

from __future__ import annotations

from sqlmodel import Session

from app.config import ValidationConfig, get_validation_config
from app.models.brief import Brief
from app.pipeline.validator import validate_brief
from app.schemas.brief import BriefIn, ValidationReport


def create_brief(
    session: Session,
    brief_in: BriefIn,
    config: ValidationConfig | None = None,
) -> tuple[Brief | None, ValidationReport]:
    config = config or get_validation_config()
    report = validate_brief(brief_in, config)
    if not report.ok:
        return None, report

    brief = Brief(
        topic=brief_in.topic,
        agenda=[item.model_dump() for item in brief_in.agenda],
        beginner_pct=brief_in.beginner_pct,
        advanced_pct=brief_in.advanced_pct,
        duration_min=brief_in.duration_min,
        content_pct=brief_in.content_pct,
        code_pct=brief_in.code_pct,
        prior_topics=brief_in.prior_topics,
        instructor_name=brief_in.instructor_name,
    )
    session.add(brief)
    session.commit()
    session.refresh(brief)
    return brief, report


def get_brief(session: Session, brief_id: str) -> Brief | None:
    return session.get(Brief, brief_id)
