"""Script service: tension guard, generation, persistence, retrieval (Feature 002)."""

from __future__ import annotations

from sqlmodel import Session, select

from app.config import Settings, ValidationConfig, get_settings, get_validation_config
from app.llm.client import LLMClient
from app.models.brief import Brief
from app.models.script import ScriptRow, SegmentRow
from app.pipeline import orchestrator
from app.pipeline.validator import validate_brief
from app.schemas.brief import AgendaItem, BriefIn
from app.schemas.script import Checkpoint, CodeBlock, Script, Segment


class BriefNotFound(Exception):
    pass


class UnresolvedTensions(Exception):
    """Raised when generation is requested while tensions are unresolved (spec 001 FR-034)."""

    def __init__(self, report):
        self.report = report
        super().__init__("brief has unresolved tensions")


def brief_in_from_model(model: Brief) -> BriefIn:
    return BriefIn(
        topic=model.topic,
        agenda=[AgendaItem(**item) for item in model.agenda],
        beginner_pct=model.beginner_pct,
        advanced_pct=model.advanced_pct,
        duration_min=model.duration_min,
        content_pct=model.content_pct,
        code_pct=model.code_pct,
        prior_topics=model.prior_topics,
        instructor_name=model.instructor_name,
    )


def generate_script(
    session: Session,
    brief_id: str,
    llm: LLMClient,
    *,
    directives: list[dict] | None = None,
    acknowledge: bool = False,
    config: ValidationConfig | None = None,
    settings: Settings | None = None,
) -> Script:
    config = config or get_validation_config()
    settings = settings or get_settings()

    brief_model = session.get(Brief, brief_id)
    if brief_model is None:
        raise BriefNotFound(brief_id)
    brief_in = brief_in_from_model(brief_model)

    # Tension guard (spec 001 FR-034): block unless resolved or explicitly acknowledged.
    report = validate_brief(brief_in, config)
    if report.tensions and not directives and not acknowledge:
        raise UnresolvedTensions(report)

    script = orchestrator.generate(
        brief_in,
        config,
        llm,
        model=settings.generation_model,
        temperature=settings.generation_temperature,
        brief_id=brief_id,
        directives=directives,
        self_refine=settings.generation_self_refine,
        single_call=settings.generation_single_call,
    )
    return _persist(session, script)


def _persist(session: Session, script: Script) -> Script:
    row = ScriptRow(
        brief_id=script.brief_id,
        status=script.status,
        version=script.version,
        model=script.model,
        prompt_version=script.prompt_version,
        opening=script.opening,
        closing=script.closing,
        annotations=script.annotations,
        structural_report=script.structural_report,
    )
    session.add(row)
    session.commit()
    session.refresh(row)

    for seg in script.segments:
        session.add(
            SegmentRow(
                script_id=row.id,
                order_index=seg.order_index,
                agenda_item_id=seg.agenda_item_id,
                role=seg.role,
                title=seg.title,
                kind=seg.kind,
                allocated_min=seg.allocated_min,
                word_budget=seg.word_budget,
                body=seg.body,
                code_blocks=[cb.model_dump() for cb in seg.code_blocks],
                checkpoints=[c.model_dump() for c in seg.checkpoints],
                transition_out=seg.transition_out,
                rationale=seg.rationale,
                concepts_introduced=seg.concepts_introduced,
                concepts_assumed=seg.concepts_assumed,
                version=seg.version,
                status=seg.status,
            )
        )
    session.commit()
    return _script_from_rows(session, row)


def segment_from_row(row: SegmentRow) -> Segment:
    return Segment(
        id=row.id,
        order_index=row.order_index,
        agenda_item_id=row.agenda_item_id,
        role=row.role,
        title=row.title,
        kind=row.kind,
        allocated_min=row.allocated_min,
        word_budget=row.word_budget,
        body=row.body,
        code_blocks=[CodeBlock(**cb) for cb in row.code_blocks],
        checkpoints=[Checkpoint(**c) for c in row.checkpoints],
        transition_out=row.transition_out,
        rationale=row.rationale,
        concepts_introduced=row.concepts_introduced,
        concepts_assumed=row.concepts_assumed,
        version=row.version,
        status=row.status,
    )


def _script_from_rows(session: Session, row: ScriptRow) -> Script:
    seg_rows = session.exec(
        select(SegmentRow).where(
            SegmentRow.script_id == row.id, SegmentRow.is_current == True  # noqa: E712
        )
    ).all()
    segments = sorted((segment_from_row(r) for r in seg_rows), key=lambda s: s.order_index)
    return Script(
        id=row.id,
        brief_id=row.brief_id,
        status=row.status,
        version=row.version,
        model=row.model,
        prompt_version=row.prompt_version,
        opening=row.opening,
        closing=row.closing,
        segments=segments,
        annotations=row.annotations,
        structural_report=row.structural_report,
    )


def get_script(session: Session, script_id: str) -> Script | None:
    row = session.get(ScriptRow, script_id)
    if row is None:
        return None
    return _script_from_rows(session, row)
