"""Render a Script to plain text for model-graded evaluation (judge, pairwise)."""

from __future__ import annotations

from app.schemas.script import Script


def script_to_text(script: Script) -> str:
    parts: list[str] = []
    if script.opening:
        parts.append(f"# Opening\n{script.opening}")
    for seg in sorted(script.segments, key=lambda s: s.order_index):
        if seg.role in ("opening", "closing"):
            continue
        parts.append(f"## {seg.title}  ({seg.kind}, {seg.allocated_min} min)\n{seg.body}")
        for cb in seg.code_blocks:
            parts.append(f"```{cb.language}\n{cb.code}\n```")
        for c in seg.checkpoints:
            parts.append(f"[Checkpoint — {c.kind}: {c.prompt}]")
    if script.closing:
        parts.append(f"# Closing\n{script.closing}")
    return "\n\n".join(parts)
