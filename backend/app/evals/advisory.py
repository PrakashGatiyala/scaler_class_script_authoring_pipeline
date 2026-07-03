"""Advisory re-teach detector (spec 004 FR-304, Decision Q7 — advisory, non-blocking).

The hard no-reteach check lives in ``structural.py`` (prior topics must not be in
``concepts_introduced``). This adds a lightweight lexical proxy for *paraphrased* re-teaching: if a
prior topic's terms appear repeatedly in a segment body, flag it for human attention. It is a proxy
for a true embedding-similarity check and is intentionally non-blocking.
"""

from __future__ import annotations

from app.schemas.brief import BriefIn
from app.schemas.script import Script


def reteach_advisory(script: Script, brief: BriefIn) -> list[dict]:
    prior = [p.strip() for p in (brief.prior_topics or []) if p.strip()]
    flags: list[dict] = []
    for topic in prior:
        needle = topic.lower()
        for seg in script.segments:
            if seg.role != "agenda":
                continue
            occurrences = seg.body.lower().count(needle)
            if occurrences >= 2:
                flags.append(
                    {"topic": topic, "segment": seg.title, "occurrences": occurrences}
                )
    return flags
